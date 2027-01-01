# Measured three-setting guitar adjustment

This separate caller can combine up to three distinct already measured settings
from existing Amp1/A, Drive1/A, Chorus1/A, Delay1/A or Reverb1/A through one
ordinary request, Review, Confirm and SEND. It does not construct a new preset.

The explicit opt-in is `TONECOMMAND_AXEFX3_AI_GUITAR_BATCH_3302=1`. It cannot
overlap any existing measured writer selection. Default connections stay
read-only. Physical MK1, other firmware, channels, instances and models do not
gain acceptance from the MK2 component records.

## Available vocabulary

| Existing block | Qualified settings |
| --- | --- |
| Amp1/A | Gain and Mid within the existing measured model/delta conditions |
| Drive1/A T808 Mod | Drive, Tone, Mix |
| Chorus1/A Analog Stereo | Depth, Mix |
| Delay1/A Digital Mono, Tempo NONE | Time, Feedback, Mix |
| Reverb1/A Small Room | Time, Mix |

These are the existing settings-map rows and their exact qualified contexts,
not an inferred FM9 address map. Available entries depend on fresh exact
firmware identity, model/layout/channel, modifier and independent display
checks. A mixed unsupported request is refused as a whole before Review;
there is no silent partial plan or substitution.

Existing bypass states are retained. The caller cannot engage an effect, edit
Level, switch a model/scene/channel, bind a controller, change topology or
Store. Other scenes sharing channel A share its scalar settings. The old
two-Reverb and three-Amp/Delay/Reverb callers keep their original scopes.

The shared eight-row native batch core is not newly exposed: this caller's
proposal and ticket still admit at most three distinct rows. One explicit
target/mute confirmation covers that finite batch only. It retains the existing
60-second deadline, fresh complete observation at each step, exact one-use SET
boundary, formatted readback and complete unrelated-state preservation.
An uncertain or partial write latches; no retry, automatic rollback, Undo or
saved-preset reload follows. External muting is not a physical audio limiter.

## Verification status

Software and hardware evidence are separate. New fake-provider/MIDI tests cover
all-or-none admission, active/bypassed preservation, original caller isolation,
flag/default/MK1 refusal, late drift, ticket tampering, partial second/third
writes and streaming/clarification. The shipped generic JavaScript preview is
tested with isolated DOM/HTTP; this is not browser or hardware acceptance.

Native qualification and real AI/browser acceptance are pending for this new
caller. Earlier individual scalar records do not substitute for the new batch
acceptance. No audible matching or physical-loudness claim is made.
