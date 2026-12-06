# NAM slot-selection foundation

This extraction validates an already-read name inventory and an explicit slot
choice. It has no scanner, SysEx addresses, converter, installer, download,
account workflow, application route or hardware support flag.

An approved caller supplies its independently established capacity (128 or
256) and every slot, in order. Missing, malformed or unreadable information
is not an empty slot. The exact `<EMPTY>` marker and an explicit occupancy
boolean must agree. `preview` suggests the first empty slot, but selects,
reserves and authorizes nothing. The user must choose a destination; an occupied
choice needs a separate overwrite acknowledgement and is never silently moved.

These are synthetic contract tests, not a MK1 or MK2 hardware qualification.
The caller still needs fresh identity/firmware and storage-layout checks.
MK1 User Cab 2 reuse must never be inferred or enabled by this helper. A name
inventory is not a full memory export/hash, backup, flash consent, readback or
recovery guarantee. Another process can change memory after a scan. A future
installer must re-read the actual target and retain those separate protections.

No NAM weights, private preset contents or creator data are bundled here.
The extended local fork's measured installer remains a separate contribution;
this contract does not enable that installer on a different firmware or chassis.
