# Bounded multiple-setting preparation

The eight-setting component is not a default app capability. A separate
explicit two-setting Reverb consumer is described in
`AFX3-AI-REVERB-BATCH.md`; it does not expose the core's eight-item ceiling.

The next AI-first slice can use this contract for up to eight distinct scalar
settings in the current preset/scene. It reuses the measured settings table,
strict scalar validator and the same exact single-use output permit per SET.
The complete finite list is reviewed before any write. One target-bound mute
consent can cover that list, never a later request. Each step still gets fresh
readback and complete unrelated-state preservation. Unknown or partial outcomes
latch the connection, skip remaining settings and never retry or auto-restore.

Not supported by this component: model selection, scene/bypass transitions,
structural builds, controller bindings, level writes, Store, unmuted monitoring
or a physical limiter. Existing scalar model/channel/firmware and delta limits
are unchanged. Multiple individually bounded boosts are not a loudness proof.

## Remaining acceptance before app registration

1. Synthetic batch faults, duplicate/oversized lists, strict consent, stale
   observations, expiration, preservation and old scalar compatibility.
2. Exact MK2 identity and fresh full baseline on authorized muted preset329.
3. Two small measured scalar writes, independent display/full-state comparison,
   separate explicit restoration and Axe-Edit verification; nothing stored.
4. Bind an immutable whole-batch ticket into ordinary AI Review/Confirm/SEND,
   show all changes and partial-result counts, revoke consent on any revision.
5. Real typed request/native browser acceptance on the final revision. Only
   then can the new bounded path be enabled. Existing single-edit paths remain.

The two-setting native component test below passed. App registration and real
AI/browser/SEND acceptance remain pending. Synthetic tests alone must not be
reported as a hardware-qualified multi-change user feature.

## Software results, 23 December 2026

144 mandatory, batch and existing scalar tests passed on Windows/Python3.12.
The final batch cases include partial second-write failure, all-no-op
preservation and a late change to the requested word after inner verification.
That last change stops the batch rather than being adopted as approved state.
This is synthetic traffic with isolated fake ports and a packet
clock, not hardware acceptance. Local report:
`batch-settings-late-word-gates-20261223.xml`. No app wiring is included.

## Native component acceptance, 23 December 2026

Exact runtime source: `f95c9d7c9a79fd638028946e6124c1942eb57c19`.
Hardware: owner's physical Axe-Fx III MK2, exact measuredFW33.02.20261113
identity. Preset329/scene1 only, external monitoring confirmed muted. Existing
Reverb1/A Small Room remained bypassed, with Level0dB, model, route, channels,
other blocks and modifiers preserved. No new fixture or model was installed.

One batch changed Time1.8 to2.0 seconds and Mix15 to17 percent. Exactly two SETs
were sent, with independent device displays and complete-state verification.
After ordinary Axe-Edit comparison, a separately prepared batch restored1.8/15,
again exactly two SETs. A second independent editor comparison and fresh final
read-only connection confirmed exact full original restoration. No Store,
preset selection, scene recall, model/bypass, NAM/IR/global or firmware write.

Installed Axe-Edit1.15.04 was used unchanged. Its Software Update popup was
closed normally, never accepted or installed. Each editor instance closed
normally before TC reopened MIDI. No injection or forced process termination.

Local records: `native-batch-{baseline,apply,restore,final}-20261223.json` and
`native-batch-editor-{baseline,apply,restore}-20261223.json`. Apply20.578s,
explicit restoration17.437s, including capture and preservation checks.
The original and final complete-state digest is
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.

This qualifies that two-setting component case, not an eight-setting hardware
ceiling, an active-effect batch, an app workflow, audible matching or physical
MK1. The next consuming profile should start with the qualified two-setting
scope and keep native/app acceptance separate.
