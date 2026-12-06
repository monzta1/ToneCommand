# PR #344 native interface acceptance

Performed on 3 December 2026 against exact source
`e19e56b98ed2f3b69a0f207a373c0803e63e7a34`. This is the focused PR source,
not the broader experimental fork. The 6 December follow-up changes only
documentation and the Unreleased changelog heading, not executable files.
Those edits do not constitute a new hardware run.

## Setup and operations

Windows, Python 3.12, real Chrome and real HTTP, with no intercepted responses.
Device: Axe-Fx III Mark II, exact firmware `33.02.20261113`.
Target: preset 329, scene 1, existing Amp 1, channel A, model 0
(59 Bassguy Bright). External audio stayed muted throughout.

The temporary fixture was prepared separately in Axe-Edit: Amp A bypassed,
level -12 dB. Model selection and bypass are not features attributed to this PR.

Two fresh shipped PLAN -> REVIEW -> CONFIRM -> SEND flows were completed:

| Parameter | Before | Requested and independently read back |
| --- | --- | --- |
| Gain | 1.8 | 2.4 |
| Mid | 5.0 | 5.6 |

Both flows required the target and external-mute acknowledgements, sent nothing
before the final SEND, sent exactly one parameter action and returned
`verified=true`, `sent=true`, `stored=false`. Fresh UI state showed 2.4 and 5.6,
with no JavaScript errors.

## Independent verification and preservation

A separate GET-only connection compared the complete raw observed state,
masking only the two addressed Amp A words. All other Amp channels, block
bulks including opaque system blocks 200/201, all 32 modifiers, routing,
current-scene status and eight scene names were unchanged.

A separately opened Axe-Edit confirmed Gain 2.40, Mid 5.60, Normal Gain 5.00,
level -12 dB, channel A and bypass. The 14-block, 13-cable chain was intact.
TC released MIDI ownership before independent editor checks.

Two new component reviews restored 1.8 and 5.0, followed by another complete
comparison and an independent Axe-Edit check. Finally, existing canonical
navigation recalled saved preset 329, separately from this PR. Its complete
state matched the original fingerprint exactly. Restoration is not GUI Undo.

No Store, NAM, IR, global or firmware writes. Presets 326 and 328 were untouched.
No physical MK1, additional model, AI planning, full builder or listening
qualification is claimed. This remains a draft contribution.

## Evidence identifiers

Complete observation fingerprints:

| Observation | SHA-256 |
| --- | --- |
| Prepared and restored fixture | `174b6ec37a485526b6d971da51ca3ea6dbae913e297471290ba810a5701c1523` |
| Changed values | `1168d9a1c3ffb4183d6b1e8ea5ba9d183fd7bd5eb4fccbaac307a5995a6480fa` |
| Original and final saved preset | `ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e` |

Retained local reports: `pr344-native-browser-20261203.json`,
`pr344-independent-changed-20261203.json`,
`pr344-independent-restored-20261203.json`,
`pr344-independent-original-20261203.json`,
`pr344-editor-changed-20261203.json` and
`pr344-editor-restored-20261203.json`. Fresh mandatory/affected software
checks at that checkpoint: 84 passed. The reports contain private raw preset
state and remain local; no account or raw preset data is bundled with this PR.

The earlier intercepted-HTTP browser run is separate software evidence and is
not used as hardware proof. CI status belongs to each exact commit and is
reported separately from this physical-device result.
