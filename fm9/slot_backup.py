"""Backups of a preset slot taken before every store (#350).

A store overwrites a slot with no way back. So before any store (store,
install, gallery install, rename, clear, compose) the device layer reads
the destination slot's complete dump (fn 0x03, answered with the
0x77/0x78/0x79 stream) and writes it here:

    ~/.tonecommand/backups/<YYYY-MM-DD>/<wire>-<safe name>.syx

The file is read back from disk and parsed with presetfile.parse before
the store is allowed to go ahead. A store whose backup cannot be taken is
refused with nothing sent, unless the slot reads <EMPTY>.

`TONECOMMAND_BACKUP_DIR` moves the root (tests pin it to a temp folder).
A simulator keeps its backups in a `sim` folder under the root, which the
listing below never reads, so a simulated preset can never be "restored"
onto a real unit.

restore() puts the most recent backup for a slot back into that slot
through install_preset: the same whitelist, and the same backup first.
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import presetfile
from . import protocol as p

_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FILE = re.compile(r"^(\d{1,3})-.*\.syx$")


class BackupFailed(PermissionError):
    """The destination could not be backed up, so the store was refused.

    A PermissionError on purpose: every route already answers a refused
    store with the message, and this is a refusal, not a crash."""


@dataclass
class StoreBackup:
    """What a store replaced, and where the copy went."""
    slot: int
    replaced: str | None        # the slot's name before the store; None if empty
    empty: bool
    path: str | None            # the .syx copy; None when the slot was empty

    @property
    def label(self) -> str:
        return p.slot_label(self.slot)

    @property
    def line(self) -> str:
        if self.empty:
            return f"slot {self.label} was empty; nothing to back up"
        return f"slot {self.label} {self.replaced}, backed up to {self.path}"

    def to_dict(self) -> dict:
        return {**asdict(self), "label": self.label, "line": self.line}


def root() -> Path:
    override = os.environ.get("TONECOMMAND_BACKUP_DIR", "").strip()
    return Path(override) if override else Path.home() / ".tonecommand" / "backups"


def base_for(dev) -> Path:
    """The backup folder for a device handle, resolved now (not at import)."""
    sub = getattr(dev, "backup_subdir", None)
    return root() / sub if sub else root()


def safe_name(name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "_", (name or "").strip()).strip("._")
    return clean[:40] or "unnamed"


def save(slot: int, name: str, raw: bytes, base: Path | None = None) -> Path:
    """Write `raw` for `slot`, read it back, parse it, return the path.

    Never overwrites an earlier backup: a second one on the same day gets a
    time suffix. Raises BackupFailed if the copy on disk is not a valid dump.
    """
    day = (base or root()) / time.strftime("%Y-%m-%d")
    day.mkdir(parents=True, exist_ok=True)
    stem = f"{slot}-{safe_name(name)}"
    path = day / f"{stem}.syx"
    n = 1
    while path.exists():
        path = day / f"{stem}-{time.strftime('%H%M%S')}{'' if n == 1 else f'-{n}'}.syx"
        n += 1
    path.write_bytes(raw)
    try:
        pf = presetfile.parse(path.read_bytes())
    except presetfile.PresetFileError as e:
        path.unlink(missing_ok=True)
        raise BackupFailed(f"the backup of slot {p.slot_label(slot)} did not "
                           f"verify on disk: {e}") from e
    if not p.stored_dump_header_ok(pf.source_slot, slot):
        path.unlink(missing_ok=True)
        raise BackupFailed(f"the backup of slot {p.slot_label(slot)} names "
                           f"preset {pf.source_slot} in its header")
    # The unit's header does not name the slot, so the dump's own name is
    # what ties it to the slot that was asked for.
    if (pf.name or "").strip() != (name or "").strip():
        path.unlink(missing_ok=True)
        raise BackupFailed(f"the backup of slot {p.slot_label(slot)} holds "
                           f"{pf.name!r}, but the slot is named {name!r}")
    return path


def list_backups(slot: int | None = None, base: Path | None = None) -> list[dict]:
    """Every backup (of one slot, when given), newest first."""
    top = base or root()
    out = []
    if not top.is_dir():
        return out
    for day in top.iterdir():
        if not (day.is_dir() and _DAY.match(day.name)):
            continue
        for f in day.iterdir():
            m = _FILE.match(f.name)
            if not m or not f.is_file():
                continue
            n = int(m.group(1))
            if slot is not None and n != slot:
                continue
            st = f.stat()
            out.append({"slot": n, "label": p.slot_label(n), "path": str(f),
                        "file": f.name, "day": day.name, "bytes": st.st_size,
                        "_key": (day.name, st.st_mtime_ns, f.name)})
    out.sort(key=lambda r: r["_key"], reverse=True)
    for r in out:
        del r["_key"]
    return out


def latest(slot: int, base: Path | None = None) -> Path | None:
    got = list_backups(slot, base)
    return Path(got[0]["path"]) if got else None


def restore(dev, slot: int, path: str | Path | None = None) -> dict:
    """Store a backup of `slot` back into `slot`.

    `path` picks a specific backup; it must be one listed for this slot
    (no other file on disk can be sent this way). Default: the newest.
    Goes through dev.install_preset, so the whitelist applies and the slot
    is backed up again before it is overwritten.
    """
    known = list_backups(slot, base_for(dev))
    if not known:
        raise FileNotFoundError(f"no backup of slot {p.slot_label(slot)} on file")
    if path is None:
        chosen = Path(known[0]["path"])
    else:
        wanted = Path(path).resolve()
        hits = [Path(k["path"]) for k in known if Path(k["path"]).resolve() == wanted]
        if not hits:
            raise FileNotFoundError(f"{path} is not a backup of slot {p.slot_label(slot)}")
        chosen = hits[0]
    raw = chosen.read_bytes()
    pf = presetfile.parse(raw)              # refuse a damaged file before sending
    dev.install_preset(raw, slot, None)
    backup = getattr(dev, "last_store_backup", None)
    return {"ok": True, "slot": slot, "label": p.slot_label(slot),
            "restored": pf.name, "from": str(chosen),
            "backup": backup.to_dict() if backup else None}
