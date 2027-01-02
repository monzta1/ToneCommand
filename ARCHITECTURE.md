# Architecture

## Manual recording uploads through shared measurement,2 January2027

One authenticated upload endpoint validates a bounded 16-bit PCM WAV snapshot
and calls the existing `fm9.measure.measure()` with an in-memory stream. No
second FFT/loudness engine, decoder download, filesystem path or device adapter.
Only measurements/fingerprints enter a bounded32-record in-memory cache, with
15-minute reuse expiry. Expired entries are reclaimed on the next operation;
no background service or persistent file is introduced. One analysis at a time.
The existing `/api/measure` accepts two opaque upload IDs as an alternative to
its unchanged captures-folder path contract; it reuses `measure.compare()`.
UI labels the selected baseline/difference direction, missing facts, acquisition
failures and identical content. It lives inside the existing Compare popover;
old A/B recall behavior is unchanged. No AI, capture, adjustment or tone score.
`server.py` has9,505 lines. Public/consuming integration and browser evidence
are separate. See docs/MANUAL-RECORDING-COMPARISON.md.

## Native Dyna-Cab requests through the shared workflow,2 January2027

`dynacab_planning.py` supplies a strict recorded-catalog note, current-context
inspection and all-or-none native action validator. Its explicit exclusive
caller reuses both `BatchSettingsWriter` and the qualified `DynaCabWriter`;
there is no second transaction or copied MIDI writer. Existing scalar batch
types/defaults keep their own boundaries. Default connections stay read-only.
The opt-in offers up to four Cab1/A/IR1 selector/placement edits, or one separate
explicit mode change. Factory IR, User IR and native Dyna-Cab remain distinct
in the existing request screen. Factory/User IR writes are not enabled by this
caller and produce a clarification, never an IR fallback. The existing shared
Review/Confirm/SEND shows server-owned names and units. No per-family screen,
other slot/channel, level, bypass, routing, controller or Store permission.
`server.py` has9,479 lines. Software, native caller and real-provider/browser
acceptance are separate; see docs/AFX3-DYNACAB-REQUESTS.md.

## Unregistered native Dyna-Cab component, 1 January 2027

`dynacab_map.py` separates native names/ordinals from editor display numbers.
`dynacab_writer.py` reuses SettingsWriter's existing preserving transaction via
typed edit/review/display hooks, with its own closed five-control output type.
Default scalar types, displays, routes and permissions remain unchanged. The
component is unregistered, Cab1/A/IR1 and exact MK2 firmware only; native/GUI
acceptance is distinct from editor captures and synthetic tests. No automatic
mode change, second slot, level, route or Store. `server.py` remains9,472 lines.
The recorded inventory consumes slice A's pure catalog contract; even a matching
name/context does not grant execution or register the native component.
See docs/AFX3-DYNACAB-NATIVE.md for source, scope and negative evidence.

## Dyna-Cab metadata/intent boundary, 1 January 2027

`devices/axefx3/dynacab_intent.py` is a pure, currently unconnected contract.
It separates Factory/User IR sources from native Dyna-Cab, preserves microphone
and descriptive placement intent, and reports missing inventory/context facts.
Catalog metadata never grants native authority; execution remains unavailable.
No address, scale, frame, endpoint, transport or new hardware permission is
introduced. Existing cabinet paths remain unchanged. `server.py` remains9,472
lines. Native controls, shared AI/GUI and independent hardware acceptance are
separate later slices. See docs/AFX3-DYNACAB-FOUNDATION.md.

## Separate measured guitar-settings caller,1 January2027

