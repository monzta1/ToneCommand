# Active Digital Mono Delay scalar qualification

This focused slice retains either existing bypass state for the three already
mapped Delay1/channel A Digital Mono settings on exact MK2 FW33.02.20261113.

| Shared setting | III word | Existing range |
| --- | ---: | --- |
| DELAY_TIME |2|1-2000 milliseconds|
| DELAY_FEED |4|0-35 percent|
| DELAY_MIX |17|0-50 percent|

Both observed Tempo words remain zero; the existing independent formatted
Tempo NONE readback is retained. Modifier ownership, model0, channelA, complete layout/identity,
strict finite ranges and signed feedback-zero encoding remain unchanged.
Every proposal and write observes afresh; a changed bypass after Review still
refuses even though either initial bypass state can qualify.

No model selection, automatic enable, scene/channel/level/modifier/controller
write, new output permit, default capability, Store or physicalMK1 promotion.
The existing explicit scalar/AI writer must still be selected. Monitoring
mute, complete unrelated-state preservation and stop/latch on uncertainty
remain; no automatic retry/rollback or physical limiter is introduced.

## Native qualification, 23 December 2026

Exact clean public runtime `190113a4bba688c05943f61d46400f941b6bb397`
passed on MK2 FW33.02.20261113, muted preset329/scene1 with no Store.
An independently checked existing Digital Mono Delay1/A was enabled using
the separately qualified transition writer, with all eight scene maps checked.
The scalar writer then changed Time320->340ms, Feedback0->5percent and
Mix15->17percent with exactly three reviewed SETs. Complete unrelated-state
preservation and independent formatted device readback passed after each SET.
Ordinary Axe-Edit1.15.09 navigation independently confirmed the active model,
TempoNone, Level0dB, numeric values and absence of modifier ownership.

A separately reviewed three-SET restoration returned320/0/15 and passed
another independent editor comparison. Separate bypass restoration and
eight-map checks returned the exact full original observation. Final editor
comparison and a fresh read-only capture confirmed original digest
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
No retries, automatic rollback, Store, saved-preset reload, global, NAM or IR
write occurred. Presets326/328 were not touched. Editor was closed normally
between MIDI owners; no installer, injection or forced termination was used.
Reports: `active-delay-native-{baseline,enable,apply,restore,final,read}-20261223.json`
and corresponding `active-delay-native-editor-{stage}-20261223.json`.
These are functional checks, not listening, physical-volume or MK1 proof.

Software gates:345 mandatory and affected tests passed on Windows/Python3.12,
including active/bypassed read-write-restoration, dependency/refusal faults,
unknown-write latching, old scalar/batch/planner and scene-transition cases.
Report:active-delay-precommit-20261223.xml. This count is not hardware evidence.

The full local public suite reported5821passed/18skipped/1failed. The only
failure is the unchanged symlink escape fixture: Windows error1314 occurs
before its security assertion because this host lacks symlink privileges.
The unchanged base reproduces it with an identical test-file hash. No security
check or CI policy was weakened. Reports:active-delay-public-full-20261223.xml
and active-delay-base-symlink-reproduction-20261223.xml. This is not a claim
that the complete local suite is green; hosted CI remains separate evidence.
