# Axe-Fx III AI-first current-sound pilot

This consumes the measured settings table and generic preserving writer.
It is a deliberately bounded first end-to-end caller, not all Axe-Fx III
support. No per-family screen is added. Existing default read-only behavior
is retained unless the process explicitly selects TONECOMMAND_AXEFX3_AI_3302=1.
That opt-in cannot overlap the older writer flags. Physical MK1, other exact
firmware identities, models and channels remain outside this qualification.

## Player workflow

Use the ordinary request field, for example: "Give this current sound a
little more bite without changing its volume." The conversation receives the
available measured settings, and the ordinary plan endpoint receives the
same limits. A request can produce one current-sound scalar proposal or a
clarifying question. Review, Confirm and SEND use the existing shared stages.
The legacy manual Amp input is hidden for this selected writer.

Before Review, strict validation rejects invented settings, wrong instances,
booleans as numbers, out-of-range values and unsupported operations. This
initial caller refuses multi-action plans rather than partially sending them.
It does not build a new preset, select models/cabs, enable effects, recall
scenes, assign channels/controllers, rename or Store. Those transitions need
separate integration of their component evidence. The 26-row vocabulary is
not a promise that all 26 are available in the loaded sound: fixture/model/
channel/bypass/dependency conditions determine what is offered.

AI planning does not write. The connection and complete original observed
state are rechecked after the AI reply and inside preparation's host lock.
The single-use native review starts after planning; target changes, disconnect,
Gig Lock, changed proposals and stale tickets cannot authorize SEND. There is
no fallback to the generic FM9 executor or a different writer. Stored presets
remain untouched by construction: the writer has no Store operation.

The selected existing planner/account is used; this contribution changes no
provider, authentication or model configuration. It currently calls the
ordinary blocking planner under the settings lock. A cancelled client cannot
prepare or send its reply, but prompt cancellation latency still depends on
the backend's blocking call. No claim that every provider is interruptible.

## Acceptance status

Tests drive the ordinary API and review/confirm/send routes using independent
synthetic MIDI ports and an isolated fake AI. They cover successful application,
no duplicate SEND, unsupported requests and state/connection races.

On 10 December, the clean generic writer was qualified on MK2/33.02.20261113:
all 26 mapped controls were changed, independently compared in Axe-Edit and
explicitly restored. A real browser then submitted two typed requests through
the ordinary plan/stream, Review, Confirm and SEND routes: Gain1.8 to2.3 and a
new request restoring1.8. Both were verified by fresh complete native reads
and independent Axe-Edit comparison. This was real model output, not mocked
HTTP. See [the dated hardware record](AFX3-SETTINGS-HARDWARE-20261210.md).

The provider fixture was a private authenticated loopback endpoint using the
owner's existing, previously qualified Codex text runner/account/model. The
public 1.6.9 planner's existing HTTP transport was used without changing the
normal installation, saved provider, credentials or model. The private bridge
is not included here and does not qualify a shipped Codex backend, every
provider, a fresh user installation or provider cancellation.

No audible acceptance or physical MK1 test is claimed. Reloading saved329
matched the full original observation and all eight original scene maps;
this is not a hash survey of every saved preset or NAM/IR memory. The installed
broader fork is not changed by publishing this draft.

The qualification mute requirement and previous bypass conditions are retained.
Player auditioning with monitoring on needs a separate justified policy and
test. Parameter bounds are not a physical audio limiter. NAM stays last.
