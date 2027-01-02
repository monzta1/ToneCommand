# Compare supplied recordings, without touching the rig

This optional comparison works without a connected device. It uses the existing
`fm9/measure.py` service, not a second analyzer or the Fractal Tone Match block.
No AI call, automatic capture, playback, reamping or hardware change is performed.
Ordinary preset requests and A/B recall retain their existing behavior.

## Player workflow

1. Prepare two recordings you have permission to use: a reference and your own
   output. Use comparable notes, register and picking where possible. Different
   performances, pickups, instruments, speakers and recording chains can explain
   spectral differences; an uploaded file does not prove an isolated guitar or
   an actual recording from your unit. Do not fetch protected music externally.
2. Export a short **16-bit PCM WAV**, mono/stereo, at44.1/48/88.2/96kHz. Each file
   is limited to30seconds and12MiB. No automatic conversion or resampling occurs.
3. Open **COMPARE**, then **COMPARE RECORDINGS**. Choose the reference and your
   recording, select which is the baseline, and confirm permission to use both.
4. Click **COMPARE RECORDINGS**. Numbers are **the other recording minus the
   named baseline**. Swapping the baseline reverses the direction. Each file's
   acquisition result appears alongside six spectral-region differences.
5. Check missing facts and invalid-acquisition messages before interpreting the
   result. There is deliberately no aggregate similarity percentage or claim
   that a tone is correct. Nothing proposes or sends a preset adjustment.

LUFS is supported only at48kHz by the existing K-weighting implementation.
Other supported rates retain spectrum/dynamics, with missing loudness explicit.
Mono inputs have no stereo measurement. Too-short, silent, clipped or dropped-out
signals retain the existing service's invalid result; they cannot produce a tone
pass. Its historical USB-endpoint wording describes a file fault here, not proof
that your Fractal or USB connection was measured. Band ratios are relative to
each file's whole-spectrum energy, not absolute physical output level.

Identical file content is explicitly marked, even under two different upload
IDs. Zero measured differences are not independent capture/rig verification.

## Privacy, limits and cancellation

Files are uploaded only to this local TC server and measured from immutable
bytes, not a caller-supplied filename, URL or filesystem path. Audio is not saved
and is not placed in the captures folder. Only measurements, fingerprints and
method metadata are cached, never the source filename or the original audio.
There are at most32records, with15-minute reuse expiry. Expired entries are
reclaimed on the next operation; restarting TC clears all of them. A server
restart, eviction or expiry requires reuploading both files.

One analysis runs at a time. An overlapping upload is refused as busy. Cancel
stops the browser's subsequent requests and ignores stale responses; analysis
already accepted by the server may finish. It cannot reach the rig. Clearing
results clears the page, not another user's memory cache. Authentication and
same-origin checks are the existing install-wide access-key boundary, not a
sandbox against software running as the same operating-system user.

## API and implementation

- `POST /api/measure/upload`: `{data: <base64 WAV>, authorized: true}`. Explicit
  body/decoded-byte, format, chunk/alignment/rate/channel/duration checks happen
  before analysis. Returns an opaque ID, fingerprint, shared measurement and
  method metadata. No file path or model instructions are accepted.
- `POST /api/measure`: `{upload: <other ID>, baseline_upload: <baseline ID>,
  baseline_label: <short name>}`. Reuses `measure.compare()` on snapshots. No
  re-read of a mutable local file or mixed upload/path request. Original path
  requests and `/api/measure/balance` are unchanged.
- Shared measurement now accepts a binary stream as well as a path. Existing
  path evidence and numerical algorithms are unchanged. Input integrity is
  separate from musical judgment; no new tone threshold or EQ rule is added.

Tests use generated non-musical PCM, never reference songs, IRs or models.
Software/browser acceptance is not native hardware, listening, automatic
capture or a refinement-loop claim. Such extensions require separate scope
and an explicitly reviewed supported write path.
