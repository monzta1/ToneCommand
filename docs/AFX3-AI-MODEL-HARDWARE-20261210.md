# Amp model choice: native and AI acceptance, 10 December 2026

## Exact sources and limits

Component: `d3d472c6554ddeb11efec7844725220f8885336c` (fork PR29).
Consuming AI/Review/Confirm/SEND: `5aedfec0518ec2ceb1f9472d2000cfc1fb260272`
(fork PR30). MK2, exact qualified 33.02.20261113 identity, Axe-Edit 1.15.04.
Only test preset 329, external monitoring muted, no Store. References 326/328
were not selected. No NAM/IR/global/firmware or whitelist changes.

The subsequent Review-value presentation fix and this record do not change
the tested backend/writer. The rendering fix has its own shipped-renderer,
escaping and interface checks; it is not relabeled as another native run.
Final presentation/proof checks: 101 mandatory/UI/language/punctuation checks
passed. Real Chrome also executed the shipped renderer against both recorded
actual plans at 1200/1600 pixels: all four before/after model-name comparisons
passed, zero HTTP requests/MIDI. Peripheral display helpers were mocked; this
is a rendering check, not another AI/SEND run or a fresh installation test.
The normal installed fork, account and saved planner settings are unchanged.

Only existing Amp 1/A models 0, `59 Bassguy Bright`, and 14, `Brit 800 2204
High`, are qualified here. Already bypassed, independently verified quiet
Level, no Amp-owned modifier. A model reset replaces the entire shared Amp A
voicing. It is not a preserving Gain change or permission for all 336 names.
The amp stays bypassed; no automatic voicing, engage, rollback, Store or NAM.

## Component qualification

The shared owner completed Bassguy -> Brit 800 -> Bassguy through fresh typed
reviews and explicit reset/mute consent. Each SEND used one exact model SET
and 16 controlled verification recalls. Complete before/after observations and
all eight scene maps were verified. Only the declared 142-word A reset region
could differ; even there Level word 21 and bypass word 28 remained exact.
Amp B-D, every other counted block, opaque words, all 32 modifier records,
routing, status and all scene names were preserved.

Fresh independent canonical read-only connections agreed after both changes.
Separate Axe-Edit comparisons confirmed exact names, A, bypass, -12 dB and
14 populated grid cells/13 cable components. Component comparisons include
window screenshots. Every editor closed normally before the next MIDI owner.

Returning to Bassguy restored the complete prepared fixture digest
`174b6ec37a485526b6d971da51ca3ea6dbae913e297471290ba810a5701c1523`.
An already-matching native choice emitted zero SETs and zero recalls and kept
that entire fixture. This return is not an Undo of arbitrary earlier voicing.

Component counts: two model SETs plus 32 verification recalls. Preparation
was read-only; the no-op adds no mutations. Editor fixture preparation and
later canonical saved-preset cleanup are separate operations, not attributed
to the new component's output permit.

## Actual model/browser and ordinary SEND

Two real typed requests used the ordinary request field, plan/stream, Review,
Confirm and SEND. First replace the bypassed Amp A with Brit 800 defaults;
then explicitly replace it with Bassguy defaults. No intercepted HTTP replies,
manually substituted model action or hidden direct prepare call.

| Request | Plan ready, seconds | SEND, seconds |
| --- | ---: | ---: |
| Replace Amp A with Brit 800, preserve everything else | 71.580 | 33.937 |
| Replace Amp A with Bassguy, preserve everything else | 67.174 | 34.121 |

The final-boundary observer recorded zero mutations during Plan, Review and
Confirm. Each confirmed SEND emitted exactly one model selector SET plus 16
verification recalls, no scalar or bypass SET. Recalls are mutations, not
passive reads. Both complete fresh independent observations exactly matched
the corresponding separately qualified component result.

The existing target checkbox explicitly names replacing shared Amp A voicing;
its separate strict reset-acknowledgement field is required at both Confirm
and SEND. Generic old target/mute consent alone is refused. No-op behavior,
stale observations, invalid models and unavailable contexts are separately
covered by software tests. Selecting Brit does not qualify its unmeasured
scalar controls.

