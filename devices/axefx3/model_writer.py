"""Measured Amp reset on the shared current-sound owner, not app registration.

Scalar/scene/bypass safety is inherited. A model reset has its own declared
channel-wide consequence and exact final output permit. Never a scalar row.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import json
import math
import re
import threading
import time

import mido

from fm9.device import ReadOnly
from fm9.protocol import encode14, encode_f32_septets
from . import amp_catalog, protocol
from .current_writer import CurrentSoundWriter, _CurrentOutput
from .settings_writer import SettingsReadbackError


# Only these selectors have the isolated native reset proof from fork PR3.
MODELS = ((0, '59 Bassguy Bright'), (14, 'Brit 800 2204 High'))
# A measured model reset replaces the142-word channel A slice, except these
# retained Level and stored-bypass words. Other channels are never masked.
AMP_CHANNEL_WORDS = 142
PRESERVED_RESET_WORDS = (21,28)
LEVEL_QUERY = tuple(protocol.envelope(1, [16, 0, 58, 0, 21, 0]))


@dataclass(frozen=True)
class ModelEdit:
    preset: int
    scene: int
    name: str

    def __post_init__(self):
        if type(self.preset) is not int or self.preset not in range(1024):
            raise ValueError('Pin the current MK2 preset0..1023')
        if type(self.scene) is not int or self.scene not in range(1,9):
            raise ValueError('Pin the current scene1..8')
        if type(self.name) is not str or self.name not in dict(MODELS).values():
            raise ValueError('Only the two independently measured Amp reset choices')
        if amp_catalog.ordinal(amp_catalog.FIRMWARE,self.name)!=self.ordinal:
            raise ValueError('Exact catalog name/ordinal differs')

    @property
    def ordinal(self):
        return next(i for i,name in MODELS if name==self.name)

    def frame(self):
        return protocol.envelope(1,[9,0,*encode14(58),0,0,
            *encode_f32_septets(self.ordinal),0,0,0,0])


class _ModelOutput(_CurrentOutput):
    def __init__(self,port,chassis):
        super().__init__(port,chassis)
        self._model_permit=None

    @contextmanager
    def _once(self,edit,expires):
        if self._model_permit is not None:
            raise ReadOnly('Scalar and model permits cannot overlap')
        with super()._once(edit,expires):
            yield

    @contextmanager
    def _transition_once(self,edit,expires):
        if self._model_permit is not None:
            raise ReadOnly('Transition and model permits cannot overlap')
        with super()._transition_once(edit,expires):
            yield

    @contextmanager
    def _model_once(self,edit,expires):
        if (type(edit) is not ModelEdit or self._model_permit is not None
                or self._permit is not None or self._transition_permit is not None
                or type(expires) not in (int,float) or not math.isfinite(expires)
                or time.monotonic()>=expires):
            raise ReadOnly('One exact unexpired model permit requires an idle boundary')
        checked=ModelEdit(edit.preset,edit.scene,edit.name)
        self._model_permit=(threading.get_ident(),tuple(checked.frame()),expires)
        try:
            yield
        finally:
            self._model_permit=None

    def send(self,message):
        frame=tuple(message.bytes()) if message.type=='sysex' else ()
        if frame==LEVEL_QUERY:
            self.guard.check(1)
            return self._port.send(mido.Message('sysex',data=frame[1:-1]))
        permit=self._model_permit
        if permit and permit[:2]==(threading.get_ident(),frame):
            self._model_permit=None
            if time.monotonic()>=permit[2]:
                raise ReadOnly('Model review expired at the actual send boundary')
            self.guard.check(1)
            return self._port.send(mido.Message('sysex',data=frame[1:-1]))
        return super().send(message)


@dataclass(frozen=True)
class ModelReview:
    edit: ModelEdit
    baseline: str
    expires: float

    def preview(self):
        state=json.loads(self.baseline)['state']
        return dict(preset=self.edit.preset,scene=self.edit.scene,family='DISTORT',
            instance=1,channel='A',control='Model',model_reset=True,
            before=dict(MODELS)[state['bulk']['58'][0]],after=self.edit.name,
            shared_channel=True,leaves_bypassed=True,stored=False,
            warning='This replaces Amp A voicing in every scene sharing A. '
                'The amp stays bypassed; SEND includes muted verification recalls. '
                'No automatic voicing, engage, Undo or Store.')


class ModelCurrentWriter(CurrentSoundWriter):
    """One connection; no copied family scalar or transition implementation."""
    @staticmethod
    def _output(port,chassis):
        return _ModelOutput(port,chassis)

    def _model_level(self):
        def parse(data):
            if (len(data)!=58 or data[5:11]!=list(LEVEL_QUERY[6:12])
                    or data[18:20]!=[32,0] or data[52:-1]!=[0]*5):
                return None
            bits=''.join(f'{b:07b}' for b in data[20:52])
            raw=bytes(int(bits[i:i+8],2) for i in range(0,224,8))
            if b'\0' not in raw:
                return None
            text=raw.split(b'\0',1)[0].decode('ascii',errors='strict').strip()
            match=re.fullmatch(r'(-?\d{1,2}(?:\.\d{1,3})?) dB',text)
            return float(match[1]) if match else None
        return self._request(1,list(LEVEL_QUERY[6:-2]),parse)

    def _model_observe(self,edit):
        return self._model_context(edit,sources=dict(MODELS),require_bypassed=True)

    def _model_context(self,edit,*,sources,require_bypassed):
        """Shared fresh read only; subclasses do not gain any output permit."""
        self._identity()
        state=self.capture().data()
        blocks=[b for b in state['status'] if b['effect_id']==58]
        words=state['bulk'].get('58')
        if (state['preset'][0]!=edit.preset or state['scene']!=edit.scene
                or len(blocks)!=1 or blocks[0]['channel']!=0
                or blocks[0]['channels_supported']!=4
                or (require_bypassed and blocks[0]['bypassed'] is not True)
                or words is None or len(words)!=568 or words[0] not in sources
                or any(m[8]==58 for m in state['modifiers'])):
            raise ReadOnly('Existing quiet bypassed Amp1/A, measured source model and no Amp modifier required')
        level=self._model_level()
        if (type(level) not in (int,float) or not math.isfinite(level)
                or not -60<=level<=-12 or abs(words[21]/65534*100-80-level)>.051):
            raise ReadOnly('Independent Amp Level must agree in the measured -60..-12 dB range')
        if self.capture().data()!=state:
            raise ReadOnly('Current sound changed during model preparation')
        self._identity()
        return dict(state=state,level=level)

    def review_model(self,edit):
        if type(edit) is not ModelEdit:
            raise ValueError('An exact ModelEdit is required')
        with self._lock:
            self._review=None
            before=self._model_observe(edit)
            self._review=ModelReview(edit,json.dumps(before,sort_keys=True),time.monotonic()+120)
            return self._review

    def apply_model(self,review,*,external_audio_muted=False,acknowledge_channel_reset=False):
        if external_audio_muted is not True or acknowledge_channel_reset is not True:
            raise ReadOnly('Explicit external mute and shared Amp A reset acknowledgement required')
        with self._lock:
            self._verified_model_state=None
            if type(review) is not ModelReview or self._review is not review or time.monotonic()>=review.expires:
                raise ReadOnly('Model review is foreign, stale, expired or consumed')
            self._review=None
            before=self._model_observe(review.edit)
            if json.dumps(before,sort_keys=True)!=review.baseline:
                raise ReadOnly('Complete sound differs from the reviewed original')
            if before['state']['bulk']['58'][0]==review.edit.ordinal:
                return dict(verified=True,sent=False,stored=False,scene_maps_checked=False)
            self._transition_started=False
            success=False
            try:
                maps=self._maps_checked(before['state'],review.expires)
                self._transition_started=True
                with self.outp._model_once(review.edit,review.expires):
                    self._send(review.edit.frame())
                after=None
                for _ in range(4):
                    time.sleep(.15)
                    after=self._model_observe(review.edit)
                    unchanged=deepcopy(after)
                    words=after['state']['bulk']['58']
                    old=before['state']['bulk']['58']
                    unchanged['state']['bulk']['58'][:AMP_CHANNEL_WORDS]=old[:AMP_CHANNEL_WORDS]
                    if (words[0]==review.edit.ordinal and words[21]==old[21]
                            and words[28]==old[28] and unchanged==before):
                        break
                else:
                    raise SettingsReadbackError('Model/reset preservation did not settle')
                if self._maps_checked(after['state'],review.expires)!=maps:
                    raise SettingsReadbackError('An unrelated scene assignment changed')
                if self.capture().data()!=after['state']:
                    raise SettingsReadbackError('Final complete model state differs')
                self._verified_model_state=deepcopy(after['state'])
                success=True
                return dict(verified=True,sent=True,stored=False,scene_maps_checked=True)
            except (ReadOnly,ValueError,OSError,RuntimeError) as error:
                if self._transition_started:
                    raise SettingsReadbackError('Model or recall may have happened. Inspect, no retry or automatic restore.') from error
                raise
            finally:
                if not success and self._transition_started:
                    self._uncertain=True
