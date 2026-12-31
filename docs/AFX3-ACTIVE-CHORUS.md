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

## Native component acceptance,31 December2026

Exact clean public runtime `d04d5d408a60537687621f9e50fb6c73d5654eb4` passed
on MK2 FW33.02.20261113, muted preset329/scene1, no Store. Fresh full baseline
and independent Axe-Edit1.15.09 comparison preceded the separately qualified
enable/eight-map check. The active scalar writer sent exactly two reviewed
SETs: Depth35->37 and Mix20->22percent, with independent formatted device
readback and complete unrelated-state preservation after each SET. Ordinary
semantic UIA in the verified editor independently confirmed active Analog
Stereo/A, both target values, no modifier ownership and retained Level0dB.

A separately reviewed two-SET restoration returned35/20; another independent
editor comparison passed. Separate original-bypass/eight-map restoration,
final editor and fresh read-only capture returned the exact full original:
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
No parameter-write retry, automatic rollback, saved-preset reload, Store,
global, NAM or IR write occurred.326/328 untouched; one MIDI owner, normal
editor closes, no installer/injection/forced termination. These are functional
checks, not a listening, physical-volume, screenshot or physicalMK1 claim.
Reports:`active-chorus-native-{baseline,enable,apply,restore,final,read}-v3-20261231.json`
and matching `active-chorus-native-editor-{stage}-v3-20261231.json`.

Before qualification, a scene-selection helper's17-recall fence was too small
for4->1 and stopped before the last return, leaving scene8. No parameter or
Store SET was sent. Fresh read-only and independent editor inspection, followed
by a separate known8->1 review, verified all eight maps and exact original
state. The failed helper record is retained, not labelled a successful trial.
Two read-only editor-helper attempts also exposed a local variable shadowing
the process ID in cleanup; correcting only that helper allowed the baseline
comparison. No product guard or write permission was changed for either issue.

Software:46 focused and685 mandatory/affected tests passed (separate overlapping
runs). Full exact-public runtime:5906passed/18skipped/2failed800.47s. One failure
is the unchanged Windows1314 symlink fixture before its security assertion;
the old public base reproduces it. The other is an unchanged existing-scalar
fake-port broadcast deadline; its isolated old-base run passed14.00s and the
test, scene fixture, scalar writer and live reader are byte-identical to base.
Retain the full red report, `active-chorus-public-full-20261231.xml`; neither
failure is called passed, and no production deadline/security assertion was
weakened. Required hosted CI remains separate evidence.

After the native runtime, publication opts only that synchronous injected-port
fixture into the existing reader-only packet clock, with a new assertion that
writer/review/scene clocks stay real. This is a test-only timing correction,
not an extension of native deadlines or a removal of a negative case. Hardware
runtime production code is unchanged by the subsequent test/docs commits.

Real selected-Codex acceptance in the consuming integration and an exact-public
supported-provider run are distinct. The latter remains open; this public
contribution does not add a Codex backend or account workflow.

## Separate real AI/browser consuming acceptance

Clean consuming runtime `7ed2912d3be0e1da5fd5c83b216b11e60085cd8f`, actual
selected gpt-6.3-astra/existing Codex account and installed Chrome passed:
typed request for active Chorus Depth35->37, one locked Review row, one
Confirm and one SEND, exactly one scalar SET, zero pre-SEND writes, mocks,
browser errors or Store. Complete observed preservation and independent
Axe-Edit1.15.09 target/retained Level/Mix/model/channel/bypass checks passed.
Separate explicit scalar restoration, editor, original-bypass/eight-map
restoration, final editor and fresh read-only capture returned the exact full
original digest above. Reports:`active-chorus-ai-native-{stage}-v4-20261231.json`
and `active-chorus-ai-browser-v4-20261231.json` with screenshots.

The first host preflight refused the already selected newer model before MIDI
or a scalar SET. That negative record and known-enable cleanup are retained.
Subsequent separate binary/model qualification passed13 local synthetic-provider
cases and three actual account/schema/planner cases without account/model/
provider changes; the new native test used a fresh baseline on the clean runtime
above. No error was ignored or tool/process limit removed. This is separate
consuming-host evidence, not a Codex provider added to the public contribution
or proof of an exact-public supported-provider run. Functional, not audible.

Final publication gates176 passed, including the test-only reader-clock fix
and unchanged negative cases. Full-suite and actual hosted CI outcomes are
recorded separately in the PR; no green run is inferred from this count.
