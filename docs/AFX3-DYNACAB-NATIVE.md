# Axe-Fx III Dyna-Cab component

Status: unregistered component. Native TC-writer acceptance and normal AI/GUI
acceptance are separate from the editor measurements below. Do not expose a
usable Dyna-Cab choice or claim an upstream release from this source alone.

This is public slice B, stacked on the pure intent contract in fork PR52.
`measured_catalog()` exposes the recorded58-name/four-microphone inventory in
that contract's immutable metadata shape. It performs no discovery or write;
exact matching still has `can_execute=False`. No frame or permission is derived
from caller-supplied catalog metadata, a matching name or declared chassis.

## Measured source

- Axe-Fx III MK2, exact firmware 33.02.20261113; editor 1.15.09.
- Identity SHA256: 7f6b964ac95cdab2512926d6f735a32328e133d76475b1aea7e443cd637ee0e5.
- Editor definition SHA256: 98af8a096c0a1ce5376e515d64f42688aff88b7902102c44ff6680fec3e6989b.
- Cab1, channel A, first cabinet/microphone slot only; block62, 424 words.
- User-approved test preset329, scene1, external monitoring muted. No Store,
  installation, firmware, shared NAM/IR-memory or global-I/O action.

Ordinary Axe-Edit selections were correlated to a single passive outgoing
WinMM trace. The unchanged observer opens/sends no MIDI, replaces no arguments
and observes no input callbacks. It stays resident until normal editor exit,
with no live unload/detach. This records the editor's traffic, not a simulator
or a successful TC write.

All 58 cabinet names were checked independently in the editor picker and
against the local definition roster. The editor numbers/sorts the choices
differently from the native roster. For example, display8 is 1x12 Blankenship
(native45), and display44 is 4x12 1960TV (native31). Never subtract one from an
editor display number or resolve these names to a static Factory IR.

The recorded controls are:

| Control | Cab word | Physical/enum domain | Captured setter scalar |
| --- | --- | --- | --- |
| Mode | 31 | Legacy0 / Dyna-Cab1 | Enum value |
| Cabinet | 85 | 58 named native choices0..57 | Native enum value |
| Microphone | 89 | Condenser, Ribbon, Dynamic1, Dynamic2 | Enum0..3 |
| Position | 93 | Cap0 to Edge10 | Physical position /10 |
| Distance | 97 | 0..24 cm | Physical distance /24 |

All five use the captured01/09 setter, including literal zero. Do not substitute
the generic82 zero setter. Position endpoints display Cap/Edge, not numbers.
Normalized numeric bulk values use the existing65534 scale; enum bulk words are
direct indices. Codec corpus comparison covers82 correlated editor steps and86
captured SET frames, including all58 native cabinet ordinals, all microphones,
numeric endpoints/intermediates and the mode round trip. This is not yet a
component-native write acceptance claim.

After the changed fixture, two complete matching native observations differed
only at Cab words31/85/89/93/97. Other channels, blocks, modifiers, grid, bypass,
target and scene labels were unchanged. Explicit editor restoration and a fresh
complete native observation returned exactly to the original digest:
ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e.
References326/328 were not selected or changed.

## Implementation boundary

`dynacab_map.py` contains the captured vocabulary/codecs, not a firmware or
application permission. `dynacab_writer.py` subclasses the existing preserving
scalar engine. Small internal typed-edit/review/display hooks keep its existing
fresh-state, deadline, once-only, full-preservation and uncertainty behavior.
The old scalar boundary still accepts only its original SettingEdit type and
displays. There is no second copied transaction/retry/rollback implementation.

The new output boundary accepts only DynaCabEdit, one control at a time, and
only the five literal display queries. Existing Cab1/A is required. Controls
other than mode require Dyna-Cab already selected; no hidden mode transition.
Modifier ownership of any of the five controls stops editing. No level, mute,
pan, second slot, other channel/instance, route, controller or Store permission.

The component is not registered, enabled by a flag or used by the normal app.
Physical MK1, other firmware and the actual shared AI/browser workflow remain
separate qualification scopes. A matching name or firmware cache never enables
the writer automatically. Further registration needs actual native component,
independent display/preservation/restoration and review/SEND evidence.

## Negative evidence retained

The older development-only cache parser stopped on the NAM scratchpad grammar.
The existing production amp_cache full-file parser handled that exact grammar;
its bounds were not relaxed. Initial window screenshots were unusable because
the saved editor window lay outside the visible desktop. Ordinary window
repositioning fixed that; earlier semantic-only captures are not visual proof.
The first numeric calibration stopped at the Cap endpoint label, and the next
stopped at the picker label format. Fresh reads resolved each state before
continuing. Their incomplete reports are retained and are not called successes.

## Public-head acceptance boundary

These editor/corpus observations came from the earlier1 January development
measurement. The original component subsequently passed30 explicit SETs with
independent editor checks and full restoration in the unofficial integration.
Those historical runs are evidence for the captured addresses/scales, not an
acceptance of this newly rebased public source. Native public-head acceptance,
hosted CI and the eventual normal AI/Review/SEND workflow are separate records.
Until completed, they remain pending; this source creates no app activation.

No additional analyzer, general rig research, capture or refinement flow is
included. Those follow the maintainer's agreed sequencing on upstream issue99.
The default adapter, original scalar boundaries and existing callers remain
unchanged. Factory/User IR selection is not reinterpreted as native Dyna-Cab.

## Local public software checks

On1 January2027 the mandatory device/capability/UI gates plus the intent,
native-component and original scalar suites passed310 tests in290.79s.
The dependent active-family, current-sound, model, batch and planning suites
passed another425 tests in249.63s. No failures or errors in either run.
The first collection attempt caught the integration-only readonly_protocol
import name. It was corrected to upstream's existing protocol module, with
no changes to that module. The failed collection is retained, not a pass.

An offline wheel build and isolated import from that wheel passed, with MIDI
open replaced by a refusal tripwire. The measured58-entry catalog and literal
zero codec were available from the package, but no writer was connected.
Release hygiene and diff checks passed. Hosted CI and native public-head
acceptance are not inferred from these local software results.
