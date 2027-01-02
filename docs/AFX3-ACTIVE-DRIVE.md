# Active T808 Mod Drive scalar qualification

This focused slice retains either existing bypass state for the already
measured Drive1/channelA T808 Mod controls on exact MK2 FW33.02.20261113.

| Shared setting | III word | Existing range |
| --- | ---: | --- |
| FUZZ_DRIVE |1|0-10|
| FUZZ_TONE |2|0-10|
| FUZZ_MIX |4|0-100percent|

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

Exact clean public runtime `1ef9c52fe774320be7e81ceaed9f5ad43590cf2d` passed
on MK2 FW33.02.20261113, muted preset329/scene1, no Store. Fresh full baseline
and independent Axe-Edit1.15.09 comparison preceded the separately qualified
enable/eight-map check. The active scalar writer sent exactly three reviewed
SETs: Drive0->0.2, Tone5->5.2 and Mix100->98percent. Independent formatted device
readback and complete unrelated-state preservation passed after each SET.
Ordinary semantic UIA in the verified editor independently confirmed active
T808 Mod/A, all three values, no modifier ownership and retained Level0.00.

A separately reviewed three-SET restoration returned0/5/100, including the
qualified literal zero setter. Another independent editor comparison passed.
Separate original-bypass/eight-map restoration, final editor and fresh read-only
capture returned the exact full original:
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
No parameter-write retry, automatic rollback, saved-preset reload, Store,
global, NAM or IR write occurred.326/328 untouched; one MIDI owner, normal
editor closes, no installer/injection/forced termination. These are functional
checks, not a listening, physical-volume, screenshot or physicalMK1 claim.
Reports:`active-drive-native-{baseline,enable,apply,restore,final,read}-v3-20261231.json`
and matching `active-drive-native-editor-{stage}-v3-20261231.json`.

Software:57 focused and696 mandatory/affected tests passed (separate overlapping
runs). No full-public local green result is claimed for this branch. The base
symlink escape fixture reproduces Windows1314 before its security assertion.
A separate Chorus full run also exposed an unchanged existing-scalar fake-port
wall-clock deadline. Publication opts that injected-port fixture into the
existing reader-only packet clock and adds an assertion that writer/review/
scene clocks stay real; no production timeout, packet guard, negative test or
security assertion is weakened. Required hosted CI remains separate evidence.

Real selected-Codex acceptance in the consuming integration and an exact-public
supported-provider run are distinct. The latter remains open; this public
contribution does not add a Codex backend or account workflow.

## Separate real AI/browser consuming acceptance

Clean consuming runtime `7ed2912d3be0e1da5fd5c83b216b11e60085cd8f`, actual
selected gpt-6.3-astra/existing Codex account and installed Chrome passed:
typed request for active Drive0->0.2, one locked Review row, one Confirm and
one SEND, exactly one scalar SET, zero pre-SEND writes, mocks, browser errors
or Store. Complete observed preservation and independent Axe-Edit1.15.09
target/retained Tone5/Mix100/Level0.00/model/channel/bypass checks passed.
Separate explicit literal-zero restoration, editor, original-bypass/eight-map
restoration, final editor and fresh read-only capture returned the exact full
original digest above. Reports:`active-drive-ai-native-{stage}-v4-20261231.json`
and `active-drive-ai-browser-v4-20261231.json` with screenshots.

The newer already selected model first required separate binary/model
qualification:13 local synthetic-provider cases and three real-account schema/
planner cases passed without changing account/model/provider or tool/process
limits. This native test then used a fresh baseline on the clean runtime above.
It is consuming-host proof, not a Codex provider added to the public diff or an
exact-public supported-provider test. Functional, not audible or physicalMK1.

Final publication gates187 passed, including the test-only reader-clock fix
and unchanged negative cases. Full-suite and actual hosted CI outcomes are
recorded separately in the PR; no green run is inferred from this count.
