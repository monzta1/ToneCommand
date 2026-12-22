# Double Verb scalar fixture

This separate scalar metadata qualification reuses the shared Gain and Mid
rows, preserving writer and normal AI/Review/SEND flow. It does not duplicate
a family writer or add a manual screen. Existing Bassguy and other family
qualifications are unchanged; default bypass/model-reset fixtures stay intact.

Only exact MK2/33.02 identity, existing Amp 1/A, active Double Verb Vibrato,
Level word 44563 (independently measured -12 dB), and no modifier owning the
target setting, model selector or Level, including a modifier with source NONE.
Gain/Mid retain the 0.1..8 range, 0.1 step and at-most-one-unit review delta.
Other models, bypassed Double Verb, other levels/channels/instances, Level
writes and controllers are not promoted. Review shows the actual qualified
Double Verb model instead of the default Bassguy label. Full fresh state and
independent parameter display must agree; only the declared word may change.

Native and AI acceptance require their own exact-source recorded runs. A
passing simulation alone does not establish hardware qualification. No Store,
NAM or IR changes. Physical MK1 and listening remain separate.

## Hardware acceptance, 10 December 2026

Runtime source: `bbe58d8c97396fa0d8c8b3e3ed47868b30ae6c3f`.
Real MK2, exact 33.02.20261113 identity, official Axe-Edit III 1.15.04.
Preset 329 only, scene 1, externally muted; references 326/328 not selected.
No Store, model/bypass/Level/global/IR/NAM/firmware or whitelist writes.

The saved original was active Double Verb/A, Gain 1.80, Mid 5.50, -12 dB.
Two separately reviewed SETs changed Gain to 2.40 and Mid to 6.20. Each was
independently displayed and complete-state checked by the shared writer. A
fresh read-only connection confirmed only words 1 and 3 changed, digest
`13fd06f2f5bfdc9fd7fcfd53a3dfd2fe3c6732eda2b2534c3c7495ae7bd1354a`.
Axe-Edit semantic UIA confirmed both exact values, model, active/A, -12 dB,
14 populated grid cells and 13 cable-component labels. It closed normally.
Two deliberate qualified restore SETs returned both original values; fresh
read-only and independent editor comparisons confirmed complete original
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
Restoration follows verified known results; no unknown SET was retried and no
automatic rollback is provided by this feature.

## Real AI request and ordinary SEND

Actual Chrome typed a request to set existing Double Verb/A Gain to 2.4,
preserving all other settings. The real planner proposed one exact measured
DISTORT_DRIVE adjustment. The ordinary Review and Confirm showed Double Verb
and the shared-channel warning. Planning/Review/Confirm emitted zero mutations.
SEND emitted exactly one Gain SET, no recall, model, bypass or Level write.
Plan ready: 61.559 seconds; SEND: 3.379 seconds. Response: verified/sent/not
stored. A fresh independent full-state read confirmed exactly Gain changed,
digest `939e109d7afb7fb2b27780c444a4575d5a29c07fafb162f227928b99921542ca`.
Independent editor confirmed Gain 2.40 while Mid remained 5.50 and Level -12 dB.

The browser helper stopped after verified SEND on its own wrong expected
warning text. The actual shipped completed-edit text was correctly explicit:
"This effect channel was edited. Other scenes sharing it use the changed
setting." The original failed helper report is retained, not rewritten or
relabeled as a fully completed browser test. A separate exact-hash adjudication
records this narrow post-SEND assertion mismatch, with zero HTTP/MIDI. No
write was repeated to satisfy a helper. Native result and independent editor
acceptance are separate evidence, not inferred from that adjudication.

One deliberate qualified Gain restore returned the complete original. A
separate previously qualified eight-map survey in its own process matched all
saved scene maps and returned to scene 1; recalls are counted mutations, not
passive reads. Final editor comparison confirmed original values and chain
labels. Six scalar SETs total across component, AI and explicit restorations,
plus the separate eight verification recalls. No Store was issued; this is
not an all-slot flash hash. One normal canonical TC instance was restored.

Editor evidence is semantic UIA only, not screenshots, foreground access,
graphical routing/pedal proof or a Windows unlock. Provider scope is the
private authenticated loopback QA endpoint backed by the existing qualified
Codex runner/account/model through the public HTTP planner. It is not shipped
Codex, every-provider or fresh-install qualification. Normal account/provider
settings and installed code are unchanged; this is a draft increment.

## Software and retained reports

Final 129 mandatory/new/inherited scalar checks passed. Full exact-bbe suite:
5,328 passed, 18 skipped, existing USB-discovery warning; the same inherited
Windows symlink-privilege fixture is explicitly deselected locally. CI and
security checks are unchanged. Counts overlap, not summed. A later
documentation-only follow-up is not another native run. Remote CI must be
reported from its own exact head, not inferred from this local run.

Raw local evidence is retained, not published as preset/account downloads.

| Report | SHA256 |
| --- | --- |
| doubleverb-settings-apply-20261210.json | 9d2f9700f5ea64f09be1067018bfa99bbb40b7630b22882446848b5859e98cf2 |
| settings-current-ai-browser-doubleverb-gain-20261210.json | a266fb95fb75bbaeffb7f5ab071c27a7877edccf78f0bfc6572f48850862a261 |
| doubleverb-gain-browser-adjudication-20261210.json | 2d25bfdbb24fc72629caea947a89dc33bbe80ec5471c649138ada5726c7a9687 |
| doubleverb-settings-ai-read-20261210.json | 97c4914722a28f61b5557a9da2874d690a55baf316dc64b9d9ab31f01d5525a5 |
| doubleverb-settings-ai-final-20261210.json | 99871963c4085f8dd731e1231d2564346f9990326a6de61f8d1431fdd2995316 |

No extension to Brit 800 scalar controls, bypassed/louder Double Verb, other
instances/channels, controllers, physical MK1, audible acceptance or NAM is
implied. Model resets and bypass transitions still use their original default
fixtures, not this scalar-only alternate.
