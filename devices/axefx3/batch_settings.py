"""Unregistered bounded scalar batch, reusing the measured preserving writer.

Preparation is read-only. One external mute confirmation covers one finite
batch, not future requests. No scene/model/bypass/level changes, Store, retry
or automatic rollback. Software tests do not qualify this on hardware.
"""
from copy import deepcopy
from dataclasses import dataclass, replace
import json
import time

from fm9.device import ReadOnly
from .settings_writer import SettingEdit, SettingsWriter, SettingsReadbackError
from .settings_schema import SCALAR_SCHEMA

MAX_SETTINGS = 8
SCHEMA = deepcopy(SCALAR_SCHEMA)
SCHEMA['properties']['actions']['maxItems'] = MAX_SETTINGS


def validate(raw, context):
    """All-or-none admission, using the existing scalar validator per row."""
    from . import settings_planning
    if type(raw) is not dict:
        raise ValueError('A bounded plain planner reply is required')
    # Validate text and clarification before considering any action.
    empty = settings_planning.validate(dict(raw, actions=[]), context)
    if empty.get('clarification') and empty['clarification'].strip():
        return empty
    actions = raw.get('actions')
    if type(actions) is not list or len(actions) > MAX_SETTINGS:
        raise ValueError('At most eight measured scalar settings per request')
    result, targets = [], set()
    for action in actions:
        if type(action) is not dict or action.get('kind') != 'set_param':
            raise ValueError('This batch accepts scalar settings only')
        admitted = settings_planning.validate(dict(raw, actions=[action]), context)['actions'][0]
        target = (admitted['block'], admitted['instance'], admitted['param'])
        if target in targets:
            raise ValueError('A setting may occur only once in a batch')
        targets.add(target)
        result.append(admitted)
    return dict(empty, actions=result)


@dataclass(frozen=True)
class BatchReview:
    edits: tuple
    baseline: str
    changes: tuple
    expires: float

    def preview(self):
        if all(c.get('source') == 'dynacab' for c in self.changes):
            return dict(batch=True,count=len(self.edits),family='CABINET',source='dynacab',
                control='Dyna-Cab controls',blocks=['Cab 1/A/IR1'],
                changes=deepcopy(list(self.changes)),stored=False,shared_channel=True,
                warning='Native Dyna-Cab only. Other scenes sharing Cab A share these settings. '
                    'Mode conversion is a separate explicit proposal. No hidden IR fallback, '
                    'level, bypass, routing, controller or Store. No automatic retry or Undo.')
        labels={'DISTORT':'Amp','REVERB':'Reverb','DELAY':'Delay','FUZZ':'Drive','CABINET':'Cab',
            'COMP':'Compressor','GEQ':'Graphic EQ','CHORUS':'Chorus','PHASER':'Phaser'}
        return dict(batch=True,count=len(self.edits),family='BATCH',control='Measured settings',
            blocks=list(dict.fromkeys(labels.get(c['family'],c['family'])+' 1/A' for c in self.changes)),
            changes=deepcopy(list(self.changes)),stored=False,shared_channel=True,
            warning='One finite batch on existing channel A. Shared scenes use the changed settings. '
                'No model, level, bypass, route, controller or Store changes. '
                'No automatic retry, Undo or physical limiter.')


class BatchSettingsWriter(SettingsWriter):
    """Same exact SET boundary; no app activation or second MIDI owner."""
    LIMIT = MAX_SETTINGS

    def review_setting(self, edit):
        with self._lock:
            self._batch_review = None
            return super().review_setting(edit)

    def review_settings(self, edits):
        with self._lock:
            self._batch_review, self._review = None, None
            if (type(edits) is not tuple or not 1 <= len(edits) <= self.LIMIT
                    or any(type(edit) is not self.EDIT_TYPE for edit in edits)):
                raise ValueError('A bounded tuple of exact immutable measured edits is required')
            checked = tuple(self.outp._checked_edit(e) for e in edits)
            if (len({e.preset for e in checked}) != 1
                    or len({(e.fixture.effect_id, e.row.word) for e in checked}) != len(checked)):
                raise ValueError('One preset and no repeated target settings')
            expires = time.monotonic() + 60
            self._identity()
            state = self.capture().data()
            changes = []
            try:
                for edit in checked:
                    review = SettingsWriter.review_setting(self, edit)
                    if json.loads(review.baseline)['state'] != state:
                        raise ReadOnly('Complete sound changed during batch preparation')
                    changes.append(review.preview())
                    expires = min(expires, review.expires)
            finally:
                self._review = None
            if self.capture().data() != state or time.monotonic() >= expires:
                raise ReadOnly('Batch preparation changed or expired')
            self._batch_review = BatchReview(checked, json.dumps(state, sort_keys=True),
                tuple(changes), expires)
            return self._batch_review

    def apply_settings(self, review, *, external_audio_muted=False):
        if external_audio_muted is not True:
            raise ReadOnly('Explicit muted external monitoring for this batch required')
        with self._lock:
            if (type(review) is not BatchReview or review is not getattr(self, '_batch_review', None)
                    or time.monotonic() >= review.expires):
                raise ReadOnly('Batch review is foreign, consumed, stale or expired')
            self._batch_review, self._review = None, None
            self._identity()
            expected = json.loads(review.baseline)
            if self.capture().data() != expected:
                raise ReadOnly('Complete sound differs from the reviewed batch')
            started, sent = False, 0
            try:
                for edit in review.edits:
                    if time.monotonic() >= review.expires:
                        raise ReadOnly('Batch deadline expired; no further setting sent')
                    inner = SettingsWriter.review_setting(self, edit)
                    if json.loads(inner.baseline)['state'] != expected:
                        raise ReadOnly('Sound changed between reviewed batch steps')
                    inner = replace(inner, expires=min(inner.expires, review.expires))
                    self._review = inner
                    started = True
                    result = SettingsWriter.apply_setting(self, inner, external_audio_muted=True)
                    sent += int(result['sent'])
                    after = self.capture().data()
                    eid, word = str(edit.fixture.effect_id), edit.row.word
                    if abs(after['bulk'][eid][word] - edit.row.expected_word(edit.value)) > 1:
                        raise SettingsReadbackError('Requested setting changed after scalar verification')
                    # Admit only this already independently verified word. Never
                    # adopt an arbitrary fresh capture as a new authority.
                    expected['bulk'][eid][word] = after['bulk'][eid][word]
                    if after != expected:
                        raise SettingsReadbackError('Unrequested state changed between batch steps')
                return dict(verified=True, sent=sent, checked=len(review.edits), stored=False)
            except (ReadOnly, ValueError, OSError, RuntimeError) as error:
                if started:
                    self._uncertain = True
                    raise SettingsReadbackError('Batch may be partial. Inspect; no retry or automatic restore.') from error
                raise
            finally:
                self._review = None