Independent consuming-source Axe-Edit comparisons used semantic UIA fields:
exact device/preset/scene/model/channel, Level and bypass plus grid/cable
labels. Windows screen capture became unavailable. The failed screenshot
attempt is retained, followed by new explicitly labeled semantic-only reports
and normal closes. No screenshot, foreground access, visual graph/pedal proof
or Windows unlock is claimed for those comparisons. This is the established
read-only editor-comparison mode, not a bypass of desktop security.

Consuming counts: two model SETs plus 32 verification recalls. Together the
component and consuming trials used four model SETs and 64 verification
recalls, apart from the separately identified fixture setup/saved recall.
Both private servers shut down normally and released MIDI.

Provider scope is bounded: the public HTTP planner used a private authenticated
loopback QA endpoint backed by the existing qualified Codex runner/account/
model. That bridge is not shipped Codex support, every-provider or fresh-install
qualification. Normal account/provider configuration was not changed.

## Saved original and evidence retention

After the fully verified consuming return and independent editor comparison,
the existing qualified canonical navigation explicitly reloaded saved 329.
Fresh complete observation matched the full original digest
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
A separate existing qualified survey matched all eight saved scene maps and
returned to scene 1. Final independent semantic editor comparison confirmed
Double Verb Vibrato, active, Gain 1.80, Mid 5.50, Level -12 dB and the original
chain labels. No Store occurred. This is not an all-slot flash-memory hash.

Private negative evidence remains: a RECT-metadata helper error after picker
opening, the failed screenshot, and a final read-only helper initially expecting
an already stopped HTTP server. The latter stopped before opening MIDI; only
its read-only check was corrected. No model SET, bypass click or saved recall
was repeated to recover those helper failures. Unknown writes were not retried.
The editor's sorted display row number was not treated as a wire ordinal.

Both source trees have model_writer.py Git blob
`1bd135a7aa24483d1e2bc19e338d28b8855feb52`. Raw runtime SHA256 differs only in
checkout line endings: component LF
`4e0c68788aea31813505ba43593f683321b853f56b72ff2ce8c254658a80a660`,
consumer CRLF
`fe42bf098e4721e625087f973891f298b0898d556b6c63642dff48d5dbd4b773`.
Local raw reports/screenshots are retained, not public downloads.

| Local report | SHA256 |
| --- | --- |
| settings-current-ai-browser-model-apply-20261210.json | f7fa1dfaa4bdc1fabe3493cf8d48e66fd82ed92080c98128d82eb77bf939f909 |
| settings-current-ai-browser-model-back-20261210.json | b6d72a3decc77036d3d783b9109aa865b84696d73054d920f1474629654c2b16 |
| current-model-final-20261210.json | 27689717eaed7c93969ed20578ceb97981953a9132b9e52e34481a2ce7759e39 |
| current-model-saved-maps-20261210.json | 9b0ff4860e662322220faee88cd0af084a0b93044eb7f54eaa654ecdffa7abfd |

## Software and remaining release decisions

Component: 56 new focused checks, 160 mandatory/inherited checks; full local
suite 5,208 passed and 18 skipped. Consuming runtime: 294 inherited planning/
route checks, 83 AI/UI/language checks plus the additional scalar-nonpromotion
case, and 57 mandatory/punctuation checks. Full consuming runtime suite:
5,250 passed, 18 skipped. Counts overlap, not summed. Each full local run
explicitly deselected the same inherited Windows symlink-privilege fixture and
retained the existing USB-discovery warning. CI/security tests are unchanged.

Remote CI is separate. PR28 including one bounded rerun, and component PR29,
have successful Windows/Linux jobs but cancelled-before-execution macOS jobs;
their unchanged aggregate correctly fails. A new head needs its own result.
No platform was skipped or aggregate gate weakened to obtain green status.

Physical MK1, audible acceptance, other models/instances/channels, model
staging/engage, whole rigs and production audition policy remain separate.
Qualification surveys are not a low-latency live-editing policy or physical
limiter. The model whitelist is not widened by a name catalog or a successful
simulation. NAM stays last.
