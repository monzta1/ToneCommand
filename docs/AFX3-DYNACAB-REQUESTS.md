# Native Dyna-Cab requests, bounded current-sound caller

Status: opt-in preparation. This source is not proof of native caller or real
provider/GUI acceptance until the corresponding exact-source records exist.
Stacked on the pure contract in fork52 and qualified native component in53.

## Player workflow

Use the existing request screen, not an effect-specific editor. The compact
cabinet source selector distinguishes Factory IR, User IR and Dyna-Cab. This
caller supports native Dyna-Cab writes only; Factory/User IR selection returns
a clarification before invoking the planner. It never substitutes a similarly
named static IR or guesses a bank/slot. Ordinary FM9 and existing III callers
retain their previous behavior when no new source preference is supplied.

For example, on an existing Dyna-Cab1/A/IR1 fixture:

> Use the native 1x12 Blankenship Dyna-Cab, Dynamic2 microphone, position7.50
> and distance12cm. Preserve the rest of the current sound and do not save.

The AI receives the recorded58-name roster, four microphone types, exact
observed mode/current controls, physical units and measured ranges. It may
propose up to four distinct cabinet/microphone/position/distance edits as one
finite batch. All actions must pass the strict validator before Review.
Names in catalog metadata do not authorize any native operation.

Mode conversion is ONE separate explicit proposal. A Legacy fixture cannot
receive placement/selector edits before a separate reviewed switch to Dyna-Cab.
Likewise, returning to Legacy is not a request to choose/install an IR. A mode
change cannot be mixed into the other four edits or hidden in a larger build.
Ambiguous or unsupported requests produce a question or limitation, not partial
admission or a claim that a complete rig has been built.

The shared Review cards show native cabinet/microphone names and physical
position/distance, not just ordinals. Shared-channel consequences remain
visible. Confirm requires the exact target and external audio mute. SEND is
click-only and uses the existing short arm and overall60s native deadline.
Nothing is stored permanently. There is no automatic Undo, retry or rollback.

## Explicit activation and scope

`TONECOMMAND_AXEFX3_AI_DYNACAB_3302=1` selects the exact Dyna-Cab caller. It
cannot overlap other experimental writer profiles. Default connections remain
read-only. Exact measured MK2 FW33.02.20261113 identity and fresh observed
existing Cab1/A/IR1 are required; declaring MK2 or matching a cache name is not
qualification. Physical MK1 and other firmware remain separate.

No new route, transport opcode, native control, other slot/channel/instance,
level, bypass, routing, controller, global MIDI/I/O, NAM/IR installation or
Store permission is introduced. Existing full-preset workflows are not enabled
by this bounded current-sound opt-in.

## Shared implementation and preservation

`DynaCabBatchWriter` combines the existing qualified Dyna-Cab output boundary
with the existing preserving batch transaction. Two closed generic hooks in
the batch engine use the writer's exact edit type and canonical constructor;
target uniqueness is checked by native effect/word. Old scalar types still
refuse Dyna-Cab edits, and the Dyna-Cab output still refuses scalar edits.
There is no second copied SET, observation, timeout, retry or recovery loop.

The same native deadline covers preparation and every step. Before Review,
the host brackets independent displays with matching complete observations.
Before SEND, the immutable action list, source, writer instance, target, ticket
and baseline must still match. Each native step verifies its display and full
counted block, updates only the already verified target word in the expected
state, and checks every other observed surface remains unchanged.

An uncertain or partial write latches the connection and consumes the ticket;
remaining edits stop. A fresh request never automatically restores or retries
an unknown write. Read-only settling remains distinct from write retry.

## Acceptance ladder

The earlier component53 record on public0750b14 passed39 explicit native SETs,
10 independent editor stage checks and complete original-state restoration,
including active/bypassed cases and literal zeros. That qualifies those
controls, not automatically this new batch/host caller.

1. Synthetic source/schema/validator, exact typed boundary, normal plan/review/
   confirm/send, stale/tampered ticket, unsupported-mode/source, uncertainty,
   no partial admission and original caller regression tests.
2. Exact public caller on the MK2: fresh original329 baseline, bounded batch,
   independent display/readback and complete unrelated-state preservation.
3. Independent Axe-Edit comparison, explicit restoration, repeated complete
   original equality and normal app handoff. No Store.
4. Separately record a real selected-provider typed request and actual browser
   Review/Confirm/SEND. A consuming host with a private provider is not proof
   that the unchanged public package ships that provider integration.

No reference recording, licensed model/IR, private dump or credentials are
included. This contribution adds no analyzer, sourced rig research, capture or
refinement loop; follow the agreed order on upstream issue99.
