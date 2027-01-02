# Axe-Fx III measured settings vocabulary

This is the first AI-first slice requested in issue 2 of Axelman8/ToneCommand.
It adds no transport, route, GUI, planner permission or firmware inheritance.
The table uses the FM3 pattern: keys are the shared registry's family/ID;
the row records the Axe-Fx III's own word and scales.

The 26 controls cover Amp Gain/Mid and the 24 controls in the component batch.
Every row is pinned to MK2, exact identity 33.02.20261113, existing instance 1,
channel A and the stated model. Six effect fixtures were qualified bypassed;
the Amp and isolated Phaser fixtures retain their measured bypass state.
These conditions are not optional and a model roster does not expand them.
No physical MK1 qualification is inferred.

The later [Double Verb scalar qualification](AFX3-DOUBLEVERB-SETTINGS.md)
adds one separately measured alternate for Gain/Mid only. The eight default
fixtures, model resets and bypass eligibility are unchanged; the alternate
requires active Double Verb/A at its exact observed -12 dB Level word.

## Evidence reused, not repeated

The immutable fixture records link the hardware component PR for each family.
The 8 December index is at
https://github.com/Axelman8/ToneCommand/issues/2#issuecomment-7524167869.
It records 222 SETs including separate browser and bypass trials, independent
Axe-Edit comparison and complete observed-state restoration on test preset329.
Amp Gain/Mid evidence is in monzta1/ToneCommand PR344. This data-only slice
does not claim a new hardware run or qualify its future consuming writer.

Admitted ranges differ from bulk decoding ranges. Delay Feedback, Compressor
Threshold and GEQ gains have distinct signed zero encodings; Time has an
offset bulk scale. Display formats also differ: GEQ gains are unitless.
Delay requires already verified Tempo NONE; Compressor automatic modes must
already be OFF. Modifier ownership remains disqualifying, even source NONE.
Amp changes retain the maximum one-unit delta per review.

## Next slices

One generic preserving writer should consume this table, then a planner note
and validator should expose only its available settings through normal
Review/Confirm/Send. Reject unknown actions before Review. Current sound only,
no Store, routing, models, channel writes, controller assignment or NAM.
Do not land the per-family manual UI drafts as separate screens.

Level bounds are not a physical limiter. Existing fixture bypass/mute rules
are retained here; changing the monitoring policy needs a separately justified
and tested consuming workflow, not an unexplained removal during refactoring.
