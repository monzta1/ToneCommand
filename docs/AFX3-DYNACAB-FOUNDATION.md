# Axe-Fx III Dyna-Cab foundation

Status: offline metadata/intent contract only. Not a released cabinet writer,
catalog discovery tool, GUI choice or hardware qualification.

## Why a separate source

Factory IR, User IR and native Dyna-Cab are distinct choices. An IR with a
similar cabinet name does not implement Dyna-Cab microphone selection or
placement. Existing guide-sidecar references and `resolve_dynacab()` describe
Factory IR pairings; those existing paths are unchanged by this increment.

`devices/axefx3/dynacab_intent.py` provides:

- Explicit `factory_ir`, `user_ir` and `dynacab` source kinds. A legacy IR
  boundary refuses `dynacab` rather than guessing a bank or slot.
- Immutable cabinet/microphone intent with descriptive position and distance
  goals. There are no assumed native units, ranges, selectors or tonal promises.
- Immutable, caller-supplied inventory metadata tied to a declared exact device,
  chassis and firmware, with a provenance record. No actual catalog is bundled
  or claimed measured. Labels remain untrusted metadata, not instructions.
- Missing/mismatched catalog, cabinet and microphone reports. Even a matching
  catalog has `can_execute=False` and retains every pending native check.

No caller is wired to this module yet. It creates no actions, reads no device,
opens no MIDI/network/file connection and registers no endpoint or feature
flag. It does not activate a Dyna-Cab mode or change existing permissions.
An imported inventory or declared chassis cannot authorize a hardware write.
The normal running application and its saved configuration are left unchanged.

## Next acceptance slices

1. Observe the installed FX3 Dyna-Cab catalog independently. Measure native
   mode, cabinet/microphone selectors, position/distance units, scales and
   ranges on exact firmware. Record what happens to other Cab-channel data
   during a mode change; do not assume Legacy data survives or matches FM9.
2. Implement qualified native writes with fresh context, independent readback,
   unrelated-state preservation, explicit restoration and Axe-Edit checks.
   Use the approved test target, no automatic Store, IR or NAM installation.
   Unknown writes stop; there is no blind retry or rollback.
3. Use the existing shared Request/Review/Confirm/SEND and cabinet picker.
   Show Factory IR/User IR/Dyna-Cab separately, disclose shared channels, ask
   about ambiguous/unsupported requirements and never silently convert modes.
   Prove an actual AI/browser/native case separately from synthetic tests.
4. Reuse upstream Epic G (#99, children #100 through #105), in particular
   `fm9/measure.py` and its acquisition/evidence/policy contracts, rather than
   build a second FFT or sound-check engine. FX3 capture/routing and writes
   need their own qualification; FM9 `OUTPUT_SCENE` words are not FX3 authority.

Per the maintainer's 1 January2027 direction, this is slice A before native
slice B. Manual uploads into the existing comparison panel may progress in
parallel using `fm9/measure.py`; do not add another analyzer. General sourced
rig research, refinement, capture and iteration stay outside this contribution
until Dyna-Cabs land and their interfaces are agreed in a separate issue.
No reference recording, licensed IR/model payload or private hardware dump is
included. A full-mix spectrum does not prove an isolated guitar or original rig.

## Evidence boundary

Tests use explicitly synthetic cabinet/microphone names and firmware labels.
They prove source separation, strict immutable input, context checks, explicit
missing facts and absence of native authority. They do not prove a real
catalog, Dyna-Cab unit operation, MK1 compatibility, audible matching or safe
physical volume. Hardware and GUI acceptance remain pending.

Maintainer direction and agreed contribution order:
https://github.com/monzta1/ToneCommand/issues/99#issuecomment-8289215573

This PR does not ship a measured roster or change the cabinet picker. Its
caller-supplied catalog shape is the pure prerequisite for the native mapping
and real source choices in the following slices. Hardware evidence in the
unofficial integration does not automatically qualify a different public head.

## Local software verification, 1 January2027

The public full suite completed with6082 passed,18 skipped and one failure:
`tests/test_edge_cases.py::test_a_symlink_out_of_the_library_is_refused`.
Windows refused the fixture's symlink creation with WinError1314 before its
security assertion. The same test independently failed at that same step on
clean upstream1.6.11 (`a7572c1`). The test and protection are unchanged; no OS
privilege was enabled and the security assertion was not weakened or skipped.

The initial mandatory-gates process separately aborted with a Windows native
access violation during TestClient thread startup. That is retained as a failed
attempt, not a pass. The isolated unchanged-code gates run subsequently passed:
131 tests in267.97s, including all77 new intent cases. Actual hosted CI is
reported separately in the PR and is not inferred from these local results.
No native device, installed catalog or GUI acceptance is inferred for this
unconnected metadata component.
