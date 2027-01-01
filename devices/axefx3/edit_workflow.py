"""Unregistered preparation for an app REVIEW/CONFIRM/SEND bridge.

Explicitly injected measured writer, one action, one existing connection.
Never opens ports, combines connections, enables generic capabilities,
registers routes, calls an AI or invokes the generic FM9 executor.
"""
from dataclasses import dataclass
import json
import secrets
import threading
import time

from fm9.device import ReadOnly
from .amp_writer import AmpEdit, AmpWriter
from .beta5_amp_writer import Beta5AmpWriter
from .release3302_amp_writer import Release3302AmpWriter
from .name_edits import NameEdit
from .name_writer import NameWriter
from .settings_writer import SettingEdit, SettingsWriter
from .current_writer import TransitionEdit, CurrentSoundWriter
from .model_writer import ModelEdit,ModelCurrentWriter
from .staged_model_writer import StagedModelWriter
from .batch_settings import BatchSettingsWriter,BatchReview
from .batch_profiles import BATCH_WRITER_TYPES,scope_for


def _expires(review):
    if type(review) is BatchReview:return review.expires
    return review.expires if type(review.edit) in (SettingEdit,TransitionEdit,ModelEdit) else review._expires

FIELDS = dict(kind=None, block=None, instance=1, param=None, value=None,
              bypassed=None, type_name=None, position=None, ref=None,
              bank=None, pedal=None, reason='')


def proposal(actions, preset):
    """Strict raw action validation BEFORE shared Action may coerce booleans.

    Returns the existing app Action field shape and the exact writer edit.
    No unknown keys, irrelevant non-null fields, batch, Store or whole rig.
    """
    if type(actions) is not list or len(actions) != 1 or type(actions[0]) is not dict:
        raise ValueError('This preparation accepts exactly one plain action')
    raw = actions[0]
    if set(raw) - set(FIELDS):
        raise ValueError('Unknown action fields require a separate reviewed contract')
    action = dict(FIELDS, **raw)
    if type(action['instance']) is not int or action['instance'] != 1:
        raise ValueError('Only instance 1 is supported')
    if type(action['reason']) is not str or len(action['reason']) > 2048:
        raise ValueError('Reason must be a bounded string')
    kind = action['kind']
    if type(kind) is not str:
        raise ValueError('Action kind must be an explicit string')
    allowed = {'kind', 'block', 'instance', 'reason', 'type_name'}
    if kind == 'set_param':
        allowed = {'kind', 'block', 'instance', 'reason', 'param', 'value'}
        if type(action['block']) is not str or action['block'].lower() not in ('amp', 'distort'):
            raise ValueError('Only Amp 1/channel A is supported')
        if type(action['param']) is not str:
            raise ValueError('Parameter must be an explicit supported identifier')
        control = {'DISTORT_DRIVE':'gain', 'DISTORT_MID':'mid'}.get(action['param'])
        edit = AmpEdit(preset, control, action['value'])
        action['value'] = float(action['value'])  # Shared Action/JS round-trip shape.
    elif kind in ('rename_preset', 'rename_scene'):
        if action['block'] not in (None, 'PRESET' if kind == 'rename_preset' else 'SCENE'):
            raise ValueError('Rename target is ambiguous')
        scene = None
        if kind == 'rename_scene':
            allowed.add('value')
            value = action['value']
            if type(value) not in (int, float) or value not in range(1, 9):
                raise ValueError('Scene name target must be an integer 1..8')
            scene = int(value)
            action['value'] = float(value)
        edit = NameEdit(preset, action['type_name'], scene)
    else:
        raise ValueError('Only rename, Gain or Mid is supported; no Store or structural actions')
    if any(value is not None for key, value in action.items() if key not in allowed):
        raise ValueError('Irrelevant action fields must be absent or null')
    return action, edit


@dataclass
class _Pending:
    writer: object
    edit: object
    review: object
    token: str
    digest: str
    action_json: str
    preset: int
    scene: int
    stage: str = 'plan'
    armed_until: float = 0


