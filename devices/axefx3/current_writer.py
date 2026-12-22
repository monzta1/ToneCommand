"""One current-sound owner: scalar rows plus measured bypass/scene transitions.

Preparation is read-only. Complete scene-map surveys are mutations and occur
only inside a confirmed SEND, never as part of AI planning or Review.
No registration here, model selection, channel assignment, Store or NAM.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import json
import threading
import time

import mido

from fm9.device import ReadOnly
from fm9.protocol import decode14, encode14
from . import protocol, settings_map as measured
from .scene_observation import SceneRecall, recalled
from .settings_writer import SettingEdit, SettingsWriter, SettingsReadbackError, _SettingsOutput


# The five explicit 33.02 bypass fixtures from component PR11. Not every
# effect/model in the scalar table automatically gains bypass permission.
BYPASS_FAMILIES = ('COMP','REVERB','DELAY','CHORUS','FUZZ')
BYPASS_IDS = tuple(measured.FIXTURES[f].effect_id for f in BYPASS_FAMILIES)


@dataclass(frozen=True)
class TransitionEdit:
    preset: int
    scene: int
    kind: str
    value: int | bool
    effect_id: int | None = None

    def __post_init__(self):
        if type(self.kind) is not str:
            raise ValueError('Explicit transition kind required')
        if type(self.preset) is not int or self.preset not in range(1024):
            raise ValueError('Pin the current MK2 wire preset0..1023')
        if type(self.scene) is not int or self.scene not in range(1,9):
            raise ValueError('Pin the current scene1..8')
        if self.kind=='scene':
            if type(self.value) is not int or self.value not in range(1,9) or self.effect_id is not None:
                raise ValueError('One explicit destination scene1..8, no block')
        elif self.kind=='bypass':
            if type(self.value) is not bool or type(self.effect_id) is not int or self.effect_id not in BYPASS_IDS:
                raise ValueError('One measured instance1 bypass fixture and boolean required')
        else:
            raise ValueError('Only measured bypass or scene recall')

    def frame(self):
        return (SceneRecall(self.value).frame() if self.kind=='scene' else
            protocol.envelope(10,[*encode14(self.effect_id),int(self.value)]))


class _CurrentOutput(_SettingsOutput):
    def __init__(self,port,chassis):
        super().__init__(port,chassis)
        self._transition_permit=None

    @contextmanager
    def _once(self,edit,expires):
        if self._transition_permit is not None:
            raise ReadOnly('Scalar and transition permits cannot overlap')
        with super()._once(edit,expires):
            yield

    @contextmanager
    def _transition_once(self,edit,expires):
        if (type(edit) is not TransitionEdit or self._permit is not None
                or self._transition_permit is not None or type(expires) not in (int,float)
                or not time.monotonic()<expires<float('inf')):
            raise ReadOnly('One exact unexpired transition requires an idle boundary')
        checked=TransitionEdit(edit.preset,edit.scene,edit.kind,edit.value,edit.effect_id)
        self._transition_permit=(threading.get_ident(),tuple(checked.frame()),expires)
        try:
            yield
        finally:
            self._transition_permit=None

    def send(self,message):
        frame=tuple(message.bytes()) if message.type=='sysex' else ()
        permit=self._transition_permit
        if permit and permit[:2]==(threading.get_ident(),frame):
            self._transition_permit=None
            if time.monotonic()>=permit[2]:
                raise ReadOnly('Transition expired at the actual send boundary')
            self.guard.check(frame[5])
            return self._port.send(mido.Message('sysex',data=frame[1:-1]))
        return super().send(message)


@dataclass(frozen=True)
class TransitionReview:
    edit: TransitionEdit
    baseline: str
    expires: float

    def preview(self):
        state=json.loads(self.baseline)['state']
        if self.edit.kind=='scene':
            family,before,control='PRESET',self.edit.scene,'Scene'
        else:
            family=next(f for f in BYPASS_FAMILIES if measured.FIXTURES[f].effect_id==self.edit.effect_id)
            before=next(b['bypassed'] for b in state['status'] if b['effect_id']==self.edit.effect_id)
            control='Bypass'
        return dict(preset=self.edit.preset,scene=self.edit.scene,family=family,
            transition=self.edit.kind,channel=None if self.edit.kind=='scene' else 'A',
            control=control,before=before,after=self.edit.value,stored=False,
            warning='SEND includes muted verification scene recalls. Other scene assignments and all settings must remain unchanged. No Store or automatic Undo.')


class CurrentSoundWriter(SettingsWriter):
    """The scalar safety logic is inherited once, not copied per family."""
    @staticmethod
    def _output(port,chassis):
        return _CurrentOutput(port,chassis)

    def _bypass_get(self,effect_id):
        if type(effect_id) is not int or effect_id not in BYPASS_IDS:
            raise ReadOnly('Only the five measured bypass fixtures')
        def parse(data):
            if (len(data)==9 and protocol.valid_reply(data) and data[4]==10
                    and decode14(*data[5:7])==effect_id and data[7] in (0,1)):
                return bool(data[7])
            return None
        return self._request(10,[*encode14(effect_id),127],parse)

    def _transition_context(self,edit):
        self._identity()
        state=self.capture().data()
        if state['preset'][0]!=edit.preset or state['scene']!=edit.scene:
            raise ReadOnly('Current preset or source scene changed')
        if edit.kind=='bypass':
            family=next(f for f in BYPASS_FAMILIES if measured.FIXTURES[f].effect_id==edit.effect_id)
            fixture=measured.FIXTURES[family]
            blocks=[b for b in state['status'] if b['effect_id']==edit.effect_id]
            words=state['bulk'].get(str(edit.effect_id))
            if (len(blocks)!=1 or blocks[0]['channel']!=0 or blocks[0]['channels_supported']!=4
                    or words is None or len(words)!=fixture.words
                    or any(words[p]!=v for p,v in fixture.required_words)
                    or any(m[8]==edit.effect_id for m in state['modifiers'])):
                raise ReadOnly('Existing measured bypass fixture and no modifier owner required')
            if self._bypass_get(edit.effect_id) is not blocks[0]['bypassed']:
                raise ReadOnly('Strict bypass query and independent status disagree')
            if blocks[0]['bypassed'] and edit.value is False:
                # In particular, do not enable an existing delay with feedback
                # outside the measured bound merely because bypass is known.
                for (fam,pid),row in measured.PARAMS.items():
                    if fam!=family:
                        continue
                    shown=self._display(SettingEdit(edit.preset,family,pid,row.dmin))
                    if (type(shown) not in (int,float) or not row.dmin<=shown<=row.dmax
                            or abs(row.from_word(words[row.word])-shown)>row.tolerance):
                        raise ReadOnly('Adjust the existing effect into its measured bounds while bypassed before enabling it')
        if self.capture().data()!=state:
            raise ReadOnly('Complete current state changed during preparation')
        return state

    def review_transition(self,edit):
        if type(edit) is not TransitionEdit:
            raise ValueError('An explicit measured transition required')
        with self._lock:
            self._review=None
            before=self._transition_context(edit)
            self._review=TransitionReview(edit,json.dumps({'state':before},sort_keys=True),time.monotonic()+120)
            return self._review

    def _recall_checked(self,number,current,expires):
        if time.monotonic()>=expires:
            raise ReadOnly('Transition verification deadline expired')
        self._identity()
        if self.capture().data()!=current:
            raise ReadOnly('Current sound changed before a verification recall')
        if current['scene']==number:
            return current
        recall=TransitionEdit(current['preset'][0],current['scene'],'scene',number)
        self._transition_started=True
        with self.outp._transition_once(recall,expires):
            self._send(recall.frame())
        for _ in range(4):
            time.sleep(.15)
            after=self.capture().data()
            try:
                recalled(current,after,number)
            except ValueError:
                continue
            return after
        raise SettingsReadbackError('Scene recall did not settle with full preservation; no SET retry')

    def _maps_checked(self,initial,expires):
        current,maps=initial,[]
        for number in range(1,9):
            current=self._recall_checked(number,current,expires)
            maps.append(dict(scene=number,status=deepcopy(current['status'])))
        current=self._recall_checked(initial['scene'],current,expires)
        if current!=initial:
            raise SettingsReadbackError('Verification survey did not return the exact original scene')
        return maps

    def apply_transition(self,review,*,external_audio_muted=False):
        if external_audio_muted is not True:
            raise ReadOnly('External mute is required before verification scene recalls')
        with self._lock:
            if type(review) is not TransitionReview or self._review is not review or time.monotonic()>=review.expires:
                raise ReadOnly('Review is stale, foreign, consumed or expired')
            self._review=None
            edit=review.edit
            before=self._transition_context(edit)
            if json.dumps({'state':before},sort_keys=True)!=review.baseline:
                raise ReadOnly('Complete state differs from the reviewed original')
            old=(edit.scene if edit.kind=='scene' else next(b['bypassed'] for b in before['status'] if b['effect_id']==edit.effect_id))
            if old==edit.value:
                return dict(verified=True,sent=False,stored=False,scene_maps_checked=False)
            self._transition_started=False
            success=False
            try:
                maps=self._maps_checked(before,review.expires)
                expected=deepcopy(before)
                wanted_maps=deepcopy(maps)
                if edit.kind=='scene':
                    after=self._recall_checked(edit.value,before,review.expires)
                    expected['scene']=edit.value
                    expected['status']=deepcopy(maps[edit.value-1]['status'])
                else:
                    self._transition_started=True
                    with self.outp._transition_once(edit,review.expires):
                        self._send(edit.frame())
                    next(b for b in expected['status'] if b['effect_id']==edit.effect_id)['bypassed']=edit.value
                    next(b for b in wanted_maps[edit.scene-1]['status'] if b['effect_id']==edit.effect_id)['bypassed']=edit.value
                    after=None
                    for _ in range(4):
                        time.sleep(.15)
                        after=self._transition_context(edit)
                        if after==expected:
                            break
                    if after!=expected:
                        raise SettingsReadbackError('Bypass did not settle with preservation; no SET retry')
                if after!=expected or self._maps_checked(after,review.expires)!=wanted_maps:
                    raise SettingsReadbackError('An unrelated setting or scene assignment changed')
                if self.capture().data()!=expected:
                    raise SettingsReadbackError('Final complete state differs')
                success=True
                return dict(verified=True,sent=True,stored=False,scene_maps_checked=True)
            except (ReadOnly,ValueError,OSError,RuntimeError) as error:
                if self._transition_started:
                    raise SettingsReadbackError('Transition may have happened. Inspect, no retry or automatic restore.') from error
                raise
            finally:
                if not success and self._transition_started:
                    self._uncertain=True
