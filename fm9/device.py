"""FM9 device transport and high-level control API.

Safety contract: this module NEVER stores/saves anything on the unit.
All writes hit the volatile edit buffer only. The editor protocol's
store command (fn 0x01 sub 0x26) is deliberately not implemented.
"""
from __future__ import annotations

import time
from pathlib import Path
from dataclasses import dataclass

import mido

from . import cabfile
from . import protocol as p
from .adapter import Capabilities, GridPos, ReadPath, Topology
from .registry import Registry, ParamSpec
from .safety import sysex_guard
from .signal_path import scene_alive

RESULT_CODES = {
    0x00: "ok",
    0x05: "rejected (invalid function for this device)",
    0x08: "invalid effect id",
    0x09: "invalid param id",
}


def _check_preset_range(preset: int) -> None:
    """Refuse an out-of-range slot rather than believe the answer.

    The unit ANSWERS a query for a nonexistent preset (512 and up) with a
    blank name field and the requested number echoed back. A blank is not
    the <EMPTY> marker, so an unguarded read reports such a slot as
    OCCUPIED - the exact wrong direction for anything that then decides
    where to write.
    """
    if not 0 <= preset < p.PRESET_COUNT:
        raise ValueError(
            f"preset {preset} is out of range: the wire numbers presets "
            f"0-{p.PRESET_COUNT - 1}, which FM9-Edit shows as "
            f"{p.editor_number(0)}-{p.editor_number(p.PRESET_COUNT - 1)}")


class NoEmptySlot(RuntimeError):
    """Nothing free to build into. A build refuses rather than pick a victim."""


class FM9NotFound(RuntimeError):
    pass