class EditWorkflow:
    """Preparation only, no constructor or registration in server.py.

    selected returns the host's current writer. host_lock MUST be the same
    lock used by device switching, Gig Lock and disconnect, acquired here
    before the workflow and writer locks. Do not call while already holding
    a non-reentrant host lock. fingerprint can be server.plan_digest.
    """
    def __init__(self, *, selected, host_lock, gig_locked, fingerprint, clock=time.monotonic):
        self._selected, self._host_lock = selected, host_lock
        self._gig_locked, self._fingerprint, self._clock = gig_locked, fingerprint, clock
        self._lock, self._pending = threading.RLock(), None

    @staticmethod
    def _canonical(action):
        return json.dumps(action, sort_keys=True, separators=(',', ':'), allow_nan=False)

    def _context(self, writer, preset, scene):
        if (self._gig_locked() is not False or self._selected() is not writer
                or type(writer) not in (NameWriter, AmpWriter, Beta5AmpWriter, Release3302AmpWriter, SettingsWriter, CurrentSoundWriter, ModelCurrentWriter, StagedModelWriter,*BATCH_WRITER_TYPES)
                or writer._closed or writer._uncertain or writer.chassis != 'mk2'):
            raise ReadOnly('Selected measured writer, Gig Lock off and a certain open connection required')
        if type(scene) is not int or scene not in range(1, 9):
            raise ValueError('Pin the current scene explicitly')
        current = writer.current_preset()
        if (type(preset) is not int or not current or current[0] != preset
                or writer.current_scene() != scene):
            raise ReadOnly('Preset or scene changed; prepare and review again')

    def _view(self, pending):
        change = dict(pending.review.preview(), executable=False)
        return dict(token=pending.token, plan_digest=pending.digest,
                    actions=json.loads(pending.action_json) if type(pending.review) is BatchReview else [json.loads(pending.action_json)], stage=pending.stage,
                    expected_preset=pending.preset, expected_scene=pending.scene,
                    change=change, can_send=(pending.stage == 'confirm'
                                            and self._clock() < pending.armed_until),
                    stored=False, undo_available=False,
                    warning=change['warning'] if type(pending.edit) in (TransitionEdit,ModelEdit) or type(pending.review) is BatchReview else
                        'Edit buffer only. No automatic undo or physical limiter; other scenes may share the edited channel.')

    def prepare(self, actions, *, expected_preset, expected_scene, whole_rig=False,
                expected_writer=None, expected_observation=None):
        with self._host_lock, self._lock:
            self._pending = None  # A replacement, even refused, disarms the old plan.
            if whole_rig is not False:
                raise ValueError('Whole-rig builds are outside this prepared bridge')
            writer = self._selected()
            if expected_writer is not None and writer is not expected_writer:
                raise ReadOnly('The selected connection changed during planning')
            batch=type(writer) in BATCH_WRITER_TYPES
            if batch:
                from .settings_planning import batch_proposal
                action,edit=batch_proposal(actions,expected_preset,expected_scene,scope_for(writer).name)
            elif type(writer) in (SettingsWriter,CurrentSoundWriter,ModelCurrentWriter,StagedModelWriter):
                from .settings_planning import proposal as measured_proposal
                action, edit = measured_proposal(actions, expected_preset, expected_scene)
            else:
                action, edit = proposal(actions, expected_preset)
            needed = type(writer) if batch else ModelCurrentWriter if type(edit) is ModelEdit else CurrentSoundWriter if type(edit) is TransitionEdit else SettingsWriter if type(edit) is SettingEdit else AmpWriter if type(edit) is AmpEdit else NameWriter
            accepted = (SettingsWriter,CurrentSoundWriter,ModelCurrentWriter,StagedModelWriter) if needed is SettingsWriter else (CurrentSoundWriter,ModelCurrentWriter,StagedModelWriter) if needed is CurrentSoundWriter else (ModelCurrentWriter,StagedModelWriter) if needed is ModelCurrentWriter else (AmpWriter, Beta5AmpWriter, Release3302AmpWriter) if needed is AmpWriter else (needed,)
            if type(writer) not in accepted:
                raise ReadOnly('Explicit matching writer injection required; no fallback or second connection')
            self._context(writer, expected_preset, expected_scene)
            method = writer.review_settings if batch else writer.review_model if type(edit) is ModelEdit else writer.review_transition if type(edit) is TransitionEdit else writer.review_setting if type(edit) is SettingEdit else writer.review_amp if needed is AmpWriter else writer.review_name
            review = method(edit)  # Reads only. The opaque native review stays server-side.
            if expected_observation is not None:
                observed=json.loads(review.baseline) if type(review) is BatchReview else json.loads(review.baseline)['state']
                if type(writer) not in (SettingsWriter,CurrentSoundWriter,ModelCurrentWriter,StagedModelWriter,*BATCH_WRITER_TYPES) or observed != expected_observation:
                    raise ReadOnly('The current sound changed since the AI observation')
            self._context(writer, expected_preset, expected_scene)
            digest = self._fingerprint(action if batch else [action])
            if type(digest) is not str or not digest.isascii() or not 1 <= len(digest) <= 128:
                raise ValueError('A bounded app plan fingerprint is required')
            pending = _Pending(writer, edit, review, secrets.token_urlsafe(32), digest,
                               self._canonical(action), expected_preset, expected_scene)
            if self._clock() >= _expires(review):
                raise ReadOnly('Native review expired during preparation')
            result = self._view(pending)
            self._pending = pending
            return result

    def _take(self, stage, token, actions, plan_digest, expected_preset, expected_scene, whole_rig):
        pending, self._pending = self._pending, None  # Consume before validation/IO.
        if (pending is None or pending.stage != stage or type(token) is not str
                or not token.isascii() or not secrets.compare_digest(token, pending.token)
                or type(plan_digest) is not str or not plan_digest.isascii()
                or not secrets.compare_digest(plan_digest, pending.digest)
                or whole_rig is not False or type(expected_preset) is not int
                or expected_preset != pending.preset or type(expected_scene) is not int
                or expected_scene != pending.scene or self._clock() >= _expires(pending.review)):
            raise ReadOnly('Missing, changed, out-of-order, expired or consumed review')
        if type(pending.writer) in BATCH_WRITER_TYPES:
            from .settings_planning import batch_proposal
            action,_=batch_proposal(actions,expected_preset,expected_scene,scope_for(pending.writer).name)
        elif type(pending.writer) in (SettingsWriter,CurrentSoundWriter,ModelCurrentWriter,StagedModelWriter):
            from .settings_planning import proposal as measured_proposal
            action, _ = measured_proposal(actions, expected_preset, expected_scene)
        else:
            action, _ = proposal(actions, expected_preset)
        if self._canonical(action) != pending.action_json:
            raise ReadOnly('Actions changed since review; prepare a new revision')
        self._context(pending.writer, pending.preset, pending.scene)
        if (self._clock() >= _expires(pending.review)
                or (getattr(pending.writer,'_batch_review',None) if type(pending.review) is BatchReview else pending.writer._review) is not pending.review):
            raise ReadOnly('Native review changed or expired during the transition')
        return pending

    def review(self, token, actions, plan_digest, *, expected_preset, expected_scene, whole_rig=False):
        with self._host_lock, self._lock:
            p = self._take('plan', token, actions, plan_digest, expected_preset, expected_scene, whole_rig)
            p.stage = 'review'
            result = self._view(p)
            self._pending = p
            return result

    def confirm(self, token, actions, plan_digest, *, expected_preset, expected_scene,
                whole_rig=False, target_confirmed=False, external_audio_muted=False, acknowledge_channel_reset=False):
        with self._host_lock, self._lock:
            p = self._take('review', token, actions, plan_digest, expected_preset, expected_scene, whole_rig)
            if target_confirmed is not True or external_audio_muted is not True:
                raise ReadOnly('Explicit target review and fully muted external monitoring required')
            if type(p.edit) is ModelEdit and acknowledge_channel_reset is not True:
                raise ReadOnly('Explicit replacement of shared Amp A voicing must be acknowledged')
            p.stage = 'confirm'
            p.armed_until = min(self._clock() + 8, _expires(p.review))
            result = self._view(p)
            self._pending = p
            return result

    def send(self, token, actions, plan_digest, *, expected_preset, expected_scene,
             whole_rig=False, target_confirmed=False, external_audio_muted=False, acknowledge_channel_reset=False):
        with self._host_lock, self._lock:
            p = self._take('confirm', token, actions, plan_digest, expected_preset, expected_scene, whole_rig)
            if (target_confirmed is not True or external_audio_muted is not True
                    or self._clock() >= p.armed_until):
                raise ReadOnly('Fresh confirmed target, mute and unexpired SEND arm required')
            if type(p.edit) is ModelEdit and acknowledge_channel_reset is not True:
                raise ReadOnly('Explicit replacement of shared Amp A voicing must be acknowledged')
            method = p.writer.apply_settings if type(p.review) is BatchReview else p.writer.apply_model if type(p.edit) is ModelEdit else p.writer.apply_transition if type(p.edit) is TransitionEdit else p.writer.apply_setting if type(p.edit) is SettingEdit else p.writer.apply_amp if type(p.edit) is AmpEdit else p.writer.apply_name
            # The writer rereads its full baseline and rechecks expiry itself.
            # Unknown outcomes propagate unchanged; no catch, retry or restore.
            consent = dict(external_audio_muted=True)
            if type(p.edit) is ModelEdit:
                consent['acknowledge_channel_reset']=True
            out = method(p.review, **consent)
            applied=json.loads(p.action_json) if type(p.review) is BatchReview else [json.loads(p.action_json)]
            result = dict(results=[dict(action=a, ok=out['verified'],
                                     detail='Verified in edit buffer; not stored; no automatic undo.') for a in applied],
                        health=[], verified=out['verified'], sent=out['sent'], stored=False,
                        undo_available=False, stage='sent')
            if type(p.review) is BatchReview:
                result.update(batch=True,checked=out['checked'])
            if type(p.edit) in (TransitionEdit,ModelEdit):
                result['scene_maps_checked']=out['scene_maps_checked']
            return result

    def discard(self):
        with self._host_lock, self._lock:
            self._pending = None
            return dict(stage='request', can_send=False, stored=False)
