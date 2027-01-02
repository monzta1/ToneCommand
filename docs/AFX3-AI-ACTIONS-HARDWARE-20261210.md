# Current-sound AI actions: native acceptance, 10 December 2026

## Sources and scope

Combined writer: `7b543e0dabe700edee1686848811e34aa297192e`.
Consuming AI/Review/Confirm/SEND: `58d49276fc680d1e2452d9c772890e644b39d1fc`.
One real MK2, exact33.02.20261113 identity from settings_map.py, Axe-Edit1.15.04.
External monitoring muted; testpreset329 only, no Store.326/328 unchanged.
No NAM/IR/global/firmware/whitelist writes. One MIDI owner at a time.
Later documentation-only commits do not imply a different runtime test.

The scalar foundation's separate26-row/56-scalar-SET record is
[here](AFX3-SETTINGS-HARDWARE-20261210.md). It is not repeated or silently
relabelled as acceptance of the new transition boundary.

## Combined boundary qualification

The clean writer prepared five bypass reviews and a scene review against the
original saved329: zero mutation frames, full current state unchanged.
All five qualified effects (Compressor, Drive, Chorus, Delay, Reverb, instance1/A)
were enabled, independently confirmed active in Axe-Edit, then explicitly
restored and independently confirmed bypassed. Each apply checked the complete
observed state and all eight scene maps before and after the requested change.
Current-scene bypass was not inferred from a green GUI card alone.

Existing scene1 to2 and explicit2 to1 were also tested. Fresh independent
observations matched the declared destination and original maps/settings;
Axe-Edit confirmed both. Inherited GEQ band1,0 to0.1 to0dB, exercised the scalar
path through the combined boundary; the editor independently checked all10
gains and the complete original returned exactly.

Counts:10 official bypass SETs,2 scalar SETs and196 controlled verification/
requested scene recall frames. Recalls are mutations, not passive reads.
Three native matching-value trials (scene/bypass/scalar) emitted zero mutations,
including zero verification recalls, and retained the entire original.

## Actual ordinary browser and real AI

Four separately typed requests used the real request field, ordinary plan/stream
endpoint, existing Review/Confirm stages and actual SEND button. No HTTP reply
interception, manual replacement of the model's action, direct hidden prepare
shortcut, Store or second MIDI owner.

| Request | Plan ready, seconds | SEND, seconds | Total browser trial, seconds |
| --- | ---: | ---: | ---: |
| Widen the current scene by switching on existing Chorus1, preserve everything else |61.033|33.147|96.876|
| Switch existing Chorus1 off again, preserve everything else |57.476|33.606|93.601|
| Recall existing scene2 without editing its contents |60.834|34.494|98.240|
| Recall existing scene1 again without editing its contents |55.149|34.300|91.940|

A passive observer behind the unchanged final output guard verified that
planning, Review and Confirm emitted zero mutation frames. Each bypass SEND
emitted exactly one requested Chorus bypass SET and16 verification recalls;
each scene SEND emitted18 requested/verification recalls and no scalar/bypass
SET. No unknown SET was retried. Independent fresh complete observations and
separate editor comparisons passed for every apply/restore. The UI accurately
described scene-local bypass and preserved scene assignments, not a shared
Amp-channel edit. Both target and mute acknowledgements remained mandatory.

Provider qualification is bounded: the public HTTP planner used a private,
authenticated loopback QA endpoint backed by the existing qualified Codex
text runner/account/gpt-6.1-sol. Saved user provider/account/model configuration
and the normal installation were unchanged. This bridge is not shipped here;
these results do not qualify public Codex support, every provider, a fresh
installation or provider cancellation.

One private server encountered Windows Proactor/client-close10054 during
shutdown after its verified completed SEND. The MIDI lease refused a premature
reader; no second port open/takeover or device SET retry occurred. The editor
opened too early for that comparison was closed normally. Ordinary Ctrl+C
ended the waiting testserver; fresh native/editor checks then proved the full
original. Subsequent private servers used bounded graceful shutdown and closed
normally with MIDI released. This is retained evidence, not a claim that every
Windows shutdown scenario or production installation is fixed. Other private
readiness/label/golden-checksum fixture errors stopped before new device writes.

## Saved-state restoration

After the four verified restores, a separate existing qualified same-slot
recall explicitly reloaded saved329. Fresh full observation matched the
original digest
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
The independently qualified survey then matched all eight saved scene maps
against the original8December reference and returned toS1 unchanged.
This verifies the sampled saved preset, not a hash survey of every saved slot
or NAM/IR memory. No audible or physical MK1 acceptance is claimed.

## Software and evidence retention

Combined writer:160 mandatory/focused/inherited checks, including45 focused
cases. Caller:182 final mandatory/new AI/old planner/UI/language checks;
earlier215 old-workflow/planner and37 new API cases passed separately. Counts
overlap and are not summed. Full caller suite:5152passed,18skipped, one inherited
Windows symlink-privilege fixture explicitly deselected locally, one existing
Windows USB-discovery warning. CI/security tests were not weakened.

Exact writer head7b543e0: GitHub run48501278602,15 successful jobs. New caller
heads require their own CI result; the native run is not that evidence.
Local raw reports and wire snapshots remain retained, not public downloads.

| Local report | SHA256 |
| --- | --- |
| settings-current-ai-browser-bypass-apply-20261210.json |a18c3b260853583d3e09f18c59dacb9813a3b06fb8da5973fd743dc8df87f785|
| settings-current-ai-browser-bypass-restore-20261210.json |1dd64b7a96a5d1c316b1ecec9f8eb692387739ada4f052f3cce5c644cd062500|
| settings-current-ai-browser-scene-apply-20261210.json |5f2b6c9ed4fa287eceaf2ea43761b1f84ae3b8f6b263724e5ac01b7e7c76992c|
| settings-current-ai-browser-scene-restore-20261210.json |c0b1a7bca647898c666825a690798cb19069a65d3dbe77b0aa373fefd62cf45c|
| settings-current-ai-saved-recall-20261210.json |aad61bfb6e68f3b2afc94dff94b40fd27ab44cf6e3e740d6a16abe2d85de5049|

## Remaining release decisions

This is an opt-in current-sound pilot, one action per proposal. Model/cab
selection, whole rigs, channel assignment, controllers, Store and NAM are not
enabled. Active-effect scalar qualification retains the table's existing
conditions; enabling an effect does not silently qualify all its knobs.
Physical MK1 and audible acceptance remain separate.

Mandatory mute is retained for these qualification surveys because they
deliberately recall other scenes, not because a scalar bound is a physical
limiter. A production audition policy should separate bounded knob edits from
transitions, investigate avoiding verification recalls on every player apply,
and qualify scene-ignore/controller ownership and level/headroom conditions
before changing that behavior. This record is not a low-latency live-editing
policy or evidence of measured physical loudness. Model selection is the next
functional contribution after this current-sound foundation; NAM stays last.
