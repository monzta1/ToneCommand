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
checks. A planner reply containing an unsupported setting is refused as a
whole before Review, not silently reduced to its supported actions. This
validation does not prove that the model understood every part of a request;
the player must still review the proposal.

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

Native component and consuming real AI/browser acceptance remain distinct.
Earlier individual scalar records do not substitute for this new batch's own
acceptance. No audible matching or physical-loudness claim is made.

## Native component acceptance,1 January2027

Clean public runtime `e7a8b2bb842ce440584d3cffa64fc441e7c0da0b`, declared MK2,
exact observed firmware33.02.20261113, preset329/S1 passed a native three-setting
batch: Double Verb Vibrato Amp1/A Gain1.8->2, active T808 Mod Drive1/A
Drive0->0.2 and active Analog Stereo Chorus1/A Depth35->37 percent. Exactly
three scalar SET frames were sent and independently read back. Complete
observed unrelated-state preservation passed. Axe-Edit III1.15.09 separately
confirmed every value, model, channel, bypass and retained Mid/Tone/Mix/Level.

Chorus and Drive were explicitly enabled in separate already-qualified
operations before that batch, not by the new caller. Each enable and subsequent
original-bypass restoration verified all eight scene maps. A separately
reviewed three-SET restoration, including the literal-zero Drive setter,
independent editor checks and a final fresh read returned the exact full
original digest:
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
No Store, NAM/IR/global/firmware write, automatic rollback, saved-preset reload,
write retry, editor parameter input or forced process termination occurred.
326/328 were not selected or written. Reports are
`guitar-batch-public-{baseline,enable-chorus,enable-drive,apply,restore,disable-drive,disable-chorus,read}-20270101.json`
and matching `guitar-batch-public-editor-{stage}-20270101.json`.

Software:67 focused and432 mandatory/affected tests passed in separate,
overlapping runs. The full public run recorded6005 passed,18 skipped and one
failure: the unchanged symlink escape fixture cannot create a symlink because
Windows denies that privilege (1314), before its security assertion. The same
failure was reproduced on the earlier public base. No assertion, OS permission,
native deadline or guard was weakened, and no fully green local public run is
claimed. Required hosted CI is separate exact-head evidence.

The associated PR tracks any separately pinned consuming-host real planner and
Chrome acceptance. That record is not a Codex backend or account workflow in
this public contribution. Exact-public supported-provider AI acceptance,
unmuted listening and physical MK1 acceptance remain separate.
