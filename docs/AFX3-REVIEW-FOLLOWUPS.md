# Axe-Fx III review follow-ups

Addresses the three non-blocking follow-ups on upstream PR361.

1. The target checkbox no longer grants Amp A replacement consent. A separate
   checkbox names the shared-channel consequence. Revocation disarms SEND and
   every invalidation clears all consent. Non-model edits do not show it.
2. The public manual `edit/prepare` endpoint refuses all four AI writer types.
   Only the existing planner integration creates their review tickets. An
   expired AI review returns to Request with the original prompt preserved.
   Manual Amp writers retain their existing bounded prepare path.
3. `AMP_CHANNEL_WORDS=142` names the channel A model-reset slice. Words21 and28
   remain individually preserved. The inherited writer also retains its fully
   verified post-reset state under the existing lock. The staged final check
   compares the entire capture against that snapshot, not only the masked
   pre-reset observation. A later unrelated change inside0..141 cannot hide
   behind the legitimate reset allowance. Fault-injection cases cover1,11,140,
   141 and the first channel B word142; each latches without retry or restore.

This changes consent/admission and adds a stricter final check. It does not
change device frames, firmware profiles, scalar ranges, model choices, Store,
default read-only support or the requirement for muted monitoring. The existing
hardware records remain component evidence, not a new native acceptance run
for this revision. New hardware checks will be recorded separately.

## Software verification, 23 December 2026

575 mandatory and affected tests passed on Windows/Python3.12. This includes
the shipped JavaScript controller, all four AI prepare refusals, normal AI
Review/Confirm/SEND with injected fake ports, manual-writer compatibility,
strict reset consent, named-mask faults and generated language catalogs.
Report: `review-followups-final-v2-gates-20261223.xml` in the owner's local
evidence directory. Counts overlap earlier runs and must not be added.

The immediate fake-port model/staging fixtures explicitly use the repository's
packet clock. Production deadlines and real write/settle checks are unchanged.
No physical unit or real AI account was used in this verification. This PR is
a draft while final integration and independent native acceptance remain open.
