"""Bounded manual WAV intake for the existing measurement service, no device.

Audio is measured from an immutable bytes snapshot, never a caller's path.
Only measurements/fingerprints are cached, in memory, for fifteen minutes.
No files, capture adapter, model call, tone verdict or write authority.
"""
from __future__ import annotations

import base64
import binascii
from collections import OrderedDict
from copy import deepcopy
import hashlib
import io
import json
import re
import struct
import threading
import time
import uuid
import wave

from fm9 import measure

MAX_BYTES = 12 * 1024 * 1024
MAX_SECONDS = 30
RATES = (44100, 48000, 88200, 96000)
MAX_RECORDS = 32
TTL = 15 * 60
IDENTIFIER = re.compile(r'[a-f0-9]{32}\Z')
LIMITATIONS = [
    'Different notes, picking, instruments and recording chains can explain differences.',
    'An upload does not prove an isolated guitar, a unit recording or matched performances.',
    'File measurements do not measure physical loudness or certify a matching tone.',
    'No recording, playback, AI call, hardware adjustment or automatic refinement is performed.',
]


class UploadError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def validate_wav(data):
    if len(data) < 44 or data[:4] != b'RIFF' or data[8:12] != b'WAVE':
        raise UploadError('Choose an uncompressed 16-bit PCM WAV file.')
    if int.from_bytes(data[4:8], 'little') + 8 != len(data):
        raise UploadError('The WAV length is inconsistent or truncated; export it again.')
    offset, audio_chunks, audio_bytes = 12, 0, 0
    while offset < len(data):
        if offset + 8 > len(data):
            raise UploadError('The WAV contains an incomplete chunk header.')
        size = int.from_bytes(data[offset+4:offset+8], 'little')
        audio_chunks += data[offset:offset+4] == b'data'
        if data[offset:offset+4] == b'data':
            audio_bytes = size
        offset += 8 + size + size % 2
        if offset > len(data):
            raise UploadError('The WAV contains a truncated chunk.')
    if audio_chunks != 1:
        raise UploadError('Use a WAV with one unambiguous audio data chunk.')
    try:
        with wave.open(io.BytesIO(data), 'rb') as wav:
            rate, frames, channels = wav.getframerate(), wav.getnframes(), wav.getnchannels()
            if wav.getsampwidth() != 2 or wav.getcomptype() != 'NONE' or channels not in (1, 2):
                raise UploadError('Use 16-bit PCM WAV, mono or stereo. No conversion is performed.')
            if rate not in RATES:
                raise UploadError('Use 44.1, 48, 88.2 or 96 kHz; LUFS is measured only at 48 kHz.')
            if not 0 < frames <= rate * MAX_SECONDS:
                raise UploadError('Choose a nonempty WAV segment of at most 30 seconds.')
            if audio_bytes != frames * channels * 2:
                raise UploadError('The WAV sample data is not aligned to complete frames.')
            if len(wav.readframes(frames)) != frames * channels * 2:
                raise UploadError('The WAV sample data is truncated; export it again.')
    except (wave.Error, EOFError, struct.error) as error:
        raise UploadError('The WAV header or sample data is invalid.') from error


class Uploads:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.records = OrderedDict()
        self.lock = threading.Lock()
        self.analysis = threading.Lock()

    def _expire(self):
        now = self.clock()
        for key in list(self.records):
            if now - self.records[key][0] >= TTL:
                del self.records[key]

    def upload(self, body):
        if not isinstance(body, dict) or set(body) != {'data', 'authorized'}:
            raise UploadError('Send WAV data and explicit permission, not a path or URL.')
        if body['authorized'] is not True:
            raise UploadError('Confirm that you have permission to use this recording.')
        encoded = body['data']
        if not isinstance(encoded, str):
            raise UploadError('The WAV data must be base64 text.')
        if len(encoded) > 4 * ((MAX_BYTES + 2) // 3):
            raise UploadError('Choose a WAV of at most 12 MiB.', 413)
        if not self.analysis.acquire(blocking=False):
            raise UploadError('Another recording is being measured. Try again when it finishes.', 429)
        try:
            try:
                data = base64.b64decode(encoded, validate=True)
            except (binascii.Error, ValueError) as error:
                raise UploadError('The WAV data could not be decoded.') from error
            if len(data) > MAX_BYTES:
                raise UploadError('Choose a WAV of at most 12 MiB.', 413)
            validate_wav(data)
            pol = measure.policy()
            with io.BytesIO(data) as source:
                result = measure.measure(source, pol=pol)
            record = dict(id=uuid.uuid4().hex, sha256=hashlib.sha256(data).hexdigest(),
                          bytes=len(data), measurement=result,
                          method=dict(service='fm9.measure', version=1, fft=measure.FFT,
                                      smoothing_octave=measure.SMOOTH_OCTAVE,
                                      bands=pol['bands'], policy_version=pol['version'],
                                      policy_sha256=hashlib.sha256(json.dumps(pol, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest(),
                                      spectral_channels='mono average',
                                      loudness_rate=measure.RATE),
                          reuse_ttl_seconds=TTL)
            with self.lock:
                self._expire()
                while len(self.records) >= MAX_RECORDS:
                    self.records.popitem(last=False)
                self.records[record['id']] = (self.clock(), record)
            return self._public(record)
        finally:
            self.analysis.release()

    @staticmethod
    def _public(record):
        out = deepcopy(record)
        out['measurement'] = out['measurement'].as_dict()
        out['limitations'] = list(LIMITATIONS)
        out['audio_stored'] = False
        return out

    def compare(self, body):
        if (not isinstance(body, dict) or set(body) - {'upload', 'baseline_upload', 'baseline_label'}
                or not {'upload', 'baseline_upload'} <= set(body)):
            raise UploadError('Choose two uploaded measurements; do not mix upload IDs with paths.')
        ids = [body['upload'], body['baseline_upload']]
        if any(not isinstance(key, str) or not IDENTIFIER.fullmatch(key) for key in ids):
            raise UploadError('Choose the two uploaded recordings again.')
        if ids[0] == ids[1]:
            raise UploadError('Choose two recordings, not the same upload twice.')
        label = body.get('baseline_label', 'reference recording')
        if (not isinstance(label, str) or not label.strip() or len(label) > 120
                or any(ord(char) < 32 for char in label)):
            raise UploadError('Choose a short printable name for the baseline.')
        with self.lock:
            self._expire()
            if any(key not in self.records for key in ids):
                raise UploadError('A measurement expired or TC restarted. Upload both recordings again.', 404)
            actual, baseline = [deepcopy(self.records[key][1]) for key in ids]
        a, b = actual['measurement'], baseline['measurement']
        if actual['method'] != baseline['method']:
            raise UploadError('Measurement methods or policies differ. Upload both recordings again.')
        comparison = (measure.compare(a, b, label) if a.valid and b.valid else
                      {'error': 'Both recordings need valid acquisition before comparison.'})
        return dict(upload=self._public(actual), baseline_upload=self._public(baseline),
                    compare=comparison, direction='upload minus named baseline',
                    same_content=actual['sha256'] == baseline['sha256'],
                    limitations=list(LIMITATIONS), hardware_written=False,
                    audio_stored=False, aggregate_tone_score=None)
