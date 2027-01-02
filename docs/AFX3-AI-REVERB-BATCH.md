# Optional two-setting Reverb proposal

Set only `TONECOMMAND_AXEFX3_AI_BATCH_3302=1` to choose this experimental MK2
current-sound consumer. Other reviewed writer flags cannot overlap. Default
connections remain read-only; MK1 cannot opt into a MK2 measurement.

The existing exact measured FW33.02 identity, model/channel/modifier/level and
small-delta bounds remain required. Only existing Small Room Reverb1/channel A
Time and Mix, one or two distinct settings, are offered to the planner. No
scene/channel/bypass/model transitions, new blocks, controllers, level or Store.

Example: "Set the existing Small Room Reverb Time to2 seconds and Mix to17
percent. Keep everything else unchanged and do not save." Both desired values
must be within the fresh observed bounds. The user sees both before/after
rows, shared-channel warning and one Confirm target/mute acknowledgement.
One click-only SEND consumes the entire immutable finite ticket. Expiry,
changed actions/state/device/consent or another plan invalidates it. A failure
after a write stops without retry, automatic rollback or a success claim.
Each setting retains independent device display and complete preservation.
Matching values are checked but not written; UI counts SETs separately.

## Evidence boundary

The unregistered core has separate exact-source native two-setting evidence
in `AFX3-BATCH-SETTINGS.md`. The consuming Windows fork was tested on clean
runtime `ebb4885e364852a15b5db84cb246852635c782a3`, physical MK2, exact measured
FW33.02.20261113 and authorized muted preset329/S1. This is not a claim that
the public host, a different provider, all eight core settings or MK1 were
tested by that run.

In that consuming-fork test, the actual saved Codex account/model produced
Time2.0/Mix17 from1.8/15. Ordinary Chrome Request/Plan/Review/Confirm/SEND showed
both locked rows, required target plus mute, used one Confirm and one SEND,
then exactly two scalar SETs and complete preservation. No HTTP/planner/MIDI
mocks, no write before SEND and no Store. No browser errors. Axe-Edit1.15.04
independently confirmed both active-effect values with model/Level unchanged.
Separate known-state restoration and TC's final full-original checks passed.
Independent old-editor checks passed for the active baseline, changed values
and restored numeric values. Its update popups were closed normally, never
accepted by the test. The additional final post-bypass editor connection did
not complete. An external explorer-launched editor/installer appeared during
that retry, so further editor/hardware work was held for owner clarification.
No installer or update command was issued by the test. That incomplete final
editor retry is retained as negative evidence, not relabelled successful.
The owner then confirmed starting that update. After it completed, the final
independent comparison on their installed1.15.09 passed original Time1.8/Mix15,
model/Level and bypass. A new read-only native capture also exactly matched
the complete original329 state. The test did not invoke an installer.

Public host and consuming fork retain their own read-only adapter imports;
the new runtime modules/UI are compared explicitly before publication. Shared
source fingerprints do not turn one host's end-to-end result into another's.
Public synthetic tests exercise the registered plan, stream, chat, Review,
Confirm, SEND and legacy profiles with isolated providers/ports. Actual public
provider/native-host acceptance remains a draft review item, not an implied
capability. No hearing or physical loudness/artist-match claim.
