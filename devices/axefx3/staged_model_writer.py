"""Explicit active-Amp preparation on the shared owner, not app activation.

Bypass is not mute. External monitoring must remain muted. No level staging,
automatic engage, Store or permission for an unmeasured destination model.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import json
import math
import threading
import time

import mido

from fm9.device import ReadOnly
from . import protocol,amp_catalog
from .model_writer import (ModelCurrentWriter,ModelEdit,ModelReview,MODELS,_ModelOutput,
    AMP_CHANNEL_WORDS,PRESERVED_RESET_WORDS)
from .settings_writer import SettingsReadbackError


SOURCES=(*MODELS,(4,'Double Verb Vibrato'))
AMP_BYPASS=tuple(protocol.envelope(10,[58,0,1]))


class _StagedOutput(_ModelOutput):
    def __init__(self,port,chassis):
        super().__init__(port,chassis)
        self._stage_permit=None

    def _idle_stage(self):
        if self._stage_permit is not None:
            raise ReadOnly('Amp staging cannot overlap another permit')

    @contextmanager
    def _once(self,edit,expires):
        self._idle_stage()
        with super()._once(edit,expires): yield

    @contextmanager
    def _transition_once(self,edit,expires):
        self._idle_stage()
        with super()._transition_once(edit,expires): yield

    @contextmanager
    def _model_once(self,edit,expires):
        self._idle_stage()
        with super()._model_once(edit,expires): yield

    @contextmanager
    def _stage_once(self,edit,expires):
        if (type(edit) is not ModelEdit or self._stage_permit is not None
                or any(p is not None for p in (self._permit,self._transition_permit,self._model_permit))
                or type(expires) not in (int,float) or not math.isfinite(expires)
                or time.monotonic()>=expires):
            raise ReadOnly('One exact expired-free Amp bypass stage requires an idle boundary')
        ModelEdit(edit.preset,edit.scene,edit.name)
        self._stage_permit=(threading.get_ident(),AMP_BYPASS,expires)
        try: yield
        finally: self._stage_permit=None

    def send(self,message):
        frame=tuple(message.bytes()) if message.type=='sysex' else ()
        permit=self._stage_permit
        if permit and permit[:2]==(threading.get_ident(),frame):
            self._stage_permit=None
            if time.monotonic()>=permit[2]:
                raise ReadOnly('Amp stage expired at the actual send boundary')
            self.guard.check(10)
            return self._port.send(mido.Message('sysex',data=frame[1:-1]))
        return super().send(message)


@dataclass(frozen=True)
class StagedReview:
    edit: ModelEdit
    baseline: str
    expires: float

    def preview(self):
        state=json.loads(self.baseline)['state']
        active=not next(b['bypassed'] for b in state['status'] if b['effect_id']==58)
        return dict(preset=self.edit.preset,scene=self.edit.scene,family='DISTORT',
            instance=1,channel='A',control='Model',model_reset=True,
            amp_bypass_staging=active and state['bulk']['58'][0]!=self.edit.ordinal,
            before=dict(SOURCES)[state['bulk']['58'][0]],after=self.edit.name,
            shared_channel=True,leaves_bypassed=active is False or state['bulk']['58'][0]!=self.edit.ordinal,
            stored=False,warning='A changed model replaces shared Amp A voicing. '
                'SEND first bypasses an active amp in this scene and leaves it bypassed. '
                'An already matching model leaves its bypass unchanged. '
                'Bypass is not mute; confirmed external mute is required for verification recalls. '
                'No level write, automatic engage, Undo or Store.')


class StagedModelWriter(ModelCurrentWriter):
    @staticmethod
    def _output(port,chassis):
        return _StagedOutput(port,chassis)

    def _model_observe(self,edit):
        for ordinal,name in SOURCES:
            if amp_catalog.ordinal(amp_catalog.FIRMWARE,name)!=ordinal:
                raise ReadOnly('Source metadata differs; no guessed model identity')
        return self._model_context(edit,sources=dict(SOURCES),require_bypassed=False)

    def review_model(self,edit):
        if type(edit) is not ModelEdit: raise ValueError('One exact ModelEdit required')
        with self._lock:
            self._review=None
            before=self._model_observe(edit)
            self._review=StagedReview(edit,json.dumps(before,sort_keys=True),time.monotonic()+180)
            return self._review

    def apply_model(self,review,*,external_audio_muted=False,acknowledge_channel_reset=False):
        if external_audio_muted is not True or acknowledge_channel_reset is not True:
            raise ReadOnly('Explicit external mute and shared Amp A reset acknowledgement required')
        with self._lock:
            if type(review) is not StagedReview or self._review is not review or time.monotonic()>=review.expires:
                raise ReadOnly('Staged model review is foreign, stale, expired or consumed')
            self._review=None
            before=self._model_observe(review.edit)
            if json.dumps(before,sort_keys=True)!=review.baseline:
                raise ReadOnly('Complete current state changed since Review')
            if before['state']['bulk']['58'][0]==review.edit.ordinal:
                return dict(verified=True,sent=False,stored=False,scene_maps_checked=False,amp_staged=False)
            self._transition_started=False
            success=False
            started=False
            try:
                initial=before['state']
                active=not next(b['bypassed'] for b in initial['status'] if b['effect_id']==58)
                maps=self._maps_checked(initial,review.expires) if active else None
                expected=deepcopy(initial)
                if active:
                    started=True
                    next(b for b in expected['status'] if b['effect_id']==58)['bypassed']=True
                    self._transition_started=True
                    with self.outp._stage_once(review.edit,review.expires): self._send(AMP_BYPASS)
                    for _ in range(4):
                        time.sleep(.15)
                        staged=self._model_observe(review.edit)
                        if staged['state']==expected: break
                    else: raise SettingsReadbackError('Amp bypass stage not verified; no retry')
                    staged_maps=deepcopy(maps)
                    next(b for b in staged_maps[review.edit.scene-1]['status'] if b['effect_id']==58)['bypassed']=True
                    if self._maps_checked(expected,review.expires)!=staged_maps:
                        raise SettingsReadbackError('An unrelated scene changed during bypass; model not sent')
                # The inherited model/reset writer takes a new observation,
                # exact permit and before/after survey; it never re-engages.
                inner=ModelCurrentWriter.review_model(self,review.edit)
                if json.loads(inner.baseline)['state']!=expected:
                    raise ReadOnly('Current sound changed between the explicit stage and model preparation')
                if inner.expires>review.expires:
                    inner=ModelReview(inner.edit,inner.baseline,review.expires)
                    self._review=inner  # Shorten only; never extend the player's original authority.
                result=ModelCurrentWriter.apply_model(self,inner,external_audio_muted=True,
                    acknowledge_channel_reset=True)
                if active:
                    final=self.capture().data()
                    masked=deepcopy(final)
                    masked['bulk']['58'][:AMP_CHANNEL_WORDS]=expected['bulk']['58'][:AMP_CHANNEL_WORDS]
                    if (masked!=expected or final['bulk']['58'][0]!=review.edit.ordinal
                            or any(final['bulk']['58'][p]!=expected['bulk']['58'][p] for p in PRESERVED_RESET_WORDS)
                            or final!=self._verified_model_state):
                        raise SettingsReadbackError('Final complete state differs outside the declared model reset')
                    next(b for b in maps[review.edit.scene-1]['status'] if b['effect_id']==58)['bypassed']=True
                    if self._maps_checked(final,review.expires)!=maps:
                        raise SettingsReadbackError('An unrelated scene changed during staging')
                success=True
                return dict(result,amp_staged=active)
            except (ReadOnly,ValueError,OSError,RuntimeError) as error:
                if started or self._transition_started:
                    raise SettingsReadbackError('Staging/model or recall may have happened. Inspect, no retry or automatic restore.') from error
                raise
            finally:
                if not success and (started or self._transition_started): self._uncertain=True