`GuitarSettingsWriter` is an exact caller tag inheriting the existing preserving
batch writer. Its exclusive `TONECOMMAND_AXEFX3_AI_GUITAR_BATCH_3302` opt-in
selects at most three existing measured Amp/Drive/Chorus/Delay/Reverb controls.
It adds no transport, scalar row or model qualification. The older two-Reverb
and three-Amp/Delay/Reverb scopes and the default read-only connection remain
unchanged. All-or-none planning, immutable full state, one Review/Confirm/SEND,
the existing60s deadline, independent displays and stop-on-uncertainty remain.
There is no new family screen or automatic enable, level, scene, channel,
controller, Store, NAM/IR/global right. `server.py` remains9,472 lines.
Native public three-setting apply, independent editor comparison, explicit
restoration and original-bypass/eight-map preservation passed on exact MK2
runtime e7a8b2b. Real-provider acceptance is a separate consuming-host record;
no released or unmuted workflow is inferred. See
docs/AFX3-GUITAR-SETTINGS-BATCH.md for exact evidence and the known local
Windows1314 fixture limitation. Hosted CI remains separate evidence.

## Active Chorus and Drive scalar contexts,31 December2026

The existing Analog Stereo Chorus1/A and T808 Mod Drive1/A scalar fixtures
can each retain either observed
bypass state. No new transport, setting, model, bypass/level/controller/scene
or Store permission is added. The existing preserving writer, exact identity,
modifier/range/display checks and immutable complete baseline remain. Default
connections and batch caller scopes are unchanged. `server.py` remains9,472
lines. See docs/AFX3-ACTIVE-CHORUS.md and docs/AFX3-ACTIVE-DRIVE.md for their
separate native acceptance.

## Three-setting caller scope,23 December2026

`batch_profiles` defines immutable caller scopes and an exact new writer tag
inheriting the existing batch implementation, not a second protocol writer.
The explicit `TONECOMMAND_AXEFX3_AI_MULTIFAMILY_3302` profile admits at most
three distinct existing measured Amp/Delay/Reverb controls. The old Reverb-only
profile retains its two-setting grammar. Profile selection cannot overlap;
the actual writer object, full baseline and entire action list pin each ticket.
All three settings share the original60s deadline and one target/mute consent.
Each step retains independent display and complete preservation. No new model,
scene/channel/bypass/controller/level/Store rights. Default remains read-only.
One shared UI renders the actual requested blocks; no per-family screen.
`server.py` remains9,472 lines. Native/public-provider/consuming-host acceptance
is recorded separately and must not be inferred from synthetic tests.

## Active Delay scalar context,23 December2026

The existing Digital Mono Delay1/A scalar fixture can retain either observed
bypass state. Existing Time/Feedback/Mix words, ranges, signed zero, Tempo NONE
dependencies, modifiers, independent display/full-state checks and exact SET
boundary are unchanged. This is not new engage/model/level/scene/controller or
Store permission. Default connections and unqualified effect contexts stay
read-only. `server.py` remains9,472 lines. Native acceptance is recorded
separately in docs/AFX3-ACTIVE-DELAY.md before releasing this measured context.

## Optional two-setting Reverb consumer, 23 December 2026

The mutually exclusive `TONECOMMAND_AXEFX3_AI_BATCH_3302` profile binds the
measured batch core to the existing AI/Review/Confirm/SEND stages. Only one or
two distinct existing Small Room Reverb1/A Time/Mix settings are admitted.
An immutable finite ticket pins all actions and the original full observation;
one target/mute consent covers that list, never a later request. Each setting
keeps independent display/full-state preservation. Partial or unknown outcomes
latch and skip remaining settings without automatic retry, Undo or Store.
The core's eight-item ceiling is not this consumer's capability. Models,
transitions, controllers, levels and physical MK1 remain outside this slice.
Default read-only and existing single-edit choices are preserved. No new
screen, route or generic executor rights. `server.py` remains9,472 lines.
Native consuming-fork evidence is separated from exact public-host acceptance
in docs/AFX3-AI-REVERB-BATCH.md.

What this program is shaped like, why, and what is wrong with it. Written
2026-09-01 against 871 tests passing.

## The one-sentence version

The opt-in Axe-Fx III current-sound planner uses its measured settings table
and preserving writer through the existing reviewed-edit stages. The first
caller admits one scalar change; a separate transition opt-in admits one
measured bypass or existing scene recall. Generic execution stays read-only.
This slice measures server.py at 9,472 lines; native acceptance is recorded per
source/runtime, not inferred from earlier component evidence.

