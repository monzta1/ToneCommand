# Per-effect controller choice contract

This small extraction is a pure intent validator, not a controller installer
or a new UI. A host supplies explicit `Choice` values for Wah, Volume and Pitch.
The proposed plan must preserve each chosen source and Auto Engage mode. Without
a choice, only an unchanged existing assignment can be retained; otherwise ask
the user. Selecting Wah External 2 never chooses Volume or Pitch External 2.

The initial intent vocabulary mirrors the tested fork: External 1/2, Wah Off or
Fast Pos, and Volume/Pitch Off. These labels do not imply any firmware supports
their writes. Direct pedal inputs, other sources and modes need later explicit
support. No global MIDI CC mapping is inferred from an External source label.

There are no device imports, addresses, curve defaults, allocation frames,
application routes, AI calls or account access. No hardware support flag changes.
Integration with clarification questions, review UI, fresh observation and a
separately qualified writer is a follow-up. Software tests do not establish
MK1/MK2 compatibility, physical sweep, auto-bypass or audible behavior.
