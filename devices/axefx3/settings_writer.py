"""One preserving scalar writer driven by the measured settings table.

No app registration, AI authority, model, bypass, scene, channel or Store
operation. The exact output permit is consumed before transport. Any uncertain
write latches the connection: never retry a SET or automatically restore it.
Refactoring evidence is software only until a separate native acceptance run.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import math
import re
import struct
import threading
import time

import mido

from fm9 import protocol as shared
from fm9.device import ReadOnly
from . import protocol, settings_map as measured
from .live_observation import LiveReader, ObservationOutput


def display_query(eid, pid):
    admitted = {(fixture.effect_id, row.word)
        for (family, _), row in measured.PARAMS.items()
        for fixture in (measured.FIXTURES[family],)}
    admitted.update((fixture.effect_id, pid)
        for fixture in measured.FIXTURES.values() for pid, _ in fixture.display_checks)
    if type(eid) is not int or type(pid) is not int or (eid, pid) not in admitted:
        raise ReadOnly('Only measured scalar/dependency displays; never model selectors')
    return protocol.envelope(1, [16, 0, *shared.encode14(eid), *shared.encode14(pid)])


@dataclass(frozen=True)
class SettingEdit:
    preset: int
    family: str
    param_id: int
    value: float

    def __post_init__(self):
        if type(self.preset) is not int or self.preset not in range(1024):
            raise ValueError('Pin the current MK2 wire preset, 0..1023')
        row = measured.lookup(self.family, self.param_id)
        if row is None:
            raise ValueError('This setting has no measured Axe-Fx III mapping')
        row.check(self.value)

    @property
    def row(self):
        return measured.lookup(self.family, self.param_id)

    @property
    def fixture(self):
        return measured.FIXTURES[self.family]

    def frame(self):
        row = self.row
        scalar = (row.zero_scalar if self.value == 0 else
            struct.unpack('<f', struct.pack('<f', self.value))[0] / row.set_divisor)
        if scalar is None:
            raise ValueError('No measured zero setter')
        return protocol.envelope(1, [82 if self.value == 0 else 9, 0,
            *shared.encode14(self.fixture.effect_id), *shared.encode14(row.word),
            *shared.encode_f32_septets(scalar), 0, 0, 0, 0])


class SettingsReadbackError(RuntimeError):
    """Unknown write outcome. Inspect before reconnecting; never retry."""


class _SettingsOutput(ObservationOutput):
    EDIT_TYPE = SettingEdit

    @staticmethod
    def _checked_edit(edit):
        return SettingEdit(edit.preset, edit.family, edit.param_id, edit.value)

    @staticmethod
    def _display_query(eid, pid):
        return display_query(eid, pid)

    def __init__(self, port, chassis):
        super().__init__(port, chassis)
        self._permit = None

    @contextmanager
    def _once(self, edit, expires):
        if (type(edit) is not self.EDIT_TYPE or self._permit is not None
                or type(expires) not in (int, float) or not math.isfinite(expires)
                or time.monotonic() >= expires):
            raise ReadOnly('One typed unexpired setting edit required')
        checked = self._checked_edit(edit)
        self._permit = (threading.get_ident(), tuple(checked.frame()), expires)
        try:
            yield
        finally:
            self._permit = None

    def send(self, message):
        frame = tuple(message.bytes()) if message.type == 'sysex' else ()
        if len(frame) == 14 and frame[5:8] == (1, 16, 0):
            eid, pid = shared.decode14(*frame[8:10]), shared.decode14(*frame[10:12])
            if frame == tuple(self._display_query(eid, pid)):
                self.guard.check(1)
                return self._port.send(mido.Message('sysex', data=frame[1:-1]))
        permit = self._permit
        if permit and permit[:2] == (threading.get_ident(), frame):
            self._permit = None
            if time.monotonic() >= permit[2]:
                raise ReadOnly('Setting review expired at the actual send boundary')
            self.guard.check(1)
            return self._port.send(mido.Message('sysex', data=frame[1:-1]))
        return super().send(message)


@dataclass(frozen=True)
class SettingsReview:
    edit: SettingEdit
    baseline: str
    expires: float

    def preview(self):
        before = json.loads(self.baseline)
        fixture = measured.scalar_fixture(self.edit.family,
            before['state']['bulk'][str(self.edit.fixture.effect_id)])
        return dict(preset=self.edit.preset, scene=before['state']['scene'],
            family=self.edit.family, channel='A', instance=1,
            model=fixture.model, control=self.edit.row.label,
            before=before['shown'], after=self.edit.value,
            shared_channel=True, stored=False,
            warning='Other scenes sharing channel A share this setting. Routing, levels and bypass stay unchanged.')


class SettingsWriter(LiveReader):
    """Opt-in component. Default adapter and generic executor stay unchanged."""
    EDIT_TYPE = SettingEdit
    REVIEW_TYPE = SettingsReview

    @staticmethod
    def _display_query(eid, pid):
        return display_query(eid, pid)

    def __init__(self, ports=None, *, chassis='mk2'):
        if chassis != 'mk2':
            raise ReadOnly('Physical MK1 qualification is separate')
        self._review, self._uncertain = None, False
        super().__init__(ports, chassis=chassis)

    @staticmethod
    def _output(port, chassis):
        return _SettingsOutput(port, chassis)

    def _send(self, frame):
        self.outp.send(mido.Message('sysex', data=frame[1:-1]))

    def set_chassis(self, chassis):
        if chassis != 'mk2':
            raise ReadOnly('The measured writer connection is pinned to MK2')
        super().set_chassis(chassis)

    def _identity(self):
        if self._closed or self._uncertain or self.chassis != 'mk2':
            raise ReadOnly('Exact measured MK2 required; inspect after uncertainty')
        reply = self._identity_reply()
        if not reply or hashlib.sha256(bytes(reply)).hexdigest() != measured.IDENTITY_SHA256:
            raise ReadOnly('Exact firmware identity differs; no inherited write approval')

    def _text(self, eid, pid):
        query = self._display_query(eid, pid)
        def parse(data):
            if (len(data) != 58 or data[5:11] != query[6:12]
                    or data[18:20] != [32, 0] or data[52:-1] != [0]*5):
                return None
            bits = ''.join(f'{b:07b}' for b in data[20:52])
            raw = bytes(int(bits[i:i+8], 2) for i in range(0, 224, 8))
            return raw.split(b'\0', 1)[0].decode('ascii', errors='strict').strip() if b'\0' in raw else None
        return self._request(1, query[6:-2], parse)

    def _display(self, edit):
        text = self._text(edit.fixture.effect_id, edit.row.word)
        formats = {
            'number': r'(\d{1,3}(?:\.\d{1,3})?)',
            'signed_number': r'([+-]?\d{1,2}\.\d{2})',
            'percent': r'(-?\d{1,3}\.\d{1,2}) %',
            'decibels': r'(-?\d{1,2}\.\d{1,2}) dB',
            'seconds': r'(\d{1,3}\.\d{1,3}) (?:s|sec)',
            'milliseconds': r'(\d{1,5}(?:\.\d{1,3})?) (ms|s)',
        }
        match = re.fullmatch(formats[edit.row.display], text or '')
        if not match:
            return None
        multiplier = 1000 if edit.row.display == 'milliseconds' and match[2] == 's' else 1
        return float(match[1]) * multiplier

    def _setting_display(self, edit, state):
        """Check one frozen cohort row and independent display, never a permit.

        Planning brackets the whole read-only cohort with complete captures.
        Review/SEND still call _observe for their own fresh complete checks.
        """
        fixture, row = edit.fixture, edit.row
        eid = fixture.effect_id
        blocks = [b for b in state['status'] if b['effect_id'] == eid]
        words = state['bulk'].get(str(eid))
        fixture = measured.scalar_fixture(edit.family, words)
        if (state['preset'][0] != edit.preset or len(blocks) != 1
                or blocks[0]['channel'] != fixture.channel or blocks[0]['channels_supported'] != 4
                or (fixture.bypassed is not None and blocks[0]['bypassed'] is not fixture.bypassed)
                or words is None or len(words) != fixture.words
                or any(words[pid] != value for pid, value in fixture.required_words)):
            raise ReadOnly(f'Existing {fixture.model}, {edit.family} 1/A and measured fixture conditions required')
        protected = (row.word, *fixture.protected_modifiers)
        if any(m[8] == eid and m[9] in protected for m in state['modifiers']):
            raise ReadOnly('Setting or dependency is modifier-owned, even source NONE')
        for pid, expected in fixture.display_checks:
            if self._text(eid, pid) != expected:
                raise ReadOnly('Existing verified dependency required; no automatic mode change')
        shown = self._display(edit)
        if (type(shown) not in (int, float) or not math.isfinite(shown)
                or not row.bulk_min <= shown <= row.bulk_max
                or abs(row.from_word(words[row.word])-shown) > row.tolerance):
            raise ReadOnly('Independent display and whole-block setting disagree')
        return shown

    def _observe(self, edit):
        self._identity()
        state = self.capture().data()
        shown = self._setting_display(edit, state)
        if self.capture().data() != state:
            raise ReadOnly('Complete observed state changed during display inspection')
        self._identity()
        return dict(state=state, shown=shown)

    def review_setting(self, edit):
        if type(edit) is not self.EDIT_TYPE:
            raise ValueError(f'An explicit {self.EDIT_TYPE.__name__} is required')
        with self._lock:
            self._review = None
            before = self._observe(edit)
            if edit.row.max_delta is not None and abs(before['shown']-edit.value) > edit.row.max_delta + 1e-8:
                raise ReadOnly('The measured Amp review permits at most one unit of change')
            self._review = self.REVIEW_TYPE(edit, json.dumps(before, sort_keys=True), time.monotonic()+60)
            return self._review

    def apply_setting(self, review, *, external_audio_muted=False):
        if external_audio_muted is not True:
            raise ReadOnly('Confirm muted external monitoring for this qualification component')
        with self._lock:
            if (type(review) is not self.REVIEW_TYPE or review is not self._review
                    or time.monotonic() >= review.expires):
                raise ReadOnly('Review is stale, foreign, consumed or expired')
            self._review = None
            before = self._observe(review.edit)
            if json.dumps(before, sort_keys=True) != review.baseline:
                raise ReadOnly('Observed state changed since Review')
            edit, row = review.edit, review.edit.row
            expected = row.expected_word(edit.value)
            if time.monotonic() >= review.expires:
                raise ReadOnly('Review expired during preflight')
            if (abs(before['shown']-edit.value) <= row.verify_tolerance
                    and abs(before['state']['bulk'][str(edit.fixture.effect_id)][row.word]-expected) <= 1):
                return dict(verified=True, sent=False, stored=False)
            success = False
            try:
                with self.outp._once(edit, review.expires):
                    self._send(edit.frame())
                for _ in range(3):
                    time.sleep(.15)
                    after = self._observe(edit)
                    unchanged = deepcopy(after)
                    actual = unchanged['state']['bulk'][str(edit.fixture.effect_id)][row.word]
                    unchanged['state']['bulk'][str(edit.fixture.effect_id)][row.word] = before['state']['bulk'][str(edit.fixture.effect_id)][row.word]
                    unchanged['shown'] = before['shown']
                    if unchanged != before:
                        raise SettingsReadbackError('Unrequested state changed; stopped')
                    if abs(after['shown']-edit.value) <= row.verify_tolerance and abs(actual-expected) <= 1:
                        success = True
                        return dict(verified=True, sent=True, stored=False)
                raise SettingsReadbackError('Setting not verified; no write retry')
            except Exception as error:
                raise SettingsReadbackError('Write may have happened; inspect before reconnecting') from error
            finally:
                if not success:
                    self._uncertain = True