A further explicit model profile reuses that owner and the same stages for
the two measured Amp A resets. A separate checkbox acknowledges replacing
shared Amp A voicing, independently of target/mute consent; both Confirm and
SEND require it. AI preparation enters only through the planner. The staged
final check also retains the inherited writer's verified complete snapshot.
No additional manual screen or generic write capability is introduced.

A separate active-model opt-in includes the explicitly reviewed Amp bypass
preparation in SEND only. Existing model/scalar/transition opt-ins retain their
original scope. No model selection or bypass happens during AI planning.

A local FastAPI server owns the only connection to the FM9 and exposes it over
HTTP; a single-page browser UI drives it; an LLM turns sentences into proposed
parameter changes that a human confirms before anything is transmitted.

## The shape

```
  browser (ui/)                    server.py                  fm9/
  ────────────                     ─────────                  ────
  conversation ──── /api/chat ──── planner.converse ────┐
  prompt ────────── /api/plan ──── planner.plan ────────┤ backends:
  confirm gate ──── /api/apply ─── run_action ──┐       │ openai / cli
  sliders ───────── /api/apply ─────────────────┤       │ grok / api
  scenes, chain ─── /api/state ─── snapshot ────┤
                                                 ↓
                                          device.FM9 ──── MIDI SysEx
                                          sim.FM9Sim ──── in-process fake
```

Everything that reaches hardware goes through `run_action`, and nothing
reaches `run_action` without a human pressing TRANSMIT. That is the single
invariant this codebase is organised around.

## Layers, in dependency order

`devices/axefx3/existing_scalar.py` composes the unchanged #297 pure contract
with complete observations, muted original-scene survey and exact typed scalar
output. Host-owned context stays private; only sanitized metadata reaches the
provider. It is not app-registered. `server.py` stays unchanged at 8,893 lines.

`devices/axefx3/scene_observation.py` explicitly recalls existing scenes under
external mute, compares complete opaque observations and returns the original
scene only on verified success. It is not app-registered, never rewrites scene
assignments and stops/latches without rollback on uncertainty. The server is
unchanged at 8,893 lines.

`devices/axefx3/official_amp_writer.py` composes the complete read-only observer
with the bounded existing Gain/Mid edit and one-use output permit. Its exact
official identity is independent of old writers. It is not registered by the
app and preserves every unrelated observed word. `server.py` stays 8,893 lines.

Physical III adapters acquire the same nonblocking OS lease before MIDI open.
Closing attempts both ports and releases ownership even if a dead handle raises.
The lock is per-user, independent of temporary roots. Injected test ports do
not acquire physical ownership. No forced
closure, takeover or second open is attempted.