def store_slots_path() -> Path:
    """Where a whitelist chosen in the UI is kept. Gitignored, like .env."""
    import os
    override = os.environ.get("TONECOMMAND_STORE_SLOTS_FILE", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parent.parent / "store_slots.json"


def get_store_slots_spec() -> tuple[str, str]:
    """The raw whitelist spec and where it came from, for showing the owner.

    A safety boundary the owner cannot see is one they forget they set, which
    is exactly what happened here: the range was authorised in conversation,
    written to .env by a script, and six days later the owner had no way to
    check it from the product and misremembered what it was.
    """
    import json
    import os
    raw = os.environ.get("TONECOMMAND_STORE_SLOTS", "")
    if raw:
        # An explicit env var is an operator pin and outranks the UI, so a
        # browser cannot widen a boundary someone set deliberately outside it.
        return raw, "environment"
    path = store_slots_path()
    if path.exists():
        try:
            got = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(got, dict) and isinstance(got.get("slots"), str):
                return got["slots"], "app"
        except (json.JSONDecodeError, ValueError, OSError):
            pass          # a corrupt file must not silently widen anything
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("TONECOMMAND_STORE_SLOTS="):
                return line.split("=", 1)[1].strip(), ".env"
    return "", "unset"


def set_store_slots_spec(raw: str) -> tuple[str, str]:
    """Persist a whitelist chosen in the UI. Returns the stored spec+source."""
    import json
    import os
    if os.environ.get("TONECOMMAND_STORE_SLOTS", ""):
        raise PermissionError(
            "TONECOMMAND_STORE_SLOTS is pinned in the environment; change it "
            "there rather than in the app")
    store_slots_path().write_text(json.dumps({"slots": raw.strip()}, indent=1), encoding="utf-8")
    return get_store_slots_spec()


def parse_store_slots(raw: str) -> set[int]:
    """Slot numbers from a spec string. Wire numbers, 0-511."""
    return _parse_slots(raw)


def get_cab_slots() -> set[int]:
    """The ONLY user-cab slots this tool may write IRs into. Same shape and
    same philosophy as the preset whitelist: user cabs are user property,
    an installed IR permanently overwrites one, and nobody but the owner
    knows which of theirs are disposable. TONECOMMAND_CAB_SLOTS, env or
    .env, 0-based wire indices ("0-15" covers what the editor shows as
    User Cab 1-16). DEFAULT IS EMPTY: cab installs are disabled until the
    owner designates slots."""
    import os
    raw = os.environ.get("TONECOMMAND_CAB_SLOTS", "").strip()
    if not raw:
        env_file = Path(__file__).resolve().parent.parent / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("TONECOMMAND_CAB_SLOTS="):
                    raw = line.split("=", 1)[1].strip()
                    break
    # User-cab indices run past the preset range, so the preset parser's
    # 0-511 cap does not apply here.
    slots: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, _, b = part.partition("-")
            try:
                slots.update(range(int(a), int(b) + 1))
            except ValueError:
                pass
        else:
            try:
                slots.add(int(part))
            except ValueError:
                pass
    return {n for n in slots if 0 <= n <= 1023}


def get_store_slots() -> set[int]:
    """The ONLY preset slots this tool is allowed to store to, configured by
    the user for their own unit. Sources, first match wins:

      1. env var  TONECOMMAND_STORE_SLOTS   (an operator pin, unoverridable)
      2. store_slots.json                    (chosen in the app)
      3. a TONECOMMAND_STORE_SLOTS= line in .env at the repo root

    Format: "133-148" or "133,140,150-155". These are WIRE numbers, 0-511.
    FM9-Edit and the front panel show them with the unit's numbering offset
    added (1 on most units, so "133-148" is 134-149 there; 0 on some, #349).
    The offset only changes how a slot is shown: this set never moves with
    it. Read the range off the wire, not off the editor.

    DEFAULT IS EMPTY: storing is disabled until the owner designates
    disposable slots, because nobody but the owner knows what lives in
    their banks."""
    raw, _source = get_store_slots_spec()
    return _parse_slots(raw)


def _parse_slots(raw: str) -> set[int]:
    slots: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, _, b = part.partition("-")
            try:
                slots.update(range(int(a), int(b) + 1))
            except ValueError:
                pass
        else:
            try:
                slots.add(int(part))
            except ValueError:
                pass
    return {n for n in slots if 0 <= n <= 511}


#: Issue #43, measured 2026-09-05 on firmware 12.x: a single fn 0x19 user-cab
#: read DISCONNECTED the FM9's MIDI and the unit needed a power cycle to come
#: back. Ordinary reads immediately before it were fine. The read is off by
#: default at the transport layer: refused before any frame is built. Since
#: 2026-09-19 no install needs it: the write is FM9-Edit's own captured
#: layout, acked per frame, and the slot's name is read back with fn 0x01
#: sub 0x4B, the read the editor itself makes (read_user_cab_name).
CAB_READ_FLAG = "TONECOMMAND_ALLOW_CAB_READ"
CAB_READ_REFUSED = (
    "user-cab read (fn 0x19) is disabled: on firmware 12.x it disconnects the "
    "FM9's MIDI and the unit needs a power cycle to recover (issue #43). "
    "Installs do not need it: a .syx cab goes in through /api/install-cab "
    "and is verified by the unit's own name read; a WAV goes in through "
    "Fractal's Cab-Lab 4 (free) at 48 kHz, then select the slot from here. "
    "Set " + CAB_READ_FLAG + "=1 only to investigate on a unit you are "
    "prepared to power cycle."
)


#: The Cab block's bank id for the player's own IRs (0 FACTORY 1, 1 FACTORY
#: 2, 2 USER, 3 LEGACY, 4 SCRATCHPAD), the bank a Bundle-Map means by Bank=2.
USER_CAB_BANK_ID = 2


def cab_read_guard() -> None:
    """Refuse the fn 0x19 read unless the operator opted in. First statement
    of every entry point that could lead to it, so nothing is built or sent
    before the check."""
    import os
    if os.environ.get(CAB_READ_FLAG, "").strip() != "1":
        raise RuntimeError(CAB_READ_REFUSED)


@dataclass
class CabInstall:
    """What install_user_cab_slot did. `verified` is True only when the
    unit's own per-slot name read (fn 0x01 sub 0x4B, the read FM9-Edit
    makes after its writes) shows a cab in the slot afterwards and, when
    the caller named the cab it expected (a bundle map does), that name.
    `note` is the one-line account for the API and the UI."""
    cf: object
    slot: int
    verified: bool
    note: str
    name_before: str | None = None
    name_after: str | None = None
    acks: int = 0
    landed: bool = False      # the unit reports a cab in the slot afterwards

    @property
    def editor(self) -> str:
        """As FM9-Edit lists it: one flat bank, 1-based."""
        return f"U1.{self.slot + 1:04d}"


@dataclass
class SetResult:
    ok: bool
    detail: str
    display_before: float | str | None
    display_after: float | str | None


def _settle(dev, seconds: float) -> None:
    """Wait for the unit to settle, scaled by the handle's settle_scale (1 by
    default, so a stand-in object without the attribute waits in full; a
    rehearsal twin sets 0, #247)."""
    scale = getattr(dev, "settle_scale", 1.0)
    if scale:
        time.sleep(seconds * scale)


class FM9:
    #: #212: what this class talks to. An FM3 is the same family through the
    #: same code, addressed with its own model byte (FM3 below).
    LABEL = "FM9"
    PORT_HINT = "fm9"
    #: #308: what the front panel adds to a wire preset number. 1 on the FM9
    #: unless its owner says otherwise in Settings (#349, numbering_offset).
    EDITOR_OFFSET = p.FM9_EDITOR_OFFSET

    #: #247: how long this handle waits for the unit to settle, as a
    #: fraction of each wait. 1 for every real device; a rehearsal twin
    #: (fm9.sim.sim_from_reading) sets 0, since the simulator answers at once.
    settle_scale: float = 1.0


    def __init__(self, registry: Registry | None = None, port_hint: str | None = None,
                 ports=None):
        """`ports=(inp, outp)` injects transport objects (used by fm9.sim for
        hardware-free testing); default discovers the real FM9 over mido."""
        self.reg = registry or Registry()
        if ports is not None:
            self.inp, self.outp = ports
        else:
            # Issue #172: the transport picks the binding (python-rtmidi
            # through mido, or supriya-midi on a Python it has no wheel for)
            # and hands back the same port shape the simulator uses.
            from fm9 import midi_transport
            try:
                if self.PORT_HINT == "fm3":
                    self.inp, self.outp = midi_transport.open_ports("fm3", exact_name=port_hint)
                else:
                    self.inp, self.outp = midi_transport.open_ports(port_hint or self.PORT_HINT)
            except midi_transport.TransportError as e:
                raise FM9NotFound(str(e))
        # Before the first frame below: a model that restricts what it sends
        # wraps the port here, so no path in this class can go around it.
        self.outp = self._wrap_output(self.outp)
        # per-effect channel info, refreshed from status dumps
        self._channels: dict[int, int] = {}
        self._current_channel: dict[int, int] = {}
        # preflight: if another process holds the port or the stream is
        # poisoned, reads return garbage while writes appear to work
        # (observed 2026-08-20). Fail loudly instead.
        import atexit
        atexit.register(self.close)     # zombie ports poison later sessions
        self._drain()
        if self.current_preset() is None:
            self.close()
            if self.PORT_HINT == "fm3":
                from fm9 import midi_transport
                raise FM9NotFound(midi_transport.fm3_connection_failure("silent"))
            raise FM9NotFound(
                f"{self.LABEL} port opened but the device did not answer a preset-name "
                "query. Either it is still booting, FM9-Edit is running, or a "
                "zombie process is holding the MIDI port (ps aux | grep python).")
        # #308: only once the unit answered, so a failed connect to one model
        # cannot renumber the presets of another that is still in use.
        p.set_editor_offset(self.numbering_offset())

    def numbering_offset(self) -> int:
        """#349: what this unit adds to a wire number to show it. FM9 units
        differ (some count from 0, some from 1) and the setting that decides it
        is not yet identified, so the owner's Settings choice wins over the
        class default."""
        from fm9 import numbering
        return numbering.get_numbering_start(default=self.EDITOR_OFFSET)

    # What the FM9 can actually answer. Every field here is backed by
    # hardware sessions, not by the manual: SysEx reads answer on the same
    # channel writes go out on, slot names read by number without disturbing
    # the loaded preset (PR #19), and set_param_display already settles and
    # reads back before reporting.
    CAPABILITIES = Capabilities(
        read_path=ReadPath.DEVICE,
        observes_foreign_writes=False,
        reads_slot_names=True,
        reads_slot_state=True,
        verifies_writes=True,
        has_scenes=True,
        stores_presets=True,
        topology=Topology.CONSTRUCTED,   # arbitrary cables, drawn by the caller
        has_modifiers=True,
        installs_files=True,
        can_rename=True,
        # False on measurement, not on omission. The FM9 stores bypass and
        # channel PER SCENE, so every scene fully determines every block and
        # there is no wire encoding for "leave this slot alone". Claiming the
        # capability and swallowing a NO_CHANGE write would be the exact
        # dishonesty Capabilities exists to prevent (#109, #33).
        composable_scene_slots=False,
        # #162: no capture protocol on this firmware (Epic I, I0 waits on
        # Fractal shipping the NAM block for the FM9). The sim overrides this
        # with an in-memory store so Epic I can be built against the primitive.
        plays_captures=False,
    )

    def _wrap_output(self, outp):
        """The FM9 sends through its port as opened."""
        return outp

    def capabilities(self) -> Capabilities:
        caps = self.CAPABILITIES
        if getattr(self, "capture_store", None) is not None:
            from dataclasses import replace
            return replace(caps, plays_captures=True)
        return caps

    # -- #162 capture-slot primitive -----------------------------------------
    # Backed by `capture_store` when one is attached (the sim), else the
    # honest no-captures answer. The real FM9 backend arrives with I4.

    def _captures(self):
        store = getattr(self, "capture_store", None)
        if store is not None:
            return store
        from fm9.captures import NoCaptures
        return NoCaptures()

    def capture_capabilities(self):
        return self._captures().capture_capabilities()

    def list_captures(self) -> list:
        return self._captures().list_captures()

    def install_capture(self, record, raw: bytes, slot: int):
        return self._captures().install_capture(record, raw, slot)

    def remove_capture(self, slot: int):
        return self._captures().remove_capture(slot)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def close(self):
        # mido/CoreMIDI port close can hang forever, leaving a zombie
        # process that holds the port and silently poisons the next
        # session's reads (observed 2026-08-20). Close with a hard deadline.
        import threading

        def _close():
            try:
                self.inp.close()
                self.outp.close()
            except Exception:
                pass
        t = threading.Thread(target=_close, daemon=True)
        t.start()
        t.join(timeout=3.0)

    # --- transport ---

    def _drain(self):
        for _ in self.inp.iter_pending():
            pass

    # NEVER-BRICK GUARD (hard rule, 2026-08-22): this tool must never be
    # able to damage any device. Only function ids that are decoded,
    # hardware-verified, and USER-DATA scoped may ever reach the wire.
    # Firmware update, bootloader, flash, and every unknown function id
    # are structurally unreachable - not policy, architecture. Extending
    # this set requires a hardware-verified decode of the new function
    # and a documented recovery path (power-cycle + preset reselect).
    #
    # The enforcement lives in fm9.safety (lifted there 2026-08-24) so a
    # second device inherits it. It used to be a check inside this method,
    # which protected the FM9 and nothing else.
    SENDABLE_FNS = frozenset({0x01, 0x08, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E,
                              0x13, 0x14, 0x1F})
    guard = sysex_guard("FM9", SENDABLE_FNS)
    #: The preset-dump family (0x77/0x78/0x79), sendable ONLY through
    #: install_preset, which takes nothing but frames the presetfile module
    #: has validated. A separate guard, so no other code path can emit them
    #: and the main surface stays exactly as narrow as it was.
    install_guard = sysex_guard("FM9-preset-install",
                                frozenset({0x77, 0x78, 0x79}))
    #: Likewise for user-cab (IR) installs: the 0x7A/0x7B/0x7C family,
    #: reachable only through install_user_cab with parser-validated
    #: frames. The read REQUEST (fn 0x19) sits in SENDABLE_FNS' spirit but
    #: gets its own guard here too, keeping the main surface untouched.
    cab_guard = sysex_guard("FM9-cab-install",
                            frozenset({0x19, 0x7A, 0x7B, 0x7C}))
    #: #350: the stored-preset READ request (fn 0x03), reachable only through
    #: read_preset_dump, which backs a slot up before a store. A read: the
    #: unit answers with the slot's 0x77/0x78/0x79 dump and nothing is
    #: written. Its own guard, so the main surface stays exactly as narrow.
    dump_read_guard = sysex_guard("FM9-preset-read",
                                  frozenset({p.FN_STORED_PRESET_READ}))
    #: How long one dump read waits for the footer, and how often it tries
    #: (FracTone's reader: 5 attempts, at most 2 of them timeouts, pauses
    #: doubling from 250 ms capped at 2 s).
    dump_read_timeout: float = 3.0
    dump_read_attempts: int = 5
    #: A folder under fm9.slot_backup.root() for this handle's backups, or
    #: None for the root itself (a real unit). The simulator sets "sim".
    backup_subdir = None
    #: What the last store replaced (fm9.slot_backup.StoreBackup), for the
    #: caller's result line.
    last_store_backup = None
    #: A backup taken ahead of a store by backup_before_store: (slot, backup,
    #: monotonic time). Consumed by the next store to that slot.
    _pending_backup = None
    PENDING_BACKUP_MAX_AGE = 120.0

    def _send(self, frame: list[int]):
        if len(frame) > 5 and frame[0] == 0xF0:
            self.guard.check(frame[5])
        self.outp.send(mido.Message("sysex", data=frame[1:-1]))

    def _request(self, frame: list[int], want, timeout: float = 1.0):
        """Send a frame, return first inbound sysex for which want(data) is
        not None. Other frames (broadcasts) are ignored."""
        self._drain()
        self._send(frame)
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self.inp.iter_pending():
                if msg.type != "sysex":
                    continue
                data = list(msg.data)
                got = want(data)
                if got is not None:
                    return got
                nack = p.parse_multipurpose(data)
                if nack is not None and nack[1] != 0x00:
                    fn, code = nack
                    raise RuntimeError(
                        f"device rejected fn 0x{fn:02X}: "
                        f"{RESULT_CODES.get(code, f'result 0x{code:02X}')}")
            _settle(self, 0.005)
        return None

    # --- official surface ---

    def firmware(self):
        return self._request(p.build_get_firmware(),
                             lambda d: d[5:7] if p.is_fractal(d, p.FN_FIRMWARE) else None)

    def firmware_label(self) -> str:
        """The firmware as the unit writes it, e.g. "12.00".

        Two bytes, major and minor, and the minor is shown zero padded to two
        digits because that is how Fractal writes it everywhere and how the
        recipes in this repository record it.
        """
        got = self.firmware()
        if not got or len(got) < 2:
            return ""
        return f"{got[0]}.{got[1]:02d}"

    def current_preset(self) -> tuple[int, str] | None:
        return self._request(p.build_get_patch_name(), p.parse_patch_name)

    def slot_name(self, preset: int) -> p.SlotName | None:
        """A slot's STORED name, read WITHOUT selecting it.

        fn 0x0D takes a preset number and the device answers from flash, so
        the loaded preset and the edit buffer are untouched. Verified over all
        512 slots on fw 12.00: byte-identical to a select-and-read sweep of
        the same unit, with the loaded preset unchanged. Answers carry the
        requested number back, so a stale or current-preset reply is rejected
        rather than misattributed.
        """
        _check_preset_range(preset)

        def want(d):
            got = p.parse_patch_name_full(d)
            return got if got is not None and got.number == preset else None
        return self._request(p.build_get_patch_name(preset), want)

    def is_slot_empty(self, preset: int) -> bool | None:
        """True/False, or None if the slot did not answer."""
        got = self.slot_name(preset)
        return None if got is None else got.empty

    def scan_slots(self, start: int = 0, end: int = 511):
        """Read every slot name in a range without disturbing the device.

        Yields SlotName per answering slot, skipping any that stays silent
        after one retry. Read-only by construction: no select, no write.
        """
        _check_preset_range(start)      # eagerly: a generator body would not
        _check_preset_range(end)        # raise until the first iteration
        if start > end:
            # Scanning nothing and reporting "every slot holds a preset" tells
            # the owner their unit is full when it may be empty.
            raise ValueError(
                f"range {start}-{end} runs backwards: start must not be "
                f"greater than end")

        def walk():
            for n in range(start, end + 1):
                got = self.slot_name(n) or self.slot_name(n)
                if got is not None:
                    yield got
        return walk()

    def first_empty_slot(self, start: int = 0, end: int = 511) -> p.SlotName:
        """The lowest-numbered empty slot in the range.

        A from-scratch build must land somewhere free, and choosing the slot
        is not the caller's problem: this finds one or refuses. Raises
        NoEmptySlot when every slot that answered holds a preset, because
        overwriting someone's work is never the safe fallback.
        """
        for got in self.scan_slots(start, end):
            if got.empty:
                return got
        raise NoEmptySlot(
            f"no empty presets to build on: every slot in {start}-{end} "
            f"(FM9-Edit {p.editor_number(start)}-{p.editor_number(end)}) that "
            "answered holds a preset. Clear one on the unit (or widen the "
            "range) and try again; tools/find_empty_slots.py shows the map.")

    def require_empty_slot(self, preset: int) -> p.SlotName:
        """Gate for building a preset from scratch into a slot.

        Refuses anything but a slot the FM9 itself reports as <EMPTY>, so a
        from-scratch build cannot start by clobbering a preset someone owns.
        Store remains separately whitelisted (see store_preset); this is a
        target check, not a store permission.
        """
        got = self.slot_name(preset)
        if got is None:
            raise FM9NotFound(
                f"preset {p.slot_label(preset)} did not answer a name query")
        if not got.empty:
            raise ValueError(
                f"preset {p.slot_label(preset)} holds {got.name!r}; building "
                "from scratch requires a slot the device reports as <EMPTY>")
        return got

    def current_scene(self) -> int | None:
        return self._request(p.build_get_scene(), p.parse_scene)

    def scene_name(self, scene: int | None = None) -> tuple[int, str] | None:
        return self._request(p.build_get_scene_name(scene), p.parse_scene_name)

    def set_scene(self, scene_1based: int) -> int | None:
        """Returns the scene the device reports after the change."""
        got = self._request(p.build_set_scene(scene_1based), p.parse_scene)
        if got is None:  # some responses race; confirm with a query
            got = self.current_scene()
        return got

    def status_dump(self):
        blocks = self._request(p.build_status_dump(), p.parse_status_dump, timeout=1.5)
        if blocks:
            for b in blocks:
                self._channels[b.effect_id] = max(1, b.channels_supported)
                self._current_channel[b.effect_id] = b.channel
        return blocks

    def get_bypass(self, effect_id: int) -> bool | None:
        got = self._request(p.build_get_bypass(effect_id),
                            lambda d: p.parse_bypass(d))
        return got[1] if got else None

    def set_bypass(self, effect_id: int, bypassed: bool) -> bool | None:
        got = self._request(p.build_set_bypass(effect_id, bypassed), p.parse_bypass)
        if got is None:
            got_b = self.get_bypass(effect_id)
            return got_b
        return got[1]

    def get_channel(self, effect_id: int) -> int | None:
        got = self._request(p.build_get_channel(effect_id), p.parse_channel)
        return got[1] if got else None

    def set_channel(self, effect_id: int, channel_0based: int) -> int | None:
        got = self._request(p.build_set_channel(effect_id, channel_0based), p.parse_channel)
        return got[1] if got else None

    def select_preset(self, preset: int) -> tuple[int, str] | None:
        """Preset switch via PC + CC0 bank (FM9 reads bank from CC0).
        Discards the edit buffer by loading the stored preset."""
        bank, pc = divmod(preset, 128)
        self.outp.send(mido.Message("control_change", control=0, value=bank))
        self.outp.send(mido.Message("program_change", program=pc))
        _settle(self, 0.4)
        return self.current_preset()

    # --- editor protocol (community, fw 11.x) ---

    def _param_echo(self, frame: list[int], effect_id: int, param_id: int,
                    timeout: float = 1.0) -> p.ParamEcho | None:
        def want(d):
            echo = p.parse_param_echo(d)
            if echo and echo.effect_id == effect_id and echo.param_id == param_id:
                return echo
            return None
        return self._request(frame, want, timeout)

    def bulk_read(self, effect_id: int, timeout: float = 1.5) -> list[int] | None:
        """fn=0x1F whole-block read: returns positional wire16 values where
        index == device paramId (channel-blocked across the block's channels)."""
        self._drain()
        self._send(p.build_bulk_read_poll(effect_id))
        deadline = time.time() + timeout
        head = None
        values: list[int] = []
        while time.time() < deadline:
            for msg in self.inp.iter_pending():
                if msg.type != "sysex":
                    continue
                data = list(msg.data)
                h = p.parse_bcast_head(data)
                if h is not None:
                    if h[0] == effect_id:
                        head = h
                    continue
                if head is None:
                    continue
                body = p.parse_bcast_body(data)
                if body is not None:
                    values.extend(body)
                    continue
                if p.is_fractal(data, p.FN_BCAST_END):
                    return values if head and len(values) >= head[1] else values or None
            _settle(self, 0.002)
        return values or None

    def read_grid(self, timeout: float = 2.0):
        """Live routing-grid read (fn 0x01 sub 0x2E). Returns GridCell list."""
        return self._request(p.build_request_grid_layout(), p.parse_grid_layout,
                             timeout)

    def place_block(self, position, effect_id: int):
        """Place a block (or 0 to clear) at a grid cell. Edit buffer only.
        `position` is a GridPos or a plain (row_1based, col_1based) pair:
        the FM9's geometry behind the contract's opaque position (#123).
        Sends the cell-select first; without it the insert lands on the
        device's internal cursor instead of the target cell."""
        row_1based, col_1based = GridPos(*position)
        self._drain()
        self._send(p.build_select_grid_cell(row_1based, col_1based))
        _settle(self, 0.05)
        self._send(p.build_set_grid_cell(row_1based, col_1based, effect_id))
        _settle(self, 0.3)

    def send_preset_file(self, syx_bytes: bytes) -> bool:
        """Send a .syx preset dump (0x77/0x78/0x79 chain addressed to the
        edit buffer) to the device, paced like Fractal-Bot. Loads into the
        volatile edit buffer only; persisting needs store_preset."""
        msgs = []
        i = 0
        while i < len(syx_bytes):
            j = syx_bytes.find(b"\xf7", i)
            if syx_bytes[i] != 0xF0 or j == -1:
                raise ValueError("not a clean .syx sysex stream")
            msgs.append(list(syx_bytes[i:j + 1]))
            i = j + 1
        if not msgs or msgs[0][4] != 0x12:
            raise ValueError(
                f"not an FM9 preset (model byte 0x{msgs[0][4]:02x})" if msgs
                else "empty .syx file")
        self._drain()
        for m in msgs:
            self._send(m)
            _settle(self, 0.06)
        _settle(self, 1.0)
        return True

    # --- #350: back up the destination before every store ---

    def _collect_dump(self, frame: list[int], timeout: float):
        """Send one fn 0x03 request; return (frames, problem).

        frames is the dump from its last header through the footer, or None
        when no complete dump arrived. Unsolicited frames are ignored, and a
        second header restarts the dump (the tail of an earlier one)."""
        self._drain()
        self.dump_read_guard.check(frame[5])
        self.outp.send(mido.Message("sysex", data=frame[1:-1]))
        frames: list[list[int]] = []
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self.inp.iter_pending():
                if msg.type != "sysex":
                    continue
                d = list(msg.data)
                if len(d) < 5 or tuple(d[:3]) != p.MFR:
                    continue
                fn = d[4]
                if fn == 0x77:
                    frames = [[0xF0, *d, 0xF7]]
                elif fn == 0x78 and frames:
                    frames.append([0xF0, *d, 0xF7])
                elif fn == 0x79 and frames:
                    frames.append([0xF0, *d, 0xF7])
                    return frames, ""
                else:
                    nack = p.parse_multipurpose(d)
                    if nack is not None and nack[0] == frame[5] and nack[1] != 0x00:
                        code = nack[1]
                        return None, ("the unit rejected the read: " +
                                      RESULT_CODES.get(code, f"result 0x{code:02X}"))
                    continue
                deadline = max(deadline, time.time() + 1.0)   # still flowing
            _settle(self, 0.005)
        if not frames:
            return None, "no reply"
        return None, f"header and {len(frames) - 1} chunk(s), no footer"

    def read_preset_dump(self, preset: int) -> bytes:
        """A stored preset's complete dump, as .syx bytes, read WITHOUT
        selecting it (fn 0x03). Raises BackupFailed when no complete, valid
        dump for exactly this preset arrives after the retries."""
        from fm9 import presetfile
        from fm9.slot_backup import BackupFailed
        _check_preset_range(preset)
        frame = p.build_get_stored_preset(preset)
        problem, timeouts, attempt = "", 0, 0
        for attempt in range(1, self.dump_read_attempts + 1):
            frames, problem = self._collect_dump(frame, self.dump_read_timeout)
            if frames is None:
                if problem.startswith("the unit rejected"):
                    break                   # a refusal does not get better
                timeouts += 1
            else:
                raw = bytes(b for f in frames for b in f)
                try:
                    pf = presetfile.parse(raw)
                except presetfile.PresetFileError as e:
                    problem = f"the dump did not parse: {e}"
                else:
                    if p.stored_dump_header_ok(pf.source_slot, preset):
                        return raw
                    problem = (f"the dump's header names preset "
                               f"{pf.source_slot}, not {preset}")
                    break                   # not transient: do not retry
            if timeouts >= 2 or attempt == self.dump_read_attempts:
                break
            _settle(self, min(0.25 * (2 ** (attempt - 1)), 2.0))
        raise BackupFailed(
            f"could not read preset {p.slot_label(preset)} from the unit "
            f"after {attempt} attempt(s) (last: {problem})")

    def _check_store_slot(self, slot: int) -> None:
        allowed = get_store_slots()
        if not allowed:
            raise PermissionError(
                "storing is disabled: no store slots configured. Set "
                "TONECOMMAND_STORE_SLOTS (env or .env) with slots on YOUR "
                "unit that are safe to overwrite")
        if slot not in allowed:
            raise PermissionError(
                f"store to slot {p.slot_label(slot)} refused: configured store "
                f"slots are {p.slot_set_label(allowed)}")

    def backup_before_store(self, slot: int):
        """Back up `slot` now, ahead of a store to it, and hold the backup
        for that store. Callers that change the edit buffer before storing
        (gallery install, rename, clear, compose) call this FIRST, so a
        backup that fails stops them before anything is sent at all.

        Returns a fm9.slot_backup.StoreBackup. Raises BackupFailed (nothing
        was sent) when the slot holds a preset that could not be read,
        written and verified; an <EMPTY> slot needs no backup.
        """
        from fm9 import slot_backup
        self._check_store_slot(slot)
        _check_preset_range(slot)
        got = self.slot_name(slot) or self.slot_name(slot)
        if got is None:
            raise slot_backup.BackupFailed(
                f"store to slot {p.slot_label(slot)} refused: the slot did not "
                "answer a name query, so it could not be backed up. Nothing "
                "was sent.")
        if got.empty:
            backup = slot_backup.StoreBackup(slot, None, True, None)
        else:
            # The read must not disturb what the store will write. Whether
            # fn 0x03 touches the edit buffer is not yet measured on our unit,
            # so the loaded preset is read (settled) before and after it, and
            # any change refuses the store rather than writing old content.
            _settle(self, 0.1)
            loaded = self.current_preset() or self.current_preset()
            try:
                raw = self.read_preset_dump(slot)
                path = slot_backup.save(slot, got.name, raw,
                                        slot_backup.base_for(self))
            except (slot_backup.BackupFailed, OSError) as e:
                raise slot_backup.BackupFailed(
                    f"store to slot {p.slot_label(slot)} refused: could not back "
                    f"up {got.name!r} first ({e}). Nothing was sent.") from e
            now = self.current_preset() or self.current_preset()
            if loaded is None or now != loaded:
                raise slot_backup.BackupFailed(
                    f"store to slot {p.slot_label(slot)} refused: the loaded "
                    f"preset read {loaded!r} before the backup read and "
                    f"{now!r} after it, so the edit buffer may no longer hold "
                    f"what was meant to be stored. Nothing was stored; the "
                    f"backup is at {path}.")
            backup = slot_backup.StoreBackup(slot, got.name, False, str(path))
        self._pending_backup = (slot, backup, time.monotonic())
        return backup

    def discard_pending_backup(self) -> None:
        self._pending_backup = None

    def _backup_for_store(self, slot: int):
        """The backup a store to `slot` is about to rely on: the one taken
        ahead by backup_before_store when it is for this slot and fresh,
        otherwise a new one. Consumed either way."""
        held = self._pending_backup
        self._pending_backup = None
        if held is not None and held[0] == slot and \
                time.monotonic() - held[2] <= self.PENDING_BACKUP_MAX_AGE \
                and self._still_holds(held[1]):
            backup = held[1]
        else:
            self.backup_before_store(slot)
            backup = self._pending_backup[1]
            self._pending_backup = None
        self.last_store_backup = backup
        return backup

    def _still_holds(self, backup) -> bool:
        """The slot still reads as it did when `backup` was taken. A held
        backup is used only if nothing (the front panel, FM9-Edit) stored to
        the slot in between, judged by the name it reads now."""
        got = self.slot_name(backup.slot)
        if got is None:
            return False
        if backup.empty:
            return got.empty
        return not got.empty and got.name == backup.replaced

    def store_preset(self, slot: int):
        """Persist the working buffer to a preset slot. Only slots the user
        has designated via TONECOMMAND_STORE_SLOTS; refuses everything else,
        and refuses everything when nothing is configured. The slot is
        backed up first (#350); a store whose backup fails sends nothing."""
        allowed = get_store_slots()
        if not allowed:
            raise PermissionError(
                "storing is disabled: no store slots configured. Set "
                "TONECOMMAND_STORE_SLOTS (env or .env), e.g. "
                "TONECOMMAND_STORE_SLOTS=133-148 (WIRE numbers, which FM9-Edit "
                f"shows as {p.editor_number(133)}-{p.editor_number(148)}), "
                "choosing slots on YOUR unit that are safe to overwrite")
        if slot not in allowed:
            raise PermissionError(
                f"store to slot {p.slot_label(slot)} refused: configured store "
                f"slots are {p.slot_set_label(allowed)}")
        self.last_store_backup = None
        self._backup_for_store(slot)        # raises, nothing sent, on failure
        self._drain()
        self._send(p.build_store_preset(slot))
        _settle(self, 1.5)
        return self.current_preset()

    def load_preset_buffer(self, raw: bytes, name: str | None = None):
        """Dump a validated preset file into the EDIT BUFFER, rename it there
        when `name` is given, and stop: nothing is stored. This is the first
        half of install_preset, split out (#155/#164) so a caller can change
        the loaded preset (repoint its Cab block) and then store exactly
        once. Volatile only; the whitelist is checked at store time.
        """
        from fm9 import presetfile
        pf = presetfile.parse(raw)          # re-validated at this boundary
        # FM9-Edit's own recipe, captured on the wire 2026-09-03: a sub 0x27
        # "prepare", then the preset dumped into the EDIT BUFFER (header
        # 7F 7F) with FLOW CONTROL (the device acks every frame with a 0x64;
        # firing frames blind drops chunks and the body never lands), then a
        # STORE (sub 0x26) of the buffer to the slot.
        frames = presetfile.for_edit_buffer(pf)
        self._drain()
        # prepare: fn 0x01 sub 0x27, all-zero payload; device replies.
        self._request(p.envelope(0x01, [0x27] + [0x00] * 14),
                      lambda d: True if len(d) > 5 and d[4] == 0x01
                      and d[5] == 0x27 else None, timeout=1.0)
        for frame in frames:
            self.install_guard.check(frame[5])
            self._send_await_dump_ack(frame)
        _settle(self, 0.3)
        # Rename via the device's OWN name command on the buffer (not by
        # patching the file body: rewriting the name in the dump and
        # recomputing the footer produced a body the device rejected, so
        # the slot stored empty). The dump populated the buffer; rename it,
        # then the caller stores.
        if name and name.strip():
            self._send(p.build_rename_preset(name.strip()[:32]))
            _settle(self, 0.3)
            pf.name = name.strip()[:32]     # so verification expects this
        return pf

    def install_preset(self, raw: bytes, slot: int, name: str | None = None):
        """Send a validated preset file to a whitelisted slot.

        The recipe is the official editor's own store path (Ghidra-decoded
        upstream): the file's frames verbatim, header retargeted to `slot`.
        When `name` is given, the embedded preset name is replaced first
        and the footer refolded, so the slot ends up carrying the owner's
        chosen name. The host-to-device direction is hardware-UNVERIFIED
        territory, so the caller must verify by reading the slot's name
        back; this method only transmits. Same whitelist, same refusals,
        as store_preset: this writes flash. load_preset_buffer then one
        store (sub 0x26).
        """
        allowed = get_store_slots()
        if not allowed:
            raise PermissionError(
                "installing is disabled: no store slots configured. Set "
                "TONECOMMAND_STORE_SLOTS (env or .env) with slots on YOUR "
                "unit that are safe to overwrite")
        if slot not in allowed:
            raise PermissionError(
                f"install to slot {p.slot_label(slot)} refused: configured "
                f"store slots are {p.slot_set_label(allowed)}")
        from fm9 import presetfile
        presetfile.parse(raw)               # a bad file is refused before the backup read
        self.last_store_backup = None
        self._backup_for_store(slot)        # before the buffer is touched (#350)
        pf = self.load_preset_buffer(raw, name)
        self._send(p.build_store_preset(slot))   # fn 0x01 sub 0x26, allowed
        _settle(self, 1.5)                     # let flash settle before reads
        return pf

    def _send_await_dump_ack(self, frame, timeout: float = 2.0):
        """Send one dump frame and wait for the device's 0x64 ack.

        The FM9 acks each 0x77/0x78/0x79 frame with `fn 0x64 [acked-fn] ..`.
        Waiting for it is the flow control that keeps chunks from being
        dropped; the sim answers instantly, real hardware in a few ms.
        """
        self.outp.send(mido.Message("sysex", data=frame[1:-1]))
        want = frame[5]                     # the fn we expect acked
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self.inp.iter_pending():
                if msg.type != "sysex":
                    continue
                d = list(msg.data)
                if len(d) > 5 and d[4] == 0x64 and d[5] == want:
                    return d
            _settle(self, 0.002)
        return None                         # proceed; the read-back is the judge

    def install_user_cab(self, raw: bytes, slot: int, filename: str = ""):
        """Send a validated IR file to a whitelisted user-cab slot.

        Same discipline as install_preset: parser-validated frames only,
        their own guard, a whitelist with an empty default. The model-byte
        rewrite (artists export IRs under whatever device their editor
        had) and the slot addressing are UNVERIFIED on hardware until the
        first live install; callers verify via read_user_cab.
        """
        allowed = get_cab_slots()
        if not allowed:
            raise PermissionError(
                "IR installs are disabled: no user-cab slots configured. "
                "Set TONECOMMAND_CAB_SLOTS (env or .env), e.g. "
                "TONECOMMAND_CAB_SLOTS=0-15 for what the editor shows as "
                "User Cab 1-16, choosing slots on YOUR unit that are safe "
                "to overwrite")
        if slot not in allowed:
            raise PermissionError(
                f"IR install to user cab {slot + 1} (index {slot}) refused: "
                f"configured cab slots are "
                f"{sorted(allowed)[0]}-{sorted(allowed)[-1]}")
        return self.install_user_cab_slot(raw, slot, filename).cf

    def read_user_cab_addr(self, idx: int, tag: int, timeout: float = 4.0):
        """Request the user cab at (idx, tag) back via fn 0x19.

        Returns (head_payload, chunk_payloads) when the device answered,
        else None. An empty slot still ANSWERS (all-0x7F body per the
        upstream capture), which is what makes read-probing a destination
        safe and conclusive before any write. Not on firmware 12.x, where
        the read itself hangs the port (issue #43): see cab_read_guard.
        """
        cab_read_guard()
        req = p.envelope(0x19, [(idx >> 7) & 0x7F, idx & 0x7F, tag & 0x7F])
        self.cab_guard.check(req[5])
        self._drain()
        self.outp.send(mido.Message("sysex", data=req[1:-1]))
        deadline = time.time() + timeout
        head, chunks, done = None, [], False
        while time.time() < deadline and not done:
            for msg in self.inp.iter_pending():
                if msg.type != "sysex":
                    continue
                data = list(msg.data)
                if len(data) < 6 or data[:3] != list(p.MFR):
                    continue
                if data[4] == 0x7A:
                    head = data[5:-1]
                elif data[4] == 0x7B:
                    chunks.append(data[5:-1])
                elif data[4] == 0x7C:
                    done = True
                    break
            _settle(self, 0.005)
        if head is None and not chunks:
            return None
        return (head or [], chunks)

    #: Why an install that was acked but whose name did not read back as
    #: expected is reported unverified. One line, as the API shows it.
    CAB_NAME_MISMATCH = ("the unit accepted every frame but the slot's name "
                         "reads back differently; check it in FM9-Edit's "
                         "cab manager (refresh its list) or audition it")

    def read_user_cab_name(self, slot: int, timeout: float = 1.5) -> str | None:
        """The name the unit holds for flat user-cab `slot`, or None when
        it did not answer. fn 0x01 sub 0x4B with the same two slot bytes
        as the write head: captured from FM9-Edit right after its write
        (issue #43, 2026-09-19), decoded to the cab's name, and read on
        hardware for ten slots at once with no hang; an empty slot answers
        `<EMPTY>`. Safe where fn 0x19 is not."""
        if not 0 <= slot <= cabfile.MAX_SLOT:
            raise ValueError(f"user cab slot {slot} is out of range")
        req = p.envelope(0x01, [0x4B, 0, 0, 0, 0, 0,
                                *cabfile.head_index_bytes(slot),
                                0, 0, 0, 0, 0, 0, 0])

        def want(d):
            if len(d) > 21 and d[4] == 0x01 and d[5] == 0x4B:
                raw = p.unpack_chunked(list(d[6:-1])[14:], p.NAME_FIELD_LEN)
                return raw.split(b"\x00")[0].decode("ascii", "replace")
            return None
        return self._request(req, want, timeout=timeout)

    def _await_ack(self, fn: int, timeout: float = 1.0) -> bool:
        """True once the unit answers fn 0x64 `<fn> 00` for the frame just
        sent (captured: FM9-Edit gets one per cab frame, within 10 ms)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self.inp.iter_pending():
                if msg.type != "sysex":
                    continue
                got = p.parse_multipurpose(list(msg.data))
                if got is not None and got[0] == fn:
                    return got[1] == 0
            _settle(self, 0.002)
        return False

    def _send_cab_frames(self, frames: list[list[int]]) -> int:
        """Send a retargeted cab dump one frame at a time, each after the
        previous one's ack. A missing or non-zero ack stops the send right
        there, so the unit never receives a body for a head it refused."""
        self._drain()
        acked = 0
        for i, frame in enumerate(frames):
            self.cab_guard.check(frame[5])
            self.outp.send(mido.Message("sysex", data=frame[1:-1]))
            if not self._await_ack(frame[5]):
                raise RuntimeError(
                    f"the unit did not acknowledge cab frame {i + 1} of "
                    f"{len(frames)} (fn 0x{frame[5]:02X}); stopped there, "
                    f"{acked} frame(s) were accepted before it")
            acked += 1
        return acked

    def _cab_whitelist_check(self, slot: int) -> None:
        if not 0 <= slot <= cabfile.MAX_SLOT:
            raise ValueError(f"user cab slot {slot} is out of range "
                             f"(0 to {cabfile.MAX_SLOT}, FM9-Edit's U1.0001 "
                             f"to U1.{cabfile.MAX_SLOT + 1})")
        allowed = get_cab_slots()
        if not allowed:
            raise PermissionError(
                "IR installs are disabled: no user-cab slots configured. "
                "Set TONECOMMAND_CAB_SLOTS (env or .env) with 0-based slots "
                "(FM9-Edit's U1.0001 is 0), choosing cabs on YOUR unit that "
                "are safe to overwrite")
        if slot not in allowed:
            holds = self.read_user_cab_name(slot)
            held = (f"; it holds {holds!r} now" if holds
                    and not p.is_empty_slot_name(holds) else
                    "; it is empty now" if holds else "")
            raise PermissionError(
                f"IR install to user cab slot {slot} (FM9-Edit U1."
                f"{slot + 1:04d}) refused: it is outside "
                f"TONECOMMAND_CAB_SLOTS{held}")

    def install_user_cab_slot(self, raw: bytes, slot: int, filename: str = "",
                              expect_name: str | None = None) -> CabInstall:
        """Send a validated IR to flat user-cab `slot` (0-based; FM9-Edit's
        U1.0001 is 0) and read the slot's name back.

        The frames are FM9-Edit's own captured layout (issue #43); each is
        sent only after the unit acked the previous one; nothing here
        consults cab_read_guard or sends fn 0x19 (that read hangs firmware
        12.x and stays behind read_user_cab_addr's guard). verified is
        True when the name read back afterwards is a cab (not <EMPTY>) and,
        when the caller expects one, that name.
        """
        self._cab_whitelist_check(slot)
        cf = cabfile.parse(raw, filename)   # re-validated at this boundary
        before = self.read_user_cab_name(slot)
        frames = cabfile.retarget(cf, slot)
        acks = self._send_cab_frames(frames)
        _settle(self, 0.2)          # the unit took ~120 ms to ack the tail
        after = self.read_user_cab_name(slot)
        landed = bool(after) and not p.is_empty_slot_name(after)
        verified = landed and (expect_name is None or after == expect_name)
        where = f"user cab slot {slot} (U1.{slot + 1:04d})"
        if verified:
            note = f"{where} now reads {after!r}: verified by the unit"
        elif after is None:
            note = (f"{where}: every frame acked but the unit did not answer "
                    "the name read; check it in FM9-Edit's cab manager")
        else:
            note = (f"{where} reads {after!r}"
                    + (f", expected {expect_name!r}" if expect_name else "")
                    + f": {self.CAB_NAME_MISMATCH}")
        return CabInstall(cf, slot, verified, note, before, after, acks,
                          landed)

    def install_user_cab_at(self, raw: bytes, bank: int, number: int,
                            filename: str = "",
                            expect_name: str | None = None) -> CabInstall:
        """A Bundle-Map destination: `Bank` is the Cab block's bank id and
        `Number` the 0-based slot in it. On the FM9 the only writable bank
        is 2, USER, one flat list of 1024 (verified 2026-09-19: the preset's
        CABINET_TYPE carries the same number, and a Number of 0 exists in
        the Gift of Tone catalog). Anything else is refused by name."""
        if int(bank) != USER_CAB_BANK_ID:
            raise ValueError(
                f"cab bank {bank} is not the FM9's user bank: a bundle map "
                f"files user IRs under bank {USER_CAB_BANK_ID} (USER); "
                "this cab cannot be installed here")
        return self.install_user_cab_slot(raw, int(number), filename,
                                          expect_name)

    def set_tempo(self, bpm: int):
        """Set the global tempo. Fire and forget, and it says so.

        Public since #109 only so `server.py` stops reaching into `_send` to
        build this frame itself. The behaviour is unchanged and is deliberately
        NOT device-general: a global tempo is a Fractal concept here, so this
        stays off the adapter contract rather than forcing a device without one
        to invent it.

        No read-back. There is no known tempo read on this firmware, so this
        returns nothing rather than implying a verified write. The caller
        reporting `ok` for an unverified send is a separate defect, #110.
        """
        self._send(p.build_set_tempo(int(bpm)))

    def rename_preset(self, name: str):
        self._drain()
        self._send(p.build_rename_preset(name))
        _settle(self, 0.2)

    def rename_scene(self, scene_1based: int, name: str):
        self._drain()
        self._send(p.build_set_scene_name(scene_1based - 1, name))
        _settle(self, 0.2)

    def read_display_name(self, effect_id: int, param_id: int) -> str | None:
        """Read a param's display string via the type-name query (sub 0x1F)."""
        def want(d):
            got = p.parse_type_name_response(d)
            if got and got[0] == effect_id and got[1] == param_id:
                return got[2]
            return None
        return self._request(p.build_get_type_name(effect_id, param_id), want,
                             timeout=0.8)

    def mod_source_name(self, slot_1based: int) -> str | None:
        """Read the display name of a modifier slot's current source."""
        return self.read_display_name(p.mod_slot_eid(slot_1based), p.MOD_PID_SOURCE)

    def read_modifier(self, slot_1based: int) -> list[int] | None:
        """The slot's raw field values, as the device holds them."""
        return self.bulk_read(p.mod_slot_eid(slot_1based))

    def find_donor_slot(self, skip: set[int] | None = None) -> tuple[int, list[int]] | None:
        """A modifier slot in this preset that the DEVICE built, to copy the
        transfer curve from.

        Finding 12: bindings written from scratch come out reversed or dead,
        and the working practice is to clone a proven slot and retarget only
        its target ids. A slot the owner made on the front panel is proven by
        the fact that it exists and works, which is a stronger guarantee than
        anything this project can construct out of defaults.

        `skip` is how the caller keeps its OWN from-scratch slots out of the
        pool. A slot this tool built out of MOD_DEFAULT_FIELDS looks exactly
        like a device-built one from here, so cloning it would launder a
        default into something the log calls a clone, one slot at a time.
        """
        skip = skip or set()
        for slot in range(1, p.MOD_SLOT_COUNT + 1):
            if slot in skip:
                continue
            vals = self.read_modifier(slot)
            if vals and len(vals) > p.MOD_PID_TARGET_PARAM \
                    and vals[p.MOD_PID_TARGET_EFFECT]:
                return slot, vals
        return None

    def bind_modifier(self, slot_1based: int, target_effect_id: int,
                      target_param_id: int, source_ordinal: int,
                      donor: list[int] | None = None,
                      min_norm: float | None = None,
                      max_norm: float | None = None) -> bool:
        """Bind a modifier slot: pedal/controller source -> block parameter.
        Edit buffer only. Returns whether a donor curve was used.

        The write ORDER is not a style choice. Finding 17: rewrite the slot's
        own fields as continuous writes FIRST, then the target effect id, the
        target param id and the source as discrete writes, in that order.
        Verified across sixteen presets, two of them ear-confirmed. The
        earlier code here did it the other way round, targets first and a
        partial curve after, which is the shape finding 16 describes: it reads
        healthy immediately, survives a store, and comes back with target and
        source zeroed once the preset reloads.

        A fresh slot is ALL zeroes, curve included, and a zero curve maps
        every pedal position to zero, so a bind that does not write the curve
        is a bind that silently does nothing.
        """
        eid = p.mod_slot_eid(slot_1based)
        if donor:
            fields = {pid: donor[pid] / 65534 for pid in p.MOD_FIELD_PIDS
                      if pid < len(donor)}
        else:
            fields = dict(p.MOD_DEFAULT_FIELDS)
        # The caller's range floor outranks the donor's, since that is the one
        # thing they asked for by name.
        if min_norm is not None:
            fields[p.MOD_PID_MIN] = min_norm
        if max_norm is not None:
            fields[p.MOD_PID_MAX] = max_norm

        for pid in p.MOD_FIELD_PIDS:
            if pid not in fields:
                continue
            self._drain()
            self._send(p.build_set_param_continuous(eid, pid, fields[pid]))
            _settle(self, 0.08)
        for pid, val in ((p.MOD_PID_TARGET_EFFECT, target_effect_id),
                         (p.MOD_PID_TARGET_PARAM, target_param_id),
                         (p.MOD_PID_SOURCE, source_ordinal)):
            self._drain()
            self._send(p.build_set_param_discrete(eid, pid, val))
            _settle(self, 0.15)
        return bool(donor)

    def clear_modifier(self, slot_1based: int) -> None:
        """Detach a modifier slot, leaving the parameter to its own value.

        Zeroing the target and the source is what the device itself does to a
        slot that fails its load-time validation (finding 16), so it is the
        device's own idea of an empty slot rather than ours.
        """
        eid = p.mod_slot_eid(slot_1based)
        for pid in (p.MOD_PID_TARGET_EFFECT, p.MOD_PID_TARGET_PARAM,
                    p.MOD_PID_SOURCE):
            self._drain()
            self._send(p.build_set_param_discrete(eid, pid, 0))
            _settle(self, 0.15)

    def plan_splice(self, row_1based: int, at_col: int) -> dict:
        """What a splice at this cell WOULD do, without doing any of it.

        Split out of splice_block because the answer has to be shown before
        anyone approves it. Two of the consequences are not equivalent:
        re-selecting the preset puts the slid blocks back, while nothing puts
        a spent pass-through cell back on its own, since shunts cannot be
        re-inserted (finding 8). Discarding the whole edit is the only route,
        and a store makes the loss permanent (finding 27). A confirmation
        that shows both the same way is not informed consent, so they are
        reported separately.

        Refusals carry a `reason` as well as prose, so a caller can say which
        wall it hit rather than a generic no.
        """
        cells = {(c.row + 1, c.col + 1): c for c in (self.read_grid() or [])}
        row = row_1based
        if not any(r == row for (r, _) in cells):
            return {"ok": False, "reason": "empty_row", "moves": [],
                    "detail": f"row {row} is empty; nothing to splice into"}
        if (row, at_col) not in cells:
            return {"ok": False, "reason": "already_free", "moves": [],
                    "detail": f"row {row} col {at_col} is already free, so the "
                              "block can be placed directly rather than spliced"}

        # Slack is the first column right that can absorb the shift: a free
        # cell (nothing lost) or a shunt (spent, and not re-insertable).
        slack = next((c for c in range(at_col + 1, p.GRID_COLS + 1)
                      if (row, c) not in cells or cells[(row, c)].is_shunt), None)
        if slack is None:
            return {"ok": False, "reason": "no_room_right", "moves": [],
                    "detail": f"no free or pass-through cell right of col "
                              f"{at_col} on row {row}: a block would have to "
                              "fall off the end of the grid. Try another preset, "
                              "or free a slot on this row"}

        # Cross-row feeds into the span would be silently broken: the cables
        # redrawn here are same-row only, and multi-row geometry is not decoded.
        foreign = [c for c in range(at_col, slack + 1)
                   if (row, c) in cells
                   and cells[(row, c)].cable_in_mask & ~(1 << row)]
        if foreign:
            return {"ok": False, "reason": "fed_from_another_row", "moves": [],
                    "detail": f"cells {foreign} on row {row} are fed from "
                              "another row, and the same-row redraw would "
                              "silently break routing this code does not model"}

        moves = []
        for col in range(slack - 1, at_col - 1, -1):
            cell = cells.get((row, col))
            if cell is None or cell.effect_id is None:
                continue                       # a shunt in the span: it dies
            fam = self.reg.family_of_effect_id(cell.effect_id)
            moves.append({"effect_id": cell.effect_id,
                          "family": fam[0] if fam else None,
                          "instance": fam[1] if fam else None,
                          "from_col": col, "to_col": col + 1})
        return {"ok": True, "reason": "", "row": row, "at_col": at_col,
                "slack_col": slack, "moves": moves,
                "spends_shunt": (row, slack) in cells,
                "detail": ""}

    def splice_block(self, row_1based: int, at_col: int, effect_id: int,
                     settle: float = 0.35) -> dict:
        """Insert a block into a PACKED row, shifting neighbours right.

        add_block can only replace a free pass-through cell, and real presets
        keep none before the amp (issue #10). Splicing needs three things that
        are all verified on hardware: blocks displace without loss (finding
        25), cables can be removed selectively (finding 24), and same-row
        draws work on rows 2-5 (findings 6 and 20).

        What it will do is decided by plan_splice, so a caller can show the
        consequences first and execute the same decision afterwards.
        """
        intent = self.plan_splice(row_1based, at_col)
        if not intent["ok"]:
            return dict(intent, moved=[])
        row, slack = intent["row"], intent["slack_col"]

        moved = []
        for move in intent["moves"]:
            col = move["from_col"]
            self.place_block((row, col), 0)    # clear frees the cell AND cables
            _settle(self, settle)
            self.place_block((row, col + 1), move["effect_id"])
            _settle(self, settle)
            moved.append((move["effect_id"], col, col + 1))

        self.place_block((row, at_col), effect_id)
        _settle(self, settle)

        # Clearing destroys cables, so redraw the whole disturbed span.
        after = {(c.row + 1, c.col + 1): c for c in (self.read_grid() or [])}
        span = sorted(c for (r, c) in after if r == row and c >= max(1, at_col - 1))
        for a, b in zip(span, span[1:]):
            if b == a + 1:
                self.connect_cells(row, a, row)
                _settle(self, settle)

        cells_after = self.read_grid() or []
        final = {(c.row + 1, c.col + 1): c for c in cells_after}
        placed = final.get((row, at_col))
        # The verify read can race the write. It either misses the block (the
        # read returns the pre-splice grid, KNOWN_QUIRKS 2026-08-29) or shows it
        # with a type id that has not resolved yet: a GATE reads back a transient
        # eid 18 for a beat before settling to its real 146. Both false-failed a
        # splice that took, and with fail-fast that abandoned the rest of a
        # from-empty build (#46). So poll briefly for the exact id, then fall
        # back to what is actually provable: a non-shunt block now sits in the
        # cell we spliced into, and it is not one of the blocks we slid over, so
        # it can only be the one we just placed. scene_alive below still proves
        # the signal path. Never a blind pass.
        if placed is None or placed.effect_id != effect_id:
            deadline = time.time() + 2.0
            while time.time() < deadline:
                _settle(self, max(settle, 0.15) * 2)
                cells_after = self.read_grid() or []
                final = {(c.row + 1, c.col + 1): c for c in cells_after}
                placed = final.get((row, at_col))
                if placed is not None and placed.effect_id == effect_id:
                    break
        # "nothing breaks" has to be proven by walking Input to Output over the
        # real cable masks. Counting members, or even counting cells with no
        # input cable, passes for a block that is present and stranded off the
        # path - the silent-preset class this project keeps meeting.
        st = {b.effect_id: b for b in self.status_dump() or []}
        alive, why = scene_alive(cells_after, st, self.reg)
        moved_eids = {m[0] for m in moved}
        landed = (placed is not None and not placed.is_shunt
                  and (placed.effect_id == effect_id
                       or placed.effect_id not in moved_eids))
        return {
            "ok": landed and alive,
            "placed_at": (row, at_col),
            "moved": moved,
            "slack_col": slack,
            "spent_a_shunt": intent["spends_shunt"],
            "alive": alive,
            "detail": (f"spliced in, live signal path confirmed: {why}"
                       if landed and alive else
                       f"block did not land at row {row} col {at_col}"
                       if not landed
                       else f"NO LIVE SIGNAL PATH after splice: {why}"),
        }

    def connect_cells(self, src_row: int, src_col: int, dest_row: int,
                      disconnect: bool = False):
        op = p.ROUTING_DISCONNECT if disconnect else p.ROUTING_CONNECT
        self._drain()
        self._send(p.build_set_grid_routing(src_row, src_col, dest_row, op))
        _settle(self, 0.25)

    def plan_reorder(self, moving_eid: int, ref_eid: int,
                     position: str = "before") -> dict:
        """What a same-row reorder WOULD do, without doing it (#49).

        Signal-chain order matters: delay belongs before reverb, drive before
        the amp. This moves one block relative to another on the same row.
        Like plan_splice it is split out so the consequences can be shown
        before anyone approves, and it holds to the same modelled geometry:
        one row, a contiguous run of real blocks, no cross-row feeds. Anything
        outside that is refused by name rather than guessed at, because a grid
        move this code cannot cable correctly is a silent-preset waiting to
        happen.
        """
        cells = {(c.row, c.col): c for c in (self.read_grid() or [])}
        mcell = next((c for c in cells.values() if c.effect_id == moving_eid), None)
        rcell = next((c for c in cells.values() if c.effect_id == ref_eid), None)
        if moving_eid == ref_eid:
            return {"ok": False, "reason": "same_block",
                    "detail": "a block cannot be reordered relative to itself"}
        if mcell is None:
            return {"ok": False, "reason": "moving_not_found",
                    "detail": f"effect {moving_eid} is not on the grid"}
        if rcell is None:
            return {"ok": False, "reason": "ref_not_found",
                    "detail": f"reference effect {ref_eid} is not on the grid"}
        if mcell.row != rcell.row:
            return {"ok": False, "reason": "cross_row",
                    "detail": f"the two blocks are on different rows "
                              f"({mcell.row + 1} vs {rcell.row + 1}); cross-row "
                              "reorder is not modelled by the same-row redraw"}
        row = mcell.row
        lo, hi = min(mcell.col, rcell.col), max(mcell.col, rcell.col)
        # Every column between them must be a real block on this row: a gap or
        # a pass-through in the run would be destroyed and could not be put
        # back (shunts are not re-insertable, finding 8).
        run = []
        for col in range(lo, hi + 1):
            c = cells.get((row, col))
            if c is None or c.is_shunt or c.effect_id is None:
                return {"ok": False, "reason": "run_not_contiguous",
                        "detail": f"row {row + 1} col {col + 1} between the two "
                                  "blocks is empty or a pass-through; reorder "
                                  "across a gap is not modelled"}
            run.append(c)
        # A cross-row feed into the run would be silently broken by the
        # same-row redraw, exactly as plan_splice guards against. row is
        # 0-based here, and walk() feeds a same-row cable as bit (row+1), so
        # that is the block's own-row bit to mask off.
        own = 1 << (row + 1)
        foreign = [c.col + 1 for c in run if c.cable_in_mask & ~own]
        if foreign:
            return {"ok": False, "reason": "fed_from_another_row",
                    "detail": f"cells {foreign} on row {row + 1} are fed from "
                              "another row; the same-row redraw would break "
                              "routing this code does not model"}
        cur_order = [c.effect_id for c in run]
        new_order = [e for e in cur_order if e != moving_eid]
        idx = new_order.index(ref_eid)
        insert_at = idx if position == "before" else idx + 1
        new_order.insert(insert_at, moving_eid)
        cols = list(range(lo, hi + 1))
        return {"ok": True, "reason": "", "row": row, "cols": cols,
                "cur_order": cur_order, "new_order": new_order,
                "noop": new_order == cur_order,
                "detail": ""}

    def reorder_block(self, moving_eid: int, ref_eid: int,
                      position: str = "before", settle: float = 0.35) -> dict:
        """Move one block before/after another on the same row (#49).

        Rewrites the contiguous run the two blocks belong to into the new
        order and redraws the disturbed span, then proves Input->Output still
        walks (scene_alive) rather than trusting a member count. What it will
        do is decided by plan_reorder, so the consequences shown and the work
        done are the same decision.

        The run's columns are unchanged in number and position; only which
        block sits in each changes. Each cleared cell becomes a pass-through
        first, then takes its new block, mirroring splice_block. The verify
        read is settle-aware for the same reason (a fresh placement reads back
        a transient id, KNOWN_QUIRKS), and it never passes blind.
        """
        intent = self.plan_reorder(moving_eid, ref_eid, position)
        if not intent["ok"]:
            return dict(intent, reordered=[])
        if intent["noop"]:
            return dict(intent, reordered=[], detail="already in that order; "
                        "nothing to move")
        row, cols, new_order = intent["row"], intent["cols"], intent["new_order"]

        # Clear the run to pass-throughs (frees cells and their cables), then
        # lay the new order back into the same columns.
        for col in cols:
            self.place_block((row + 1, col + 1), 0)
            _settle(self, settle)
        for col, eid in zip(cols, new_order):
            self.place_block((row + 1, col + 1), eid)
            _settle(self, settle)

        # Clearing destroyed cables; redraw the whole disturbed span same-row,
        # including the boundary into the run's first column.
        after = {(c.row, c.col): c for c in (self.read_grid() or [])}
        span = sorted(c for (r, c) in after
                      if r == row and c >= max(0, cols[0] - 1))
        for a, b in zip(span, span[1:]):
            if b == a + 1:
                self.connect_cells(row + 1, a + 1, row + 1)
                _settle(self, settle)

        # Verify: the run holds exactly the new order, and the path still
        # walks. Poll briefly past the settle window before judging.
        def read_run():
            g = {(c.row, c.col): c for c in (self.read_grid() or [])}
            return [g.get((row, col)) for col in cols], g
        placed, grid = read_run()
        want = new_order
        got = [c.effect_id if c else None for c in placed]
        if got != want:
            deadline = time.time() + 2.0
            while time.time() < deadline:
                time.sleep(max(settle, 0.15) * 2)
                placed, grid = read_run()
                got = [c.effect_id if c else None for c in placed]
                if got == want:
                    break
        cells_after = list(grid.values())
        st = {b.effect_id: b for b in self.status_dump() or []}
        alive, why = scene_alive(cells_after, st, self.reg)
        ordered = got == want
        return {
            "ok": ordered and alive,
            "row": row + 1,
            "cols": [c + 1 for c in cols],
            "new_order": new_order,
            "alive": alive,
            "reordered": [(eid, c + 1) for c, eid in zip(cols, new_order)],
            "detail": (f"reordered, live signal path confirmed: {why}"
                       if ordered and alive else
                       f"run did not land in the requested order "
                       f"(wanted {want}, got {got})" if not ordered
                       else f"NO LIVE SIGNAL PATH after reorder: {why}"),
        }

    def get_param_wire(self, spec: ParamSpec, channel: int | None = None) -> int | None:
        """Read one param's wire16 value via bulk read. `channel` 0..3 picks the
        channel copy; defaults to the block's current channel."""
        values = self.bulk_read(spec.effect_id)
        if not values:
            return None
        if spec.effect_id not in self._channels:
            # unpopulated channel cache silently collapses every channel
            # read to channel A (issue #12); populate before indexing
            self.status_dump()
        chans = max(1, self._channels.get(spec.effect_id, 1))
        stride = len(values) // chans if chans > 1 else len(values)
        if channel is None:
            # channel cache goes stale after set_channel/scene changes; a
            # live 0x0B query is cheap and keeps reads on the right channel
            live = self.get_channel(spec.effect_id)
            if live is not None:
                self._current_channel[spec.effect_id] = live
            channel = self._current_channel.get(spec.effect_id, 0)
        idx = min(channel, chans - 1) * stride + spec.param_id
        if idx >= len(values):
            idx = spec.param_id
        return values[idx] if idx < len(values) else None

    def get_param_display(self, spec: ParamSpec) -> float | str | None:
        wire = self.get_param_wire(spec)
        if wire is None:
            return None
        if spec.kind == "enum":
            return wire
        if spec.dmin is None or spec.dmax is None:
            return wire / 65534
        return round(p.normalized_to_display(wire / 65534, spec.dmin, spec.dmax,
                                             spec.scale), 2)

    def set_param_display(self, spec: ParamSpec, display_value: float) -> SetResult:
        """Set a continuous param by display value, with read-back verify."""
        if spec.dmin is None or spec.dmax is None:
            return SetResult(False, f"{spec.name} has no calibrated range", None, None)
        before = self.get_param_display(spec)
        normalized = p.display_to_normalized(display_value, spec.dmin, spec.dmax, spec.scale)
        frame = p.build_set_param_continuous(spec.effect_id, spec.param_id, normalized)
        self._param_echo(frame, spec.effect_id, spec.param_id, timeout=0.3)
        # The device applies the write asynchronously; a bulk read fired too
        # soon returns the pre-write value. Settle, then verify with retries.
        target = min(spec.dmax, max(spec.dmin, display_value))
        quantum = (spec.dmax - spec.dmin) / 65534 * 2 + 1e-6
        tol = max(quantum, 0.02)
        after = None
        ok = False
        for _ in range(4):
            _settle(self, 0.15)
            after = self.get_param_display(spec)
            if isinstance(after, (int, float)) and abs(after - target) <= tol:
                ok = True
                break
        return SetResult(ok, "read back on the unit" if ok else f"read-back mismatch: {after}",
                         before, after)

    def set_params_batch(self, items: list) -> list:
        """Write several params on ONE block in a burst, then verify them all
        with a single settle + bulk read (issue #47 lever 2). Items are
        (spec, display_value) and MUST share an effect_id.

        The point is fewer round trips: instead of N x (write + its own
        settle-and-read loop), it is N writes then ONE read that checks them
        all. The never-write-blind guarantee is preserved exactly: every param
        is verified against that read, and any that does not match is retried on
        the full single-param path (set_param_display, with its own settle
        loop). A silently dropped write therefore still fails and still gets
        another chance, never a false 'verified'.
        """
        items = [(s, v) for s, v in items
                 if s.dmin is not None and s.dmax is not None]
        if not items:
            return []
        eid = items[0][0].effect_id
        # Resolve the block's live channel and channel count once (as
        # get_param_wire does), so the batch decodes the same cells a
        # per-param read would.
        if eid not in self._channels:
            self.status_dump()
        chans = max(1, self._channels.get(eid, 1))
        live = self.get_channel(eid)
        if live is not None:
            self._current_channel[eid] = live
        channel = self._current_channel.get(eid, 0)

        def decode(values, spec):
            if not values:
                return None
            stride = len(values) // chans if chans > 1 else len(values)
            idx = min(channel, chans - 1) * stride + spec.param_id
            if idx >= len(values):
                idx = spec.param_id
            wire = values[idx] if idx < len(values) else None
            if wire is None:
                return None
            return round(p.normalized_to_display(
                wire / 65534, spec.dmin, spec.dmax, spec.scale), 2)

        before_raw = self.bulk_read(eid) or []
        befores = {id(spec): decode(before_raw, spec) for spec, _ in items}
        # Burst the writes. _param_echo confirms each was RECEIVED; the batch
        # read below is what confirms each LANDED.
        for spec, disp in items:
            normalized = p.display_to_normalized(disp, spec.dmin, spec.dmax, spec.scale)
            frame = p.build_set_param_continuous(eid, spec.param_id, normalized)
            self._param_echo(frame, eid, spec.param_id, timeout=0.3)
        time.sleep(0.4)
        after_raw = self.bulk_read(eid) or []
        results = []
        for spec, disp in items:
            target = min(spec.dmax, max(spec.dmin, disp))
            quantum = (spec.dmax - spec.dmin) / 65534 * 2 + 1e-6
            tol = max(quantum, 0.02)
            after = decode(after_raw, spec)
            before = befores.get(id(spec))
            if isinstance(after, (int, float)) and abs(after - target) <= tol:
                results.append(SetResult(True, "read back on the unit (batched)",
                                         before, after))
            else:
                # Did not land in the batch read: retry it on the full path,
                # which settles and re-reads on its own. No false pass.
                results.append(self.set_param_display(spec, disp))
        return results

    def set_param_wire(self, spec: ParamSpec, wire: int) -> SetResult:
        """Set a parameter to an EXACT wire value, verified by integer equality.

        For restoring a snapshot, this is the only correct write. Going back
        through display units loses parameters whose meaning is the raw wire
        rather than a position on a calibrated scale: a cab slot is an ordinal
        stored directly in the wire, so display 1.64 on a 0-1023 scale came
        back as cab 1 instead of cab 105 and an undo silently loaded the wrong
        cabinet.

        The continuous path is right for both kinds. For a calibrated
        parameter it reproduces the value; for an ordinal it writes the
        ordinal, which is the same reasoning that makes a continuous 0.0 the
        way to select ordinal 0 (see set_param_ordinal).

        Verification is integer equality, not a tolerance, because there is a
        single correct answer and we already know exactly what it is.
        """
        before = self.get_param_wire(spec)
        wire = max(0, min(65534, int(wire)))
        if before == wire:
            return SetResult(True, "already there", before, before)

        # Two encodings exist and the parameter does not say which it uses.
        # For a calibrated parameter the wire is a normalized 0-65534 position
        # and the continuous frame reproduces it. For an ordinal-bearing one
        # the wire IS the ordinal and a continuous write gets scaled against
        # the parameter's own range instead: writing cab 105 that way landed
        # on cab 1, because 105/65534 of the way along 0-1023 is 1.64.
        #
        # spec.kind does not separate them (CABINET_TYPE1 declares float while
        # holding an ordinal), so rather than guess from metadata this tries
        # both and lets the read-back decide. That is only sound because the
        # check is integer equality against a value we already know.
        attempts = (
            ("continuous", lambda: p.build_set_param_continuous(
                spec.effect_id, spec.param_id, wire / 65534)),
            ("ordinal", lambda: (p.build_set_param_discrete(
                spec.effect_id, spec.param_id, wire) if wire else
                p.build_set_param_continuous(spec.effect_id, spec.param_id, 0.0))),
        )
        after = None
        for how, build in attempts:
            self._param_echo(build(), spec.effect_id, spec.param_id, timeout=0.3)
            for _ in range(3):
                _settle(self, 0.15)
                after = self.get_param_wire(spec)
                if after == wire:
                    return SetResult(True, f"read back on the unit ({how})",
                                     before, after)
        return SetResult(False, f"read-back mismatch: wanted {wire}, got {after}",
                         before, after)

    def set_param_ordinal(self, spec: ParamSpec, ordinal: int) -> SetResult:
        """Set a discrete (enum/type) param by roster ordinal.

        Ordinal 0 CANNOT go through the discrete path: a sub 09 frame with
        a zero value is the device's zeroed-GET no-op, so the set silently
        does nothing (caught by recipe replay in the sim, 2026-08-22 -
        which also means earlier zero-ordinal sets like Small Room reverb
        may never have landed; verify on hardware). Send a continuous 0.0
        instead, which writes wire 0 = ordinal 0.
        """
        before = self.get_param_display(spec)
        if ordinal == 0:
            frame = p.build_set_param_continuous(spec.effect_id, spec.param_id, 0.0)
        else:
            frame = p.build_set_param_discrete(spec.effect_id, spec.param_id, ordinal)
        self._param_echo(frame, spec.effect_id, spec.param_id, timeout=0.6)
        after = self.get_param_display(spec)
        return SetResult(True, "sent (discrete)", before, after)


# --- #212: the FM3, read-only, through this same module -----------------------

class ReadOnly(RuntimeError):
    """A write was asked of a device ToneCommand only reads for now."""


FM3_READ_ONLY = ("The FM3 is read-only in ToneCommand for now, apart from "
                 "switching presets and scenes, turning blocks on and off, "
                 "switching their channels and changing the amp, reverb and "
                 "delay settings measured on a real FM3. Full support is "
                 "tracked in #40.")

#: #40: said when a setting has not been measured on an FM3 yet.
FM3_NOT_MAPPED = ("{what} is not one of the FM3 settings ToneCommand has measured "
                  "yet, so it is not changed. The FM3 can change: amp Level, "
                  "Balance, Gain, Bass, Mid, Treble, Master and Presence; reverb "
                  "and delay Mix, Level and Balance; reverb Time, High Cut and "
                  "Predelay; delay Time and Feedback (#40).")


class ReadOnlyOut:
    """The FM3's MIDI output. Every sender in FM9 reaches the wire through
    this object, including the paths that call outp.send directly, so being
    read-only is a property of the port rather than of each method.

    SysEx passes only in the exact forms protocol.fm3_allowed lists, and is
    then addressed to the FM3's model byte. Program change and the bank
    controller (CC0) pass: that is how presets are switched. Anything else is
    refused before the wire."""

    def __init__(self, port, model: int = p.MODEL_FM3):
        self.port = port
        self.model = model

    def send(self, msg):
        if msg.type == "sysex":
            frame = [0xF0, *msg.data, 0xF7]
            if not p.fm3_allowed(frame):
                raise ReadOnly(FM3_READ_ONLY)
            frame = p.readdress(frame, self.model)
            self.port.send(mido.Message("sysex", data=frame[1:-1]))
            return
        if msg.type == "program_change" or (msg.type == "control_change" and msg.control == 0):
            self.port.send(msg)
            return
        raise ReadOnly(FM3_READ_ONLY)

    def close(self):
        close = getattr(self.port, "close", None)
        if close:
            close()

    def __getattr__(self, name):
        return getattr(self.port, name)


class FM3(FM9):
    """A Fractal FM3 through the FM9 module, read-only except block bypass,
    channel and the settings in fm9/fm3_map.py (#212, #40).

    The FM3 speaks the same gen-3 family protocol, so the official queries
    (names, scenes, status dump, bypass and channel queries, firmware) and
    preset/scene switching work through the FM9 code addressed with the FM3's
    model byte. Block bypass and channel switching are allowed, proven on a
    real FM3. Everything else that changes the sound is refused: the block and
    parameter map, grid and cable encodings were proven on the FM9 only, and
    each needs write-plus-read-back on a real FM3 before it is trusted (#40).
    """

    LABEL = "FM3"
    PORT_HINT = "fm3"
    MODEL = p.MODEL_FM3
    #: #308: the FM3's front panel shows wire 0 as 000 (fw 13.00).
    EDITOR_OFFSET = 0

    def numbering_offset(self) -> int:
        """#349: the FM9 numbering setting does not apply to the FM3."""
        return self.EDITOR_OFFSET

    CAPABILITIES = Capabilities(
        read_path=ReadPath.DEVICE,
        reads_slot_names=True,
        has_scenes=True,
        topology=Topology.FIXED,
    )

    def _wrap_output(self, outp):
        return ReadOnlyOut(outp, self.MODEL)

    #: #308: the FM3 is reached through a USB MIDI interface on its 5-pin
    #: DIN (it has no MIDI over USB), sometimes a wireless one. A bank change
    #: and a program change sent back to back give the interface no room, so
    #: the program change waits this long behind the bank.
    BANK_TO_PROGRAM_GAP = 0.03

    def select_preset(self, preset: int) -> tuple[int, str] | None:
        """Select by bank (CC0) then program change, read where the unit
        landed, and send the pair once more if it landed elsewhere (#308).

        A preset select only switches what is loaded, which the unit's own
        knob does too; nothing here changes a stored preset, so a second
        send is safe. The caller still compares the result with what it
        asked for and reports a mismatch, so a select that misses twice is
        said, not hidden."""
        _check_preset_range(preset)
        bank, pc = divmod(preset, 128)
        got = None
        # #308: what was sent and where the unit landed, per attempt, so a
        # miss can be reported with the evidence (the caller logs it).
        self.last_select = []
        for gap in (self.BANK_TO_PROGRAM_GAP, self.BANK_TO_PROGRAM_GAP * 4):
            self.outp.send(mido.Message("control_change", control=0, value=bank))
            _settle(self, gap)
            self.outp.send(mido.Message("program_change", program=pc))
            _settle(self, 0.4)
            got = self.current_preset()
            self.last_select.append({"cc0": bank, "program": pc,
                                     "gap_ms": round(gap * 1000),
                                     "landed": got[0] if got else None})
            if got is not None and got[0] == preset:
                return got
        return got

    def capabilities(self) -> Capabilities:
        return self.CAPABILITIES

    #: #40: a block switch is read back after the unit settles. The FM3's
    #: echo arrives before the switch shows in its status dump, so the
    #: page's re-read straight after a tap showed the old state and the tap
    #: looked like it did nothing. Each try waits this long, then reads.
    SWITCH_SETTLE = (0.15, 0.3, 0.6)

    def _settled(self, read, want):
        got = None
        for wait in self.SWITCH_SETTLE:
            _settle(self, wait)
            got = read()
            if got == want:
                break
        return got

    def set_bypass(self, effect_id: int, bypassed: bool) -> bool | None:
        """Switch, then read the block back once the unit has settled: the
        answer is what the unit reports, not the echo."""
        echo = super().set_bypass(effect_id, bypassed)
        got = self._settled(lambda: self.get_bypass(effect_id), bool(bypassed))
        return echo if got is None else got

    def set_channel(self, effect_id: int, channel_0based: int) -> int | None:
        """As set_bypass: the channel the unit reports once settled."""
        echo = super().set_channel(effect_id, channel_0based)
        got = self._settled(lambda: self.get_channel(effect_id), int(channel_0based))
        return echo if got is None else got

    def bulk_read(self, effect_id: int, timeout: float = 1.5):
        """A documented no-send: parameter values are not read on the FM3,
        whose parameter map differs from the FM9 registry (#40)."""
        return None

    def _refuse(self, *a, **k):
        raise ReadOnly(FM3_READ_ONLY)

    # Every method that changes the unit, refused before a frame is built.
    # The port would refuse each of them anyway; this says so sooner.
    # Block bypass and channel are NOT refused: both were proven on a real
    # FM3 (fw 13.00) by write and read-back with tools/fm3_first_edit.py
    # (#40), and protocol.fm3_allowed lets exactly those frames through.
    # Edit buffer only, like every write here; nothing is stored.
    # #40: settings are NOT refused wholesale any more. The ones measured on
    # a real FM3 (fm9/fm3_map.py) are read and written at the FM3's own
    # parameter id, below, and protocol.fm3_allowed lets exactly those knob
    # writes through. Exact-wire and model (ordinal) writes stay refused.
    set_param_wire = set_param_ordinal = _refuse

    #: How long to wait for a block read. A 5-pin MIDI link carries about
    #: 3 KB a second; the biggest measured block (the amp, 576 values) came
    #: back in under 0.6 s on the tester's FM3.
    FM3_READ_TIMEOUT = 2.5
    #: After the end frame, listen this much longer for anything late.
    FM3_READ_TAIL = 0.05

    def _fm3_spec(self, spec: ParamSpec) -> ParamSpec | None:
        """The same setting addressed the FM3's way, on the scale measured
        on an FM3; None when it has not been measured."""
        from dataclasses import replace
        from . import fm3_map
        m = fm3_map.lookup(spec.family, spec.param_id, spec.instance)
        if m is None or spec.effect_id != fm3_map.EFFECT_IDS.get(spec.family):
            return None
        return replace(spec, param_id=m.word, kind="float",
                       dmin=m.dmin, dmax=m.dmax, scale=m.scale)

    def _fm3_read_block(self, effect_id: int) -> tuple[list[int | None], int] | None:
        """The block read, decoded as the FM3 sends it: (values, total).

        The reply is the Gen-3 burst (0x74 head, 0x75 chunks that each open
        with their own word count, 0x76 end). On the tester's FM3 behind a
        wireless MIDI link every head and chunk arrived a few bytes short
        (2026-11-21), losing only the tail of each chunk, so a chunk is
        decoded as far as its bytes go, and `total` is the count the chunks
        declare: the per-channel stride comes from it, not from what
        arrived."""
        self._drain()
        self._send(p.build_bulk_read_poll(effect_id))
        deadline = time.time() + self.FM3_READ_TIMEOUT
        head = False
        values: list[int | None] = []
        total = 0
        while time.time() < deadline:
            for msg in self.inp.iter_pending():
                if msg.type != "sysex":
                    continue
                data = list(msg.data)
                if p.is_fractal(data, p.FN_BCAST_HEAD) and len(data) >= 7:
                    if p.decode14(data[5], data[6]) == effect_id:
                        head, values, total = True, [], 0
                    continue
                if head and p.is_fractal(data, p.FN_BCAST_BODY) and len(data) >= 8:
                    declared = p.decode14(data[5], data[6])
                    if declared == 0:
                        declared = (len(data) - 8) // 3
                    raw = data[7:-1] if len(data) == 8 + 3 * declared else data[7:]
                    words = min(declared, len(raw) // 3)
                    values.extend(p.unpack_value16(raw[i], raw[i + 1], raw[i + 2])
                                  for i in range(0, 3 * words, 3))
                    # Words lost from this chunk's tail keep their places as
                    # None, so every later value stays at its own index.
                    values.extend([None] * (declared - words))
                    total += declared
                    continue
                if head and p.is_fractal(data, p.FN_BCAST_END):
                    deadline = min(deadline, time.time() + self.FM3_READ_TAIL)
            _settle(self, 0.002)
        return (values, total) if any(v is not None for v in values) else None

    def _fm3_wire(self, s: ParamSpec, channel: int | None = None) -> int | None:
        """One value of an FM3-addressed spec (from _fm3_spec)."""
        got = self._fm3_read_block(s.effect_id)
        if got is None:
            return None
        values, total = got
        if s.effect_id not in self._channels:
            self.status_dump()
        chans = max(1, self._channels.get(s.effect_id, 1))
        stride = total // chans if chans > 1 else total
        if channel is None:
            live = self.get_channel(s.effect_id)
            if live is not None:
                self._current_channel[s.effect_id] = live
            channel = self._current_channel.get(s.effect_id, 0)
        idx = min(channel, chans - 1) * stride + s.param_id
        return values[idx] if idx < len(values) else None

    @staticmethod
    def _fm3_display(s: ParamSpec, wire: int | None):
        if wire is None:
            return None
        # + 0.0 turns -0.0 (a level at exactly 0 dB) into 0.0
        return round(p.normalized_to_display(wire / 65534, s.dmin, s.dmax, s.scale), 2) + 0.0

    def fm3_settings(self, family: str, channel: int, channels: int) -> dict[int, float]:
        """Every measured setting of one block, from ONE block read (#40):
        {FM9 registry param id: screen value}. The page polls this, so it
        must not cost a read per setting. `channel`/`channels` come from
        the status dump the caller already has. A value lost on the link
        is left out rather than guessed."""
        from . import fm3_map
        eid = fm3_map.EFFECT_IDS.get(family)
        got = self._fm3_read_block(eid) if eid is not None else None
        if not got:
            return {}
        values, total = got
        chans = max(1, channels)
        stride = total // chans if chans > 1 else total
        base = min(channel, chans - 1) * stride
        out: dict[int, float] = {}
        for (fam, pid), m in fm3_map.PARAMS.items():
            i = base + m.word
            if fam != family or i >= len(values) or values[i] is None:
                continue
            out[pid] = round(p.normalized_to_display(
                values[i] / 65534, m.dmin, m.dmax, m.scale), 2) + 0.0
        return out

    def get_param_wire(self, spec: ParamSpec, channel: int | None = None) -> int | None:
        """A measured setting's value (#40); None for one not measured,
        which is never read through the FM9's map."""
        s = self._fm3_spec(spec)
        return None if s is None else self._fm3_wire(s, channel)

    def get_param_display(self, spec: ParamSpec) -> float | str | None:
        s = self._fm3_spec(spec)
        return None if s is None else self._fm3_display(s, self._fm3_wire(s))

    def set_param_display(self, spec: ParamSpec, display_value: float) -> SetResult:
        """Set a measured setting and read it back (#40). One that has not
        been measured on an FM3 is refused before anything is sent."""
        s = self._fm3_spec(spec)
        if s is None:
            raise ReadOnly(FM3_NOT_MAPPED.format(what=spec.label or spec.name))
        before = self._fm3_display(s, self._fm3_wire(s))
        normalized = p.display_to_normalized(display_value, s.dmin, s.dmax, s.scale)
        frame = p.build_set_param_continuous(s.effect_id, s.param_id, normalized)
        self._param_echo(frame, s.effect_id, s.param_id, timeout=0.3)
        target = min(s.dmax, max(s.dmin, display_value))
        if s.scale == "log10":
            # one wire step near the top of a log scale is wider than near
            # the bottom; allow two steps where the target sits
            step = s.dmax * (1 - (s.dmin / s.dmax) ** (2 / 65534))
        else:
            step = (s.dmax - s.dmin) / 65534 * 2
        tol = max(step + 1e-6, 0.02)
        after = None
        for _ in range(4):
            _settle(self, 0.15)
            after = self._fm3_display(s, self._fm3_wire(s))
            if isinstance(after, (int, float)) and abs(after - target) <= tol:
                return SetResult(True, "read back on the unit", before, after)
        return SetResult(False, f"read-back mismatch: {after}", before, after)

    def set_params_batch(self, items: list) -> list:
        """One write and read-back per setting (#40). A setting not measured
        on an FM3 gets a failed result in words; the others still go."""
        out = []
        for spec, value in items:
            if self._fm3_spec(spec) is None:
                out.append(SetResult(False, FM3_NOT_MAPPED.format(
                    what=spec.label or spec.name), None, None))
            else:
                out.append(self.set_param_display(spec, value))
        return out
    set_tempo = _refuse
    rename_preset = rename_scene = store_preset = send_preset_file = _refuse
    load_preset_buffer = install_preset = _refuse
    backup_before_store = read_preset_dump = _refuse
    install_user_cab = install_user_cab_slot = install_user_cab_at = _refuse
    install_capture = remove_capture = _refuse
    place_block = splice_block = connect_cells = reorder_block = _refuse
    bind_modifier = clear_modifier = _refuse
