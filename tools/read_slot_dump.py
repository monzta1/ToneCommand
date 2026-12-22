#!/usr/bin/env python3
"""Read one stored preset's complete dump off the unit, READ-ONLY (#350).

    python tools/read_slot_dump.py 140                 # wire slot 140
    python tools/read_slot_dump.py 140 --out /tmp/x.syx
    python tools/read_slot_dump.py 140 --twice         # read it twice, compare
    TONECOMMAND_SIM=1 python tools/read_slot_dump.py 140

This is the read every store now takes first to back the slot up: fn 0x03
with the WIRE preset number, answered with the 0x77 header, 0x78 chunks and
0x79 footer. Nothing is written to the unit and nothing is selected; the
preset you are playing stays loaded. Stop the ToneCommand server first: only
one process may hold the FM9's MIDI port.

It prints the slot's name (fn 0x0D), what came back, whether it parses, the
preset number in the dump's header, and whether the loaded preset is the
same before and after. `--twice` reads again and says whether the two dumps
are byte-identical, which is the round-trip property a restore relies on.
"""
import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from fm9 import presetfile  # noqa: E402
from fm9 import protocol as p  # noqa: E402
from fm9.registry import Registry  # noqa: E402
from fm9.slot_backup import BackupFailed  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("slot", type=int, help="WIRE slot number, 0-511")
    ap.add_argument("--out", help="also write the dump to this .syx file")
    ap.add_argument("--twice", action="store_true",
                    help="read twice and compare the bytes")
    args = ap.parse_args()
    reg = Registry()
    if os.environ.get("TONECOMMAND_SIM") == "1":
        from fm9.sim import SimFM9
        dev = SimFM9(reg)
    else:
        from fm9.device import FM9
        dev = FM9(reg)
    with dev:
        held = dev.current_preset()
        name = dev.slot_name(args.slot)
        print(f"slot {p.slot_label(args.slot)}: name "
              f"{name.name if name else None!r}"
              f"{' (EMPTY)' if name and name.empty else ''}")
        try:
            raw = dev.read_preset_dump(args.slot)
        except BackupFailed as exc:
            print(f"READ FAILED: {exc}")
            return 1
        pf = presetfile.parse(raw)
        print(f"dump: {len(raw)} bytes, {pf.chunks} chunk(s), header preset "
              f"{pf.source_slot}, embedded name {pf.name!r}, "
              f"sha1 {hashlib.sha1(raw).hexdigest()}")
        if args.twice:
            again = dev.read_preset_dump(args.slot)
            print("second read: " + ("byte-identical" if again == raw else
                                     f"DIFFERS ({len(again)} bytes)"))
        after = dev.current_preset()
        print(f"loaded preset before {held}, after {after}: "
              + ("unchanged" if held == after else "CHANGED"))
    if args.out:
        Path(args.out).write_bytes(raw)
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