`devices/axefx3/live_observation.py` composes the receive-only observation
foundation with a separate literal-GET-only output boundary. It is unregistered,
does not change the ordinary adapter, and checks fresh identity/target before
and after complete reads. No writer, scene recall or UI route is enabled.
This slice leaves `server.py` unchanged at 8,893 lines.
Recipe firmware warnings recognize one short stable-release label paired with
the same release's valid full build-date label. This affects prose only, never
an adapter identity or write gate. Different full dates and beta labels retain
warnings. This shared fix leaves server.py at8,893 lines.
The FM3 hardware pass fixes (#308: auto-reconnect, a silent FM3 dropped like
an unplugged one, the long-report fallback) bring server.py to 8,938 lines.
The empty-slot send fix (#311: the template laid for any block action, and a
write to a block that is not on the grid refused) brings it to 8,995 lines.
The FM3 second pass (#308: a driver error drops the FM3 so it reconnects, a
missed preset select logged with its evidence, the report link title-only)
brings it to 9,009 lines.
Naming PC Mapping in a missed preset select (#308) brings it to 9,015 lines.
Offering FM3 block bypass and channel (#40) brings it to 9,024 lines.
The FM3's measured settings on the page's knobs (#40) bring it to 9,072 lines.
Planning for the FM3 within its limits (#40) brings it to 9,168 lines.
Leaving the cab row off FM3 plans (#40) brings it to 9,170 lines.
The ToneX One (#334: its device kind, planner hook, backup notice and
grouped settings, reconnect after an unplug) brings it to 9,235 lines.
A bounded wait on stop, so an open browser cannot keep a stopped server
holding the pedal (#334), brings it to 9,238 lines.
Hardening from an independent security review (#340: a cap on request
bodies, limits on a capture drop, the connector password moved off its old
derived value at startup, and the access key every change must carry, with
the route that tells the page whether it holds it) brings it to 9,404 lines.

`devices/axefx3/observed_firmware.py` names complete observed firmware responses
for status display only. Unknown replies retain their raw version. Recognition
does not select a writer or change its independent identity pin. No routes or
server code are added by this slice.

Interface languages are local data, not AI or device actions. `fm9/language.py`
serves an asset allowlist including bundled locale files. A single dropdown in
Settings selects a shipped language. The local i18next engine translates registered
initial markup and explicitly marked messages; user input, live device readings
and existing plans are not scanned. English is the source and fallback. Bundled
JSON is matched to its catalog hash and rendered as text. Only the locale choice
is stored in the browser; old imported translation data is not restored. Language
changes cannot alter option values or critical English confirmations. Catalog
and bundled-file checks live in `tools/language_packs.py`.

Experimental Axe-Fx III reading is isolated in `devices/axefx3`. The existing
Devices selector creates a separate adapter with a strict final output wrapper;
only product 0x10 basic read forms reach MIDI. It neither inherits FM9 nor
loads its parameter/model/cab catalogs. The shared block-name table is used
only for status labels; unknown IDs remain numeric. `snapshot` delegates this
context to a read-only status reader rather than the FM9's grid/parameter path.
Preset/scene navigation, sound changes, NAM and account integration are outside
this slice of #270. See `docs/AXEFX3-READONLY.md` for independent acceptance.
The Devices panel declares preset-name capacity, defaulting to Mark I/512.
Mark II/Turbo explicitly allow 1024 name reads at both output boundaries.
The choice is process-local, never hardware autodetection or a write release.
Shared name scans derive their bound from the adapter and scope their cache
to the selected context/connection/chassis; FM9 retains its 512-name default.
Name-list formatting uses each adapter's slot labels: the III displays wire
numbers directly, while FM9 keeps its existing one-based display numbering.

`devices/axefx3/observed_words.py` and `preset_observation.py` validate complete
received words and preserve opaque preset observations. They are unregistered
data/read-callback components, not a live reader or an expansion of the output
gate. Fresh transport provenance and native acceptance remain separate work.

| Layer | Files | Knows about |
|---|---|---|
| Protocol | `protocol.py` | SysEx bytes, effect ids, nothing above |
| Transport | `device.py`, `sim.py` | protocol, MIDI ports |
| Model | `registry.py`, `signal_path.py`, `editbuffer.py` | protocol |
| Reasoning | `planner.py`, `describe.py` | nothing device-specific except the reference text it is handed |
| Policy | `server.py` | all of the above |
| Presentation | `ui/index.html` | HTTP only |

The direction holds. `protocol.py` has no idea a planner exists, and
`planner.py` has no idea what a SysEx byte is. That separation is why the
simulator can stand in for hardware without either side knowing.

## What is actually wrong

Ranked by what it costs, not by how ugly it looks.

### 1. `ui/index.html` is 249 KB in one file

5,306 lines: 160 KB of JavaScript and 68 KB of CSS inline in one document,
with 109 top-level functions in a single flat scope.

The cost is not aesthetic. Three bugs in the last day were of a class a file
boundary would have prevented or made obvious:

- Handlers bound to `#knobs` while the graphic EQ lived in `#geqbox`, so the
  faders were dead on arrival and 501 tests passed over it.
- The same id (`cclear`) written twice in one template.
- A `[hidden]` attribute silently beaten by three different `display: flex`
  rules written hundreds of lines apart.

Everything is in reach of everything, so nothing can be reasoned about
locally, and the only way to catch a layout regression is a screenshot.

**Fix:** split into `ui/index.html`, `ui/app.css`, and JavaScript modules by
concern. Served as static files. No behaviour change, mechanical, testable.

### 2. `server.py` is 9,404 lines and 124 routes

Every concern in one module: device polling, planning, applying, settings,
recipes, sharing, snapshots, profiles, slot admin. Eight pieces of
module-level mutable state and two locks whose interaction is not written
down anywhere.

The state is the real risk, not the line count:

```
_lock              the device.  Held across MIDI round trips.
_settings_lock     planner settings. Held across a whole LLM call.
_last_snapshot     last good device reading, for offline
_snaps             undo / A / B
_profile           a loaded foreign rig profile, which OUTRANKS the device
_gig_mode          refuses everything but scene changes
_preset_cache      slot names
_shared_cache      shared recipe map
_synthetic_slots   simulated empty slots
```

`_profile` outranking the live device is correct and surprising, and it is
enforced by an `if` at the top of two handlers. Nothing stops a third handler
being written without it.

**Fix:** split routes into modules by concern; move the mutable state behind
a small number of explicit accessors so the precedence rules live in one place
rather than in each handler's first three lines.

### 3. Two lock scopes with no written contract

`_settings_lock` is held for the duration of an LLM call, which can be four
minutes on a describe-build. Anything else wanting to save settings waits, and
`/api/ai-settings` returns 409 after 2 seconds rather than blocking. That is
the right behaviour and it is discoverable only by reading three call sites.

**Fix:** one paragraph at the top of the module saying what each lock covers
and what is legal inside it.

### 4. UNDO does not survive a restart

`_snaps` is a module-level dict. Restart the server and every undo, A and B
snapshot goes with it, while the edit buffer on the rig keeps the changes they
were the way back from. Found the hard way: a transmit, then a restart, then
an undo that answered "nothing captured in undo" with the changes still on the
hardware.

It is recoverable, because nothing is ever stored without an explicit SAVE, so
reselecting the preset discards the buffer. But "reload your preset" is a
worse answer than UNDO, and the button implies a promise the process lifetime
does not keep.

**Fix:** write the undo snapshot to disk beside the settings. It is a few
dozen parameter values.

### 5. Presentation logic in `server.py`

`slot_label`, `state_text`, and the plan-shape prose exist to be read by
either a model or a person. They are formatting, sitting in the policy layer.
Harmless today, and the first thing to go wrong when a second client appears.

### 6. `ai_settings.py` has grown a second job

1,024 lines. It manages planner settings, and it also now installs software,
edits a third-party YAML config, derives a password and runs `brew`. Those are
setup concerns wearing a settings module's name.

**Fix:** `fm9/setup_guide.py`, leaving `ai_settings.py` to settings.

## What is right, and should not be "fixed"

- **One writer.** The server owns the MIDI port. Every write is serialised
  behind `_lock`. This is why two browser tabs cannot corrupt a preset.
- **The simulator is a real implementation**, not a mock. It is why 871 tests
  run in under a minute with no hardware.
- **The failure taxonomy in `planner.py`.** Transport failure falls through to
  the next backend; a reply that parses but says nothing useful does not. That
  distinction is load-bearing and easy to get wrong.
- **`validate_action` is a chokepoint.** Every path that can produce an action
  goes through it, including the ones added most recently. There are tests
  asserting new entry points cannot bypass it.
- **Tests describe failures, not functions.** They are named after what went
  wrong and the docstring says what it cost. That is why they survive
  refactors that rename things.

## Invariants

Break these and the program is a different, worse program.

1. Nothing reaches hardware without an explicit human confirmation.
2. Firmware and bootloader messages are unreachable by construction, not by
   check. Rule zero: never brick a device.
3. Storing is whitelisted to configured slots and refuses everything else.
4. Every action is validated against the device reference before it is shown,
   whatever produced it.
5. An undo snapshot is taken before any write, automatically.
6. Pedal 1 is never touched.

## Axe-Fx III existing-preset proposal contract

`devices/axefx3/existing_contract.py` is a pure proposal contract, currently unused
by the app. It validates a host-qualified scalar surface and all eight original
scene maps without importing a device or executor. Its review-only result does
not contain generic actions or grant firmware, model or write permissions.
