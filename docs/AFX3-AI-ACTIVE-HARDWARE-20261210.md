# Active Amp model preparation: acceptance, 10 December 2026

## Source and scope

Component PR31: `2d374b2b177353e7a596031224c0fa0e8133d147`.
Consuming PR32: `c5734afe4774365c70fc145d3bd93c827a51e980`.
Axe-Fx III MK2, exact `33.02.20261113` identity, official Axe-Edit III 1.15.04.
Test preset 329 only, external monitoring muted, no Store. Presets 326/328
were not selected. No NAM, IR, global, firmware, whitelist or account changes.

The increment removes the need to manually bypass an eligible active Amp A
before requesting a model change. It does not remove reset consent or replace
monitoring mute with bypass. The backend performs one explicitly previewed
current-scene Amp bypass during SEND, then the existing shared-channel model
reset. The amp is not automatically engaged afterwards. No level is written.
Already matching models keep their original active/bypass state as a no-op.

Qualified software source metadata is 0/4/14, destinations 0/14 only. The new
positive native path here is active Double Verb Vibrato 4 to Brit 800 2204 High
14. Other active source/destination pairs are not relabeled as measured by
this run. Earlier bypassed 0/14 acceptance is recorded separately. Initial
Level must already be independently verified quiet (-60 through -12 dB),
Amp 1/A must be current, and no modifier may own any Amp word. The 336-name
catalog does not grant 336 native reset qualifications. Neither this model
change nor the metadata grants unmeasured scalar controls on the new model.

## Component on hardware

Starting saved 329/scene 1: Double Verb Vibrato, active, Gain 1.80, Mid 5.50,
Level -12 dB, full observation digest
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
The raw model word is 4, not the editor's sorted display row number.

Review emitted no mutations. Confirmed SEND emitted exactly one Amp bypass-ON,
one model SET and 40 deliberately counted verification scene recalls. The
first eight maps and complete state are checked before staging. Another eight
are checked after staging, before model SET. The inherited reset performs its
own 16 recalls, then a final eight-map check and full comparison complete the
outer operation. Recalls are mutations, not passive reads.

Only the declared Amp A 142-word voicing region and current-scene Amp bypass
may differ; Level word 21 and bypass bulk word 28 remain exact even inside
that region. Amp B-D, other blocks, opaque words, modifiers, routing and all
other scene assignments remain unchanged. The final state is Brit 800/A,
bypassed, Level -12 dB, digest
`d0529372d82f148102f24fec06e9a5348f286011aeca8ecdff74d58ccd335443`.
A fresh independent read-only connection agreed, followed by the independent
editor comparison. A separately qualified explicit saved-329 reload restored
the complete original before the consuming test began. No unknown write was
retried, no automatic rollback occurred and uncertainty did not latch.

The one-use Amp bypass permit is exact-frame/thread/expiry bound, cannot
overlap scalar/model/scene permits, and cannot engage the amp. The inner
review cannot extend the original staged-review deadline. A changed state
between staging and model review, or after the reset, cannot silently become
a new preservation baseline. Those refusal cases are tested synthetically.

## Ordinary typed AI request through SEND

The real request explicitly replaced active Double Verb Vibrato with Brit 800
defaults, allowed current-scene bypass during SEND and asked to preserve Level
and all other state, leave the amp bypassed and not save. The planner received
the independently observed source model name, bypass and Level. No invented
starting state or manually substituted model action was used.

Actual Chrome used the shared request field, plan/stream, Review, Confirm and
SEND, with the separate reset acknowledgement and external-mute confirmation.
The visible impact explicitly named both shared Amp A voicing replacement and
current-scene bypass. Plan was ready in 80.422 seconds; SEND took 81.783 seconds.
Plan, Review and Confirm emitted zero mutations. SEND emitted exactly the same
one Amp bypass, one model SET and 40 recalls as the qualified component. A new
independent read-only connection matched the entire component result exactly.
The response reported verified, sent, all scene maps checked and not stored.

Provider qualification is bounded: the public HTTP planner used a private,
authenticated loopback QA endpoint backed by the existing qualified Codex
runner/account/model. The bridge is not shipped Codex backend support, a fresh
installation or every-provider qualification. No production settings changed.

## Editor and restoration

After releasing each TC MIDI owner, ordinary semantic UIA fields in the
official editor confirmed exact target, scene, model, channel, bypass, Level,
14 populated grid cells and 13 cable-component labels. The editor closed
normally before the next MIDI owner. This is a semantic comparison, not a
screenshot, foreground access, graphical routing/pedal proof or Windows
unlock. No editor parameter writes or Save clicks were made.

After the fully verified consuming operation and editor comparison, one
separately qualified canonical saved-329 reload restored the complete original
AB0 digest. A separate qualified survey matched all eight saved scene maps
against the retained 8 December reference and returned to scene 1. Final
editor comparison confirmed active Double Verb, Gain 1.80, Mid 5.50, -12 dB
and the original chain labels. This verifies saved 329 was unchanged, not an
all-slot flash-memory hash. The normal canonical installation/account/provider
was restored as the single connected TC instance; new drafts were not deployed.

## Retained evidence

Raw local evidence is retained, not published as account or preset downloads.

| Report | SHA256 |
| --- | --- |
| active-model-apply-20261210.json | dc1c1cf0fa333f79bce6a4f1d3ba43b5406f7149f05503a19fba90e76bb4c730 |
| settings-current-ai-browser-active-model-apply-20261210.json | 4232039de6f95e66925ae4d8c4959000eab7cf36256843a209f5ee11d076a834 |
| active-model-read-ai-20261210.json | 9b4389db5a218c5a90e5c324ca246fa074ad854903399847a951bebf4e5b3f28 |
| active-model-restored-ai-20261210.json | 238707272491b1f456a64b9b710ce6158ffec98ccb05cfaa1ad9dead0a25bcd8 |
| active-model-saved-maps-20261210.json | 9b0ff4860e662322220faee88cd0af084a0b93044eb7f54eaa654ecdffa7abfd |

## Software and remaining decisions

Component: 33 final focused and 110 mandatory/inherited checks passed. Full
local suite: 5,284 passed, 18 skipped, one inherited Windows symlink-privilege
fixture locally deselected and existing USB-discovery warning retained.
Consuming: 293 inherited regression, 127 mandatory/new-AI/UI/language and
118 final context/planner checks passed. Counts overlap, not summed.
The initial exact-c573 consuming full suite reported 5,313 passed, 18 skipped
and one inherited queued-Gig-Lock timing failure in tests/test_local_only.py.
The early 423 refusal was safe; the test assumed the request reached the held
lock in 0.3 seconds. The failure report is retained. Portable test-only PR33
replaces that timing assumption with actual lock-entry synchronization, keeping
the exact refusal/no-write assertions and production locking unchanged. That
same fix is included here with this record; neither changes the native-tested
runtime files. The final source needs its own full-suite result. No older
run is relabeled as a pass for a different source.

Remote CI is separate: component31 had 12 successful Windows/Linux jobs and
two macOS jobs cancelled before execution. Its unchanged aggregate fails.
Consuming CI has its own exact-head outcome. No platform, security check or
aggregate gate was removed and no repeated retries were used to hide this.

Physical MK1, audible acceptance, louder starting levels, other channels and
instances, other active model pairs, automatic engage/level staging, full rigs,
controllers and production audition policy remain separate. Forty verification
recalls are not a low-latency editing policy or a physical limiter. NAM stays
last. Defaults and earlier opt-ins stay unchanged; no automatic app activation.
