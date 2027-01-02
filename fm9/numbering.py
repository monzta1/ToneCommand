"""#349: where the FM9's preset numbering starts, as its owner set it.

The wire numbers presets 0-511 on every unit. What a person reads is not
fixed: one FM9 shows wire 0 as 001 (FM9-Edit and the front panel), another
(fw 11.00, FM9-Edit 1.03.22) shows wire 3 as 003. The unit has a setting for
this, but which parameter it is has not been identified, so it cannot be read
at connect. The owner says once, in Settings, which way their FM9-Edit counts.

This changes only how a wire number is shown and how a typed number is read.
It never changes a wire number, so the store whitelist (kept in wire numbers)
allows exactly the same slots whichever value is set.

The FM3 is not covered: its numbering is declared by its class (#308).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

#: What a unit nobody has configured shows: wire 0 as 1. Unchanged from
#: before the setting existed, so no current owner sees a different number.
DEFAULT_START = 1
CHOICES = (0, 1)


def numbering_path() -> Path:
    """Beside the other local settings. Gitignored, like store_slots.json."""
    override = os.environ.get("TONECOMMAND_PRESET_NUMBERING_FILE", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parent.parent / "preset_numbering.json"


def get_numbering_start(default: int = DEFAULT_START) -> int:
    """0 or 1: the number the owner's FM9-Edit gives wire preset 0.

    A missing or damaged file reads as the default rather than failing the
    connect: a wrong label is recoverable, a unit that will not open is not.
    """
    path = numbering_path()
    if path.exists():
        try:
            got = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return default
        if isinstance(got, dict) and got.get("start") in CHOICES \
                and not isinstance(got.get("start"), bool):
            return int(got["start"])
    return default


def set_numbering_start(start) -> int:
    """Persist the owner's choice. Refuses anything but 0 or 1."""
    if isinstance(start, bool) or start not in CHOICES:
        raise ValueError(f"preset numbering starts at 0 or 1, not {start!r}")
    numbering_path().write_text(json.dumps({"start": int(start)}) + "\n",
                                encoding="utf-8")
    return int(start)
