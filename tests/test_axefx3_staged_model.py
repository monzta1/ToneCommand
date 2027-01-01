"""Independent fake active-stage traffic; no hardware acceptance inferred."""
from copy import deepcopy
from dataclasses import replace
import threading
import time

import mido
import pytest

from devices.axefx3 import staged_model_writer as w,protocol
from devices.axefx3.model_writer import ModelEdit,ModelCurrentWriter
from devices.axefx3.settings_writer import SettingEdit,SettingsReadbackError
from devices.axefx3.current_writer import TransitionEdit
from fm9.device import ReadOnly
from tests.test_axefx3_model_writer import ModelPorts


class StagedPorts(ModelPorts):
    def __init__(self):
        super().__init__()
        self.words[58][0]=4
        self.maps[0][58][1]=False
        self.stages=[]
        self.stage_fault=''
    def send(self,message):
        f=message.bytes()
        if f[5:9]==[10,58,0,1]:
            self.stages.append(f)
            if self.stage_fault=='raise': raise OSError('Unknown stage transmission')
            if self.stage_fault=='ignore': return
            self.maps[0][58][1]=True
            if self.stage_fault=='word': self.words[201][0]-=1
            if self.stage_fault=='level': self.words[58][21]-=1
            if self.stage_fault=='stored_bypass': self.words[58][28]=1-self.words[58][28]
            if self.stage_fault=='other_scene': self.maps[3][58][1]=not self.maps[3][58][1]
            return
        return super().send(message)


@pytest.fixture
def device(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr(w.time,'sleep',lambda _:None)
    ports=StagedPorts()
    dev=w.StagedModelWriter((ports.inp,ports.outp))
    yield dev,ports
    dev.close()


def edit(): return ModelEdit(323,1,'Brit 800 2204 High')


def test_active_stage_only_during_send_and_preserves_every_other_map_word(device):
    dev,ports=device
    before=dev.capture().data()
    maps=deepcopy(ports.maps)
    review=dev.review_model(edit())
    assert review.preview()['amp_bypass_staging'] and review.preview()['before']=='Double Verb Vibrato'
    assert not ports.stages and not ports.model_sets and not ports.recalls
    result=dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert result['verified'] and result['amp_staged'] and not result['stored']
    assert len(ports.stages)==len(ports.model_sets)==1 and len(ports.recalls)==40
    assert ports.stages[0]==[240,0,1,116,16,10,58,0,1,36,247]
    expected=deepcopy(before)
    next(b for b in expected['status'] if b['effect_id']==58)['bypassed']=True
    after=dev.capture().data()
    after['bulk']['58'][:142]=before['bulk']['58'][:142]
    assert after==expected and ports.maps[0][58][1] is True
    assert all(ports.maps[n]==maps[n] for n in range(1,8))
    assert not ports.writes and not ports.bypasses
    with pytest.raises(ReadOnly): dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)


def test_already_bypassed_model_path_has_no_stage_and_only_inherited_survey(device):
    dev,ports=device
    ports.maps[0][58][1]=True
    result=dev.apply_model(dev.review_model(edit()),external_audio_muted=True,acknowledge_channel_reset=True)
    assert not result['amp_staged'] and not ports.stages
    assert len(ports.model_sets)==1 and len(ports.recalls)==16


@pytest.mark.parametrize('bypassed',[False,True])
def test_matching_model_is_true_noop_including_active_bypass_state(device,bypassed):
    dev,ports=device
    ports.words[58][0]=14
    ports.maps[0][58][1]=bypassed
    before=dev.capture().data()
    result=dev.apply_model(dev.review_model(edit()),external_audio_muted=True,acknowledge_channel_reset=True)
    assert result['verified'] and not result['sent'] and not result['amp_staged']
    assert dev.capture().data()==before and not ports.stages and not ports.model_sets and not ports.recalls


