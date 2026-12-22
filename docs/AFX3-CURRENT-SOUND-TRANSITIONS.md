# Measured current-sound transitions

Follow-up to the shared scalar/AI pilot, not another family screen. This
component inherits the one generic scalar writer and adds a separate exact,
expiring one-use boundary for the measured scene recall and five effect bypass
fixtures. Only one connection owns MIDI. Default application registration and
generic capabilities remain unchanged in this slice.

## Planning and Review must not mutate

The older bypass component's review surveyed all eight scenes. That proved
preservation, but a scene survey is a mutation and cannot run silently while
the player is only requesting or reviewing a plan. The new review reads the
complete current sound, strict bypass query and dependency/modifier conditions.
It performs no scene recall, staging or SET.

Only confirmed SEND with external monitoring muted may survey the eight scene
maps. It first returns to the exact reviewed original scene, then applies the
requested bypass or recall, surveys again and requires every unrelated scene
assignment and observed setting to be unchanged. The final destination scene
is retained only when explicitly requested. A no-op needs no verification
recalls. An unknown mutation latches the connection: no retry or automatic
rollback, even if an intermediate verification scene is still selected.

## Explicit scope

Exact MK2/33.02 identity and existing test-target observation are required.
Bypass supports only the independently measured Compressor1, Drive1, Chorus1,
Delay1 and Reverb1 channelA fixtures from component PR11. Their model/layout
and dependency conditions are retained; any modifier on the bypassed block
disqualifies the operation, including source NONE. This is not permission for
arbitrary existing feedback, time or mix: enabling also checks the family's
mapped scalar displays/raw words against the measured ranges. For example,
existing delay feedback above35% refuses before any recall, rather than
enabling a potentially self-sustaining sound. This is not a physical limiter.
It does not qualify all effects, channel assignments or model selection. Recall uses existing
scenes1 through8 and preserves the complete counted block data and all maps.

No topology, models, cabs, controllers, rename, Store or NAM. The scalar table
retains its own conditions, so enabling an effect does not silently qualify
later active-effect scalar edits. Active audio loudness is not measured or
limited by any of these operations.

## Acceptance status

Independent fake ports test both raw final boundaries, read-only Review,
all-five bypass preservation/restoration, scene recall/explicit return, opaque
words/modifiers, foreign/expired/one-use permits, unknown outcomes and no-ops.
Those are software checks, not native qualification. Existing component
hardware records inform this refactor but do not qualify it automatically.
Final mandatory, current-writer and inherited scalar checks:160 passed,
including45 focused current-writer cases. An earlier synthetic golden-frame
fixture had a wrong expected checksum; its failure was retained and corrected
against the existing measured literal before any native test.
New native output-boundary and consuming AI/Review/SEND acceptance are required
before application activation. Physical MK1 and audible acceptance stay separate.
