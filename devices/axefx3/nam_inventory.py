"""Pure NAM name-inventory selection, not a scanner, converter or installer.

Derived from the experimental installer inventory rule. Names establish only
what the approved scanner reported; they never replace full-memory hashes,
fresh device identity, backup, explicit flash consent or write verification.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Slot:
    number: int
    name: str
    occupied: bool

    def __post_init__(self):
        if type(self.number) is not int or not 1 <= self.number <= 256:
            raise ValueError('NAM slot must be an integer 1-256')
        if (type(self.name) is not str or not 1 <= len(self.name) <= 27
                or self.name != self.name.strip()
                or any(not 32 <= ord(c) <= 126 for c in self.name)):
            raise ValueError('A complete printable NAM name is required')
        if (type(self.occupied) is not bool
                or self.occupied != (self.name != '<EMPTY>')
                or self.name.upper() == 'EMPTY'):
            raise ValueError('Unknown names or inconsistent occupancy are not free slots')


def _inventory(slots, capacity):
    # Capacity is supplied by separately verified device/profile policy. This
    # module cannot identify MK1/MK2 or decide how User Cab 2 is provisioned.
    if type(capacity) is not int or capacity not in (128, 256):
        raise ValueError('An explicit supported NAM capacity is required')
    if (type(slots) not in (list, tuple) or len(slots) != capacity
            or any(type(slot) is not Slot for slot in slots)
            or [slot.number for slot in slots] != list(range(1, capacity + 1))):
        raise ValueError('Complete ordered NAM inventory required; missing is not empty')
    return tuple(slots)


def preview(slots, *, capacity):
    """Suggest the first reported empty slot, without selecting/reserving it."""
    rows = _inventory(slots, capacity)
    return dict(slots=[dict(slot=s.number, name=s.name, occupied=s.occupied) for s in rows],
                first_available=next((s.number for s in rows if not s.occupied), None),
                complete=True, readonly=True, reserved=False, installation_authorized=False)


def choose(slots, slot, *, capacity, overwrite_confirmed=False):
    """Validate an explicit UI destination, never auto-select the suggestion.

    This is still only metadata review. An empty-name reading alone is not
    enough to authorize installation, and an overwrite acknowledgement here
    is not flash-write consent or a device-bound executable permit.
    """
    rows = _inventory(slots, capacity)
    if type(slot) is not int or not 1 <= slot <= capacity:
        raise ValueError('Choose a NAM destination explicitly within this capacity')
    if type(overwrite_confirmed) is not bool:
        raise ValueError('Overwrite acknowledgement must be an explicit boolean')
    selected = rows[slot - 1]
    if selected.occupied and not overwrite_confirmed:
        raise ValueError('The selected NAM slot is occupied; explicit overwrite acknowledgement required')
    return selected
