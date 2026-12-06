# Experimental 33.02 reviewed scalar interface

This focused increment connects the already accepted Release3302AmpWriter to
the existing shared preparation, REVIEW, CONFIRM and SEND stages. It is manual
bounded editing, not a new text planner, full rig builder or provider change.

Set only `TONECOMMAND_AXEFX3_REVIEWED_AMP_3302=1`, declare MK2, and open the
normal authenticated TC link. Other reviewed-Amp experiment flags must be unset.
The connection must match the writer's complete measured firmware identity.
The current preset needs existing Amp 1, channel A, model 0 (59 Bassguy Bright).
Review one Gain or Mid change at a time and explicitly confirm the target and
external audio muting. SEND consumes the ticket even when the outcome fails.

The default connection remains read-only. This does not enable models, extra
parameters, grid edits, cabinets, controller bindings, levels, preset Store,
memory uploads, automatic retry or rollback. Other scenes sharing channel A
are affected by its sound. No physical loudness limit or listening match is
claimed. MK1 requires separate qualification and is refused by this experiment.

Software and exact-source native/browser acceptance are separate evidence.
The previous broad-fork eight-scene test is not a hardware test of this branch.
Its own real browser and unit run is now recorded in the
[native acceptance report](AFX3-3302-REVIEWED-UI-HARDWARE.md), including exact
source, device, before/after values and independent preservation/restoration
checks. Keep this contribution a draft for maintainer review. It has no
dependency on PR304 or the withdrawn Codex contribution.