@pytest.mark.parametrize('fault',['raise','ignore','word','level','stored_bypass','other_scene'])
def test_unknown_stage_or_unrelated_changes_latch_without_retry(device,fault):
    dev,ports=device
    review=dev.review_model(edit())
    ports.stage_fault=fault
    with pytest.raises(SettingsReadbackError):
        dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert dev._uncertain and len(ports.stages)==1
    assert not ports.model_sets
    with pytest.raises(ReadOnly): dev.review_model(edit())


@pytest.mark.parametrize('fault',['raise','ignore','other_channel','opaque','modifier','level','engage'])
def test_inherited_model_uncertainty_also_latches_whole_compound_change(device,fault):
    dev,ports=device
    review=dev.review_model(edit())
    ports.model_fault=fault
    with pytest.raises(SettingsReadbackError):
        dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert dev._uncertain and len(ports.stages)==len(ports.model_sets)==1


def test_change_between_stage_and_inner_review_cannot_authorize_new_baseline(device,monkeypatch):
    dev,ports=device
    review=dev.review_model(edit())
    original=ModelCurrentWriter.review_model
    def changed(self,edit):
        ports.words[201][0]-=1
        return original(self,edit)
    monkeypatch.setattr(ModelCurrentWriter,'review_model',changed)
    with pytest.raises(SettingsReadbackError):
        dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert dev._uncertain and len(ports.stages)==1 and not ports.model_sets


def test_inner_model_review_never_extends_original_stage_deadline(device,monkeypatch):
    dev,ports=device
    review=dev.review_model(edit())
    original=ModelCurrentWriter.review_model
    def near_deadline(self,edit):
        # Model preparation itself succeeds, but cannot create fresh 120s
        # write authority after the original staged review has expired.
        with monkeypatch.context() as patch:
            patch.setattr(w.time,'monotonic',lambda:review.expires-.01)
            inner=original(self,edit)
        monkeypatch.setattr(w.time,'monotonic',lambda:review.expires)
        return inner
    monkeypatch.setattr(ModelCurrentWriter,'review_model',near_deadline)
    with pytest.raises(SettingsReadbackError):
        dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert dev._uncertain and len(ports.stages)==1 and not ports.model_sets


def test_post_model_external_word_change_cannot_become_a_new_preservation_baseline(device,monkeypatch):
    dev,ports=device
    original=ModelCurrentWriter.apply_model
    def changed(self,review,**kwargs):
        result=original(self,review,**kwargs)
        ports.words[201][0]-=1
        return result
    monkeypatch.setattr(ModelCurrentWriter,'apply_model',changed)
    with pytest.raises(SettingsReadbackError):
        dev.apply_model(dev.review_model(edit()),external_audio_muted=True,acknowledge_channel_reset=True)
    assert dev._uncertain and len(ports.stages)==len(ports.model_sets)==1


@pytest.mark.parametrize('word',[1,11,140,141,142])
def test_named_channel_a_reset_mask_does_not_hide_late_non_reset_changes(device,monkeypatch,word):
    dev,ports=device
    assert w.AMP_CHANNEL_WORDS==142
    assert w.PRESERVED_RESET_WORDS==(21,28)
    original=ModelCurrentWriter.apply_model
    def changed(self,review,**kwargs):
        result=original(self,review,**kwargs)
        # A legitimate reset already passed the inner full-state check.
        # This subsequent edit is NOT part of that reset, even inside A.
        ports.words[58][word]^=1
        return result
    monkeypatch.setattr(ModelCurrentWriter,'apply_model',changed)
    with pytest.raises(SettingsReadbackError):
        dev.apply_model(dev.review_model(edit()),external_audio_muted=True,acknowledge_channel_reset=True)
    assert dev._uncertain and len(ports.stages)==len(ports.model_sets)==1
    with pytest.raises(ReadOnly): dev.review_model(edit())


