# Measured settings and AI caller: MK2 acceptance, 10 December 2026

## Scope and provenance

One Axe-Fx III MK2, firmware33.02.20261113, exact identity SHA256
`7f6b964ac95cdab2512926d6f735a32328e133d76475b1aea7e443cd637ee0e5`.
Axe-Edit III1.15.04 provided independent ordinary display/grid comparisons.
External monitoring remained muted. Only testpreset329 was changed in the edit
buffer;326/328 were not used. No Store, NAM, IR, global, firmware or whitelist
operation. Only one MIDI owner at a time.

| Source | Exact native-tested commit |
| --- | --- |
| Measured table | `6563313b179ea9c97ac284a1355cc6d08bdbc31c` |
| Generic scalar writer | `27af04b6db842aa2283ac209071f803cbf54fb43` |
| Consuming AI/SEND pilot | `4df69ab9e5ac53eea8d2d767055edefa77b028cc` |

Writer runtime SHA256 in the generic-writer checkout (LF):
`de4188a0d0d1bf46e96d714141ca36c673759de2ae81895d05c21b4b05885e9f`.
The AI checkout's Windows CRLF bytes hash to
`80a8de35cc9bee908dea4380b5a086f3bf8bcccb12fb27694be49d1e1c7307f8`;
normalizing CRLF to LF matches the first hash. The Git writer source is
unchanged between these two native-tested commits. The AI server manifest
retains its own exact runtime file fingerprints.
Later documentation-only commits do not imply a different native runtime test.

## Generic writer: all26 rows, 52 SETs

Every change used the public review/apply interface and final one-use SET
boundary. Every restore was a separate explicit review, never a retry or
automatic rollback. Each SET required fresh complete observations, coherent
independent display/raw words and preservation of every other observed surface.
Each apply and restore group was separately compared in Axe-Edit with TC closed.

| Fixture, instance1/channelA | Shared parameter IDs | Apply and explicit restore |
| --- | --- | --- |
| Amp, 59 Bassguy Bright |11,13| Gain1.8 to2.3 to1.8; Mid5 to5.5 to5 |
| Drive, T808 Mod, bypassed |1,2,4| Drive0 to0.1 to0; Tone5 to5.1 to5; Mix100 to99.9 to100 |
| Chorus, Analog Stereo, bypassed |4,10| Depth35 to35.1 to35; Mix20 to20.1 to20 |
| Phaser, Digital Mono, isolated |5,11| Depth5 to5.5 to5; Mix50 to49.5 to50 |
| Delay, Digital Mono, bypassed |12,14,0| Time320 to321 to320ms; Feedback0 to0.1 to0; Mix15 to15.1 to15 |
| Reverb, Room: Small Room, bypassed |11,0| Time1.8 to1.9 to1.8s; Mix15 to15.1 to15 |
| Compressor, Modern VCA, bypassed |0,11| Threshold-36 to-35.9 to-36dB; Mix100 to99.9 to100 |
| GEQ, 10 Band Variable Q, bypassed |0 through9| Each of10 bands0 to0.1 to0dB |

Delay Tempo was already NONE; Compressor automatic modes were already OFF.
No modifier was reassigned. Model/dependency/channel conditions were not
relaxed. The Amp was deliberately prepared bypassed at-12dB; the isolated
Phaser had no cables. Fixture preparation was an explicit ordinary editor
operation, not a claim that the scalar writer can select models or build grids.
Its allowed preparation delta was compared independently before scalar tests.

Two further Compressor SETs qualified its distinct true-zero encoding: Threshold
-36 to0 to-36dB, independently displayed0.0/-36.0dB and fully restored. This
covers the table's0.75 zero scalar in addition to the feedback/GEQ0.5 and
ordinary0 encodings exercised above. It is not exhaustive range/model coverage.

## Actual typed request, Review, Confirm and SEND: two further SETs

On the clean AI pilot, an actual browser typed:

> Adjust the current sound only: give the amp a little more breakup by setting
> its gain to2.3. Do not change any other setting, model, bypass, scene, channel,
> name or level. No new preset and no save.

