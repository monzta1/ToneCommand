# Active Small Room scalar adjustments

This is the first active-effect slice requested in the maintainer's
[AI-first follow-up](https://github.com/Axelman8/ToneCommand/issues/2#issuecomment-7719891490).
It extends two existing rows, not a new effect family or manual screen.

## Scope

On the existing exact MK2 FW33.02.20261113 shared settings profile, Reverb1/A,
model0 (Room: Small Room), can retain either bypass state while Time or Mix
is adjusted. The words, ranges, display checks, zero encoding and output
writer are unchanged from the existing measured table. Other models,
instances, channels, chassis and firmware remain outside this qualification.

| Shared setting | III channel-A word | Existing admitted range | SET divisor |
| --- | ---: | --- | ---: |
| REVERB_TIME |1|0.1-10 seconds|1|
| REVERB_MIX |13|0-50 percent|100|

The original parameter-encoding evidence remains linked from the table;
this document records the additional active context. This slice does not
select a model, engage an effect, change Level, recall a scene, modify a
controller or Store. It retains explicit muted-monitoring consent, fresh
observations, independent formatted readback, unrelated-state preservation
and a sticky uncertainty latch. Default device connections remain read-only;
the existing explicit shared writer opt-in is still required.

## Exact executable source

Native component source:
`5c4a0116bc24c4df8a7e39294501753483b1c49b`, based directly on upstream
`887a54ed6153a454b278bcfbdcc6b5e60227712b` (1.6.10).
Subsequent evidence/changelog edits do not change executable files.

SHA-256:

- settings_map.py: `3bd468fac25e59253c6e8c4dd85335478e375d273ab32135d20b82cd1fc4310a`.
- settings_writer.py: `80a8de35cc9bee908dea4380b5a086f3bf8bcccb12fb27694be49d1e1c7307f8`.

No output gate, firmware pin, whitelist, AI provider or permanent-memory
permission was widened. The only production change is the Small Room
fixture's bypass-state condition. A changed bypass after Review still
invalidates the full reviewed baseline.

## Native acceptance, 15 December 2026

Windows, Python3.12, real Mark II, exact full identity SHA-256
`7f6b964ac95cdab2512926d6f735a32328e133d76475b1aea7e443cd637ee0e5`,
external monitoring muted throughout. Preset329, scene1, existing Reverb1/A,
Room: Small Room. No Store. References326/328 were not selected.

The fresh initial complete observation matched the retained original, but
the test did not assume that from an older capture. Axe-Edit1.15.04 first
independently confirmed the original model, bypass, Level0dB, Time1.8sec and
Mix15%. The editor was closed normally before each native connection.

The existing separately qualified transition owner prepared Reverb as active.
The new public scalar source then performed four deliberate, individually
reviewed SETs, with separate readback and full-state comparison after each:

| Stage | Time, seconds | Mix, percent | Reverb bypass | Scalar SETs |
| --- | ---: | ---: | --- | ---: |
| Active fixture |1.8|15|Active|0|
| Requested changes |2.0|20|Active|2|
| Explicit restoration |1.8|15|Active|2|

All scalar operations crossed the unchanged one-use boundary and had zero
scene recalls. Every untargeted word, other channel/block, grid, modifier,
scene name, model, bypass and Level remained exactly equal to the immediately
preceding complete observation. There was no SET retry or automatic rollback.

Axe-Edit independently confirmed Time2.00sec/Mix20.0% while Reverb remained
active and Level stayed0dB, then Time1.80sec/Mix15.0% after explicit scalar
restoration. These were ordinary semantic UIA reads, not values copied from
TC, screen-image assertions or editor parameter inputs.

Fixture preparation/restoration are separate from this scalar contribution:
the existing transition owner at local source
`0dcf47220846f839c4d56b01990fbb7add1ce69f` made two total Reverb bypass SETs
and32 verification scene recalls. Its before/after eight-scene preservation
checks passed for each operation. Those recalls are not attributed to the
scalar writer, nor are they permission to remove monitoring confirmation.

After the final explicit bypass restoration, Axe-Edit independently showed
the original bypassed Small Room, Time1.8sec, Mix15% and Level0dB, then closed
normally. A separate read-only owner freshly captured the entire original:

`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.

No preset, NAM, IR, global-controller or firmware memory was stored or
installed. This is a functional test, not audible acceptance, physical
loudness measurement, exhaustive sampling of every scalar value or MK1 proof.

## Evidence and regression

The raw observations contain the owner's preset and stay private. Summary
receipt SHA-256s retained with the native records:

- Native apply: `b02eb8e983b554974ffac0e9892411e0a0f0c21e6240936b30597f1613630ea3`.
- Native scalar restore: `96d901fe39ef7cb1f66bd3234abe30bde2b9cb4d16d5344d4ed53b47f7af52b6`.
- Final independent read: `d32a6b2d22e1a550b7d74c464e1efe7088721a284f6d387f197be6edb0e89559`.

Initial required and affected software gates:218passed. Synthetic tests cover
both bypass states, exact one-use SETs, no scene recalls, unrelated-state
preservation, stale model/channel/modifier/bypass observations, sticky failures
and the ordinary typed-request/Review/Confirm/SEND API path. That API test uses
an isolated fake planner and fake ports; it is not native AI/browser evidence.
The native operations above used the actual public writer, not a fake adapter.

The broad local Windows run recorded5305passed,18skipped and one environment
failure: `test_edge_cases.py::test_a_symlink_out_of_the_library_is_refused`
cannot create its initial symlink (`WinError1314`, missing Windows privilege),
before calling the application. That test is unchanged from upstream1.6.10;
its assertion and CI coverage remain intact. This is not an overall green
local full-suite claim. Remote CI must independently establish its own result.
No Windows privileges, developer-mode setting or test refusal was weakened.

## Player request

With the explicit measured shared profile and matching existing fixture:

> Set the current active Small Room Reverb1 channelA Mix to20 percent.
> Keep its model, channel, bypass, Level, Time, other effects, scenes and route
> unchanged. Do not save.

Review the one proposed change, confirm external monitoring is muted and SEND.
This slice does not create a missing Reverb or activate a bypassed one. Other
active effects and further models remain separate small qualifications.
