# Active Analog Stereo Chorus scalar qualification

This focused slice retains either existing bypass state for the already
measured Chorus1/channelA Analog Stereo controls on exact MK2 FW33.02.20261113.

| Shared setting | III word | Existing range |
| --- | ---: | --- |
| CHORUS_DEPTH |4|0-100percent|
| CHORUS_MIX |10|0-50percent|

The existing model ordinal, word count, channelA, instance1, exact firmware
identity, step/range/zero laws, modifier ownership, independent formatted
display readback and complete unrelated-state preservation remain unchanged.
A bypass change after Review invalidates the immutable baseline even though
either initial state can qualify. This is not permission to enable an effect.

No model selection, extra effect/instance/channel, level, controller, routing,
scene, Store, NAM/IR/global operation, default capability or physicalMK1
qualification is added. Default connections remain read-only. The ordinary
single-setting AI/Review/Confirm/SEND caller can use the existing measured
rows when an explicit qualified writer is selected. The older two-Reverb and
three-Amp/Delay/Reverb batch profiles are NOT widened by this context change.

Explicit external mute remains mandatory for qualification. Retaining Level
does not prove equal loudness. Partial or unknown results stop/latch without
retry, automatic rollback or saved-preset reload.

## Software and native evidence

Software cases cover active/bypassed exact writes and separate restoration,
no-op/zero laws, model/channel/layout/identity/target/modifier guards, complete
Review-baseline retention, bad preflight displays and uncertain post-write
outcomes. Both actual registered plan and streaming routes are tested through
Review/Confirm/SEND with isolated fake provider/MIDI; those tests are not a
real-provider or physical-device acceptance claim.

Native qualification on this new source is PENDING. Do not deploy or advertise
this slice as hardware-proven from synthetic tests alone. Before writes:
fresh target329 baseline and independent editor comparison, current power/mute
confirmation and one MIDI owner. Use only329, noStore, preserve326/328. Then
small reviewed scalar changes, independent editor/device/full-state checks,
separately reviewed restoration, restored bypass/eight maps where applicable,
final independent editor and fresh complete original comparison.