The real selected model returned one DISTORT_DRIVE proposal. The existing
Review/Confirm/SEND stages required target and external-mute acknowledgement.
SEND verified2.3 in the edit buffer, no Store. Fresh independent full-state
observation found only AmpA word1 changed; Axe-Edit displayed Treble Gain2.30,
Mid5.00, Level-12.0dB and the same model/bypass. A new typed restore request
used the same complete workflow to return Gain1.8. Native full fixture equality
and independent Axe-Edit1.80 were verified. No intercepted/fabricated HTTP reply
or manual replacement of the model's action was used.

Provider qualification is bounded: the public HTTP planner talked to a private
authenticated loopback QA endpoint backed by the existing qualified Codex
runner/account and gpt-6.1-sol. Saved user provider/account/model settings and
the normal TC install were unchanged. The bridge is not a shipped feature or
proof of a fresh installation or every provider. The model calls took9.14s and
8.39s; these are not total observation/build/send times. An initial browser
test-helper metadata-path error timed out before any POST. Its negative report
was retained; the corrected browser run did not retry any unknown device SET.

Total native scalar SETs in this record:52 core +2 true-zero +2 AI/SEND =56.
There was no audible acceptance: the Amp was bypassed and monitoring muted.

## Restoration and saved-state check

After every scalar was verified restored, a separate existing qualified
canonical same-slot preset recall explicitly discarded the temporary fixture.
This operation is not part of the new writer's authority. A fresh complete
read of saved329 matched the original baseline exactly, digest
`ab0ff16c6c6cb70282d321c7e9a75cd4c89ccd7a16ae9727b81af7dbf4210e6e`.
Axe-Edit independently confirmed the original14-block row, active Double Verb
Vibrato, Gain1.80/Mid5.50/Level-12.0 and removal of the isolated Phaser.
The separately qualified scene survey also returned all eight saved scene maps
identical to the original8December reference, then returned unchanged toS1.
No claim of a hash survey of every saved slot or NAM/IR memory.

Private helper errors (wrong method/display-label assumptions and the initially
uncounted added Phaser metadata) stopped comparisons without repeating writes;
negative reports were retained. No public preservation mask was widened to
make those fixtures pass. Unknown writes were not automatically restored.

## Retained artifact fingerprints

These hashes identify local raw reports, not publicly downloadable artifacts.
They contain no permission to replay the traffic. Condensed results above are
the reviewable record; raw device/account-specific harnesses are not shipped.

| Local report | SHA256 |
| --- | --- |
| settings-native-apply-20261210.json |853bdd4f511fe721e1ed01a6663686efe174a41f1ec15798ca75f1a8dbf9bf75|
| settings-native-restore-20261210.json |a90ceb655a480057580693a440f2ce7cd7008632f234c632dc722d6509e9c94d|
| settings-amp-native-apply-20261210.json |4147622814075a78b14121a8b67471a2e9c93aeb28174db35b73ff7720518c75|
| settings-amp-native-restore-20261210.json |ba94bc6140f6945ab963ab008c0574185ab10b70a596b440925727f33d9b237d|
| settings-phaser-counted-native-apply-20261210.json |ba87c71ffc4c9609cf68215b571dc591d8b58e96a0f6d59ae92d4a6c494b7c4d|
| settings-phaser-counted-native-restore-20261210.json |6f2f00cb404c95e83bb20a30d864bcc18588eb5e117944f2e28142cd0b9b8a31|
| settings-ai-browser-apply-v2-20261210.json |08c0b18f95bde8b074cebd074895db4041551948b6cc1381a8973d6934565cbc|
| settings-ai-browser-restore-v2-20261210.json |3edac27b177c59e4b2b43a3e4f4bd30c351b622c96593837bba8b2c320747cf8|
| settings-original-recall-20261210.json |ef90bae210d0e5fb7eced1d95cb3975d8d29a13f87b5f5b86c4e25853b6c8577|

## Software/CI and remaining acceptance

Mandatory plus final affected checks142passed. The full AI-pilot suite ran
5067passed/18skipped with the inherited Windows symlink-privilege fixture
explicitly deselected locally. The earlier unmodified generic-writer full run
retains5016passed/18skipped/one WinError1314 fixture-setup failure. No tests,
checks or guards were weakened. Exact native-tested heads24/25/26 each have
15 successful GitHub jobs; later heads need their own CI result.

Physical MK1, audible acceptance, unmuted audition policy, bypass/scene execution
in the consuming workflow, model/cab choice and multi-action planning remain
separate work. This pilot adjusts a current sound; it does not build a full rig.
NAM stays last. No separate per-family manual screen is proposed for merging.