@pytest.mark.parametrize('fault',['loud','modifier','source','scene','channel'])
def test_unqualified_context_never_stages(device,fault):
    dev,ports=device
    if fault=='loud': ports.words[58][21]=round(.8*65534)
    if fault=='modifier': ports.words[3][8:10]=[58,0]
    if fault=='source': ports.words[58][0]=300
    if fault=='scene': ports.scene=1
    if fault=='channel': ports.maps[0][58][0]=1
    with pytest.raises(ReadOnly): dev.review_model(edit())
    assert not ports.stages and not ports.recalls and not ports.model_sets


def test_consents_expiry_and_stale_state_refuse_before_output(device,monkeypatch):
    dev,ports=device
    review=dev.review_model(edit())
    for mute,reset in [(False,True),(True,False),(1,True),(True,1)]:
        with pytest.raises(ReadOnly):dev.apply_model(review,external_audio_muted=mute,acknowledge_channel_reset=reset)
    with pytest.raises(ReadOnly): dev.apply_model(replace(review),external_audio_muted=True,acknowledge_channel_reset=True)
    ports.words[201][0]-=1
    with pytest.raises(ReadOnly): dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    newer=dev.review_model(edit())
    monkeypatch.setattr(w.time,'monotonic',lambda:newer.expires)
    with pytest.raises(ReadOnly): dev.apply_model(newer,external_audio_muted=True,acknowledge_channel_reset=True)
    assert not ports.stages and not ports.recalls


def test_stage_boundary_exact_single_use_expiry_thread_and_no_overlap(device,monkeypatch):
    dev,ports=device
    expiry=time.monotonic()+10
    msg=mido.Message('sysex',data=w.AMP_BYPASS[1:-1])
    with pytest.raises(ReadOnly): dev.outp.send(msg)
    errors=[]
    def foreign():
        try: dev.outp.send(msg)
        except ReadOnly: errors.append(True)
    factories=(lambda:dev.outp._once(SettingEdit(323,'DISTORT',11,5.5),expiry),
        lambda:dev.outp._transition_once(TransitionEdit(323,1,'scene',2),expiry),
        lambda:dev.outp._model_once(edit(),expiry))
    with dev.outp._stage_once(edit(),expiry):
        thread=threading.Thread(target=foreign);thread.start();thread.join()
        for factory in factories:
            with pytest.raises(ReadOnly):
                with factory(): pytest.fail('Overlapping stage')
        with pytest.raises(ReadOnly): dev.outp.send(mido.Message('sysex',data=protocol.envelope(10,[58,0,0])[1:-1]))
        dev.outp.send(msg)
        with pytest.raises(ReadOnly):dev.outp.send(msg)
    for factory in factories:
        with factory():
            with pytest.raises(ReadOnly):
                with dev.outp._stage_once(edit(),expiry): pytest.fail('Overlapping permit')
    with dev.outp._stage_once(edit(),expiry):
        monkeypatch.setattr(w.time,'monotonic',lambda:expiry)
        with pytest.raises(ReadOnly):dev.outp.send(msg)
    assert errors==[True] and len(ports.stages)==1


def test_legacy_model_owner_does_not_inherit_active_or_source4_approval(device):
    _,ports=device
    legacy=ModelCurrentWriter((ports.inp,ports.outp))
    try:
        with pytest.raises(ReadOnly): legacy.review_model(edit())
        with pytest.raises(ReadOnly): legacy.outp.send(mido.Message('sysex',data=w.AMP_BYPASS[1:-1]))
    finally: legacy.close()
    assert not ports.stages and not ports.model_sets


@pytest.mark.parametrize('expiry',[True,0,'10',float('nan'),float('inf')])
def test_invalid_stage_expiry_never_arms(device,expiry):
    dev,ports=device
    with pytest.raises(ReadOnly):
        with dev.outp._stage_once(edit(),expiry): pytest.fail('Invalid expiry accepted')
    assert not ports.stages
