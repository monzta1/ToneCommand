"""Independent fake ports, not a native qualification of the new boundary."""
from copy import deepcopy
from dataclasses import replace
import time

import mido
import pytest

from devices.axefx3 import current_writer as w, protocol as p
from devices.axefx3.settings_writer import SettingEdit,SettingsReadbackError
from fm9.device import ReadOnly
from fm9.protocol import encode14
from tests.test_axefx3_settings_writer import SettingsPorts


class CurrentPorts(SettingsPorts):
    def __init__(self):
        super().__init__()
        self.scene=0
        self.words[70][2]=1307  # Independently measured320ms bulk anchor.
        self.words[70][4]=32767 # Zero feedback, not inherited50%-scale midpoint.
        self.words[66][1]=1115  # Independently measured1.8s anchor.
        self.maps={n:deepcopy(self.status) for n in range(8)}
        for n in range(1,8):
            for eid in self.maps[n]:
                self.maps[n][eid]=[n%4,bool((n+eid)%2)]
        for eid in range(3,35):
            self.words[eid][8:10]=[0,0]
        self.recalls,self.bypasses,self.fault=[],[],''

    def send(self,message):
        f=message.bytes()
        if f[5:8]==[1,36,0]:
            self.recalls.append(f)
            if self.fault=='recall_raise':
                raise OSError('Unknown recall transmission')
            if self.fault!='recall_ignore':
                self.scene=f[12]
            if self.fault=='recall_bulk':
                self.words[206][-1]-=1
            if self.fault=='recall_modifier':
                self.words[34][-1]-=1
            return
        if f[5]==10 and f[8] in (0,1):
            self.bypasses.append(f)
            eid=f[6]|f[7]<<7
            if self.fault=='bypass_raise':
                raise OSError('Unknown bypass transmission')
            if self.fault!='bypass_ignore':
                self.maps[self.scene][eid][1]=bool(f[8])
            if self.fault=='other_scene':
                self.maps[(self.scene+1)%8][eid][1]=not self.maps[(self.scene+1)%8][eid][1]
            if self.fault=='other_word':
                self.words[200][-1]-=1
            return
        return super().send(message)

    def answer(self,f):
        self.status=self.maps[self.scene]
        if f[5]==10 and f[8]==127:
            eid=f[6]|f[7]<<7
            value=int(self.status[eid][1])
            if self.fault=='wrong_query':
                value=1-value
            return [p.envelope(10,[*encode14(eid),value])[1:-1]]
        return super().answer(f)


@pytest.fixture
def device(monkeypatch,axefx3_observation_clock):
    # Immediate fake replies measure packet time, not Windows scheduling.
    # The native writer/review/permit clocks and negative expiry cases stay real.
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr(w.time,'sleep',lambda _:None)
    ports=CurrentPorts()
    dev=w.CurrentSoundWriter((ports.inp,ports.outp))
    yield dev,ports
    dev.close()


def test_current_fake_clock_is_reader_only(device,axefx3_observation_clock):
    from devices.axefx3 import live_observation
    assert live_observation.time is axefx3_observation_clock
    assert w.time is time and live_observation.time is not w.time
    assert time.monotonic()>axefx3_observation_clock.monotonic()


@pytest.mark.parametrize('eid',w.BYPASS_IDS)
def test_review_does_not_recall_and_send_preserves_all_other_maps(device,eid):
    dev,ports=device
    original=dev.capture().data()
    maps=deepcopy(ports.maps)
    before=ports.maps[0][eid][1]
    review=dev.review_transition(w.TransitionEdit(323,1,'bypass',not before,eid))
    assert not ports.recalls and not ports.bypasses and not ports.writes
    result=dev.apply_transition(review,external_audio_muted=True)
    assert result==dict(verified=True,sent=True,stored=False,scene_maps_checked=True)
    assert len(ports.bypasses)==1 and ports.scene==0
    assert all(ports.maps[n]==maps[n] for n in range(1,8))
    restore=dev.review_transition(w.TransitionEdit(323,1,'bypass',before,eid))
    dev.apply_transition(restore,external_audio_muted=True)
    assert ports.maps==maps and dev.capture().data()==original
    assert len(ports.bypasses)==2 and not ports.writes


def test_scene_recall_and_explicit_restore_keep_all_maps_and_words(device):
    dev,ports=device
    original=dev.capture().data()
    maps=deepcopy(ports.maps)
    review=dev.review_transition(w.TransitionEdit(323,1,'scene',2))
    assert not ports.recalls
    dev.apply_transition(review,external_audio_muted=True)
    assert ports.scene==1 and ports.maps==maps and not ports.bypasses
    restore=dev.review_transition(w.TransitionEdit(323,2,'scene',1))
    dev.apply_transition(restore,external_audio_muted=True)
    assert dev.capture().data()==original and ports.maps==maps


@pytest.mark.parametrize('edit',[w.TransitionEdit(323,1,'scene',1),w.TransitionEdit(323,1,'bypass',True,46)])
def test_noop_does_not_even_survey_scenes(device,edit):
    dev,ports=device
    result=dev.apply_transition(dev.review_transition(edit),external_audio_muted=True)
    assert result==dict(verified=True,sent=False,stored=False,scene_maps_checked=False)
    assert not ports.recalls and not ports.bypasses


@pytest.mark.parametrize('fault',['recall_raise','recall_ignore','recall_bulk','recall_modifier',
    'bypass_raise','bypass_ignore','other_scene','other_word'])
def test_unknown_transition_latches_without_retry_or_automatic_restore(device,fault):
    dev,ports=device
    review=dev.review_transition(w.TransitionEdit(323,1,'bypass',False,46))
    ports.fault=fault
    with pytest.raises(SettingsReadbackError):
        dev.apply_transition(review,external_audio_muted=True)
    assert dev._uncertain and len(ports.bypasses)<=1
    if fault.startswith('recall_'):
        assert len(ports.recalls)==1 and not ports.bypasses
    count=len(ports.recalls)
    with pytest.raises(ReadOnly):
        dev.apply_transition(review,external_audio_muted=True)
    assert len(ports.recalls)==count and len(ports.bypasses)<=1


def test_mute_and_expiry_and_exact_review_required_before_mutation(device):
    dev,ports=device
    review=dev.review_transition(w.TransitionEdit(323,1,'scene',2))
    for mute in (False,None,1,'yes'):
        with pytest.raises(ReadOnly):
            dev.apply_transition(review,external_audio_muted=mute)
    with pytest.raises(ReadOnly):
        dev.apply_transition(replace(review,expires=time.monotonic()-1),external_audio_muted=True)
    assert not ports.recalls
    ports.words[206][1]-=1
    with pytest.raises(ReadOnly):
        dev.apply_transition(review,external_audio_muted=True)
    assert not ports.recalls and not dev._uncertain


@pytest.mark.parametrize('kind,value,eid',[('bypass',1,46),('bypass',False,58),('bypass',False,True),
    ('scene',True,None),('scene',1.,None),('scene',0,None),('scene',9,None),('scene',2,46),('store',2,None)])
def test_bad_transition_is_refused_without_io(kind,value,eid):
    with pytest.raises(ValueError):
        w.TransitionEdit(323,1,kind,value,eid)


def test_scalar_and_transition_permits_are_separate_one_use_and_exact(device):
    dev,ports=device
    edit=w.TransitionEdit(323,1,'bypass',False,46)
    expiry=time.monotonic()+10
    message=mido.Message('sysex',data=edit.frame()[1:-1])
    with pytest.raises(ReadOnly):
        dev.outp.send(message)
    with dev.outp._transition_once(edit,expiry):
        with pytest.raises(ReadOnly):
            with dev.outp._once(SettingEdit(323,'DISTORT',11,5.5),expiry):
                pytest.fail('Overlapping permit')
        dev.outp.send(message)
        with pytest.raises(ReadOnly):
            dev.outp.send(message)
    assert len(ports.bypasses)==1
    dev._transition_started=False
    assert not dev.capabilities().stores_presets


@pytest.mark.parametrize('fault',['wrong_query','modifier','model','channel'])
def test_unqualified_bypass_context_declines_before_any_scene_mutation(device,fault):
    dev,ports=device
    if fault=='wrong_query': ports.fault=fault
    if fault=='modifier': ports.words[3][8:10]=[46,0]
    if fault=='model': ports.words[46][6]=1
    if fault=='channel': ports.maps[0][46][0]=1
    with pytest.raises(ReadOnly):
        dev.review_transition(w.TransitionEdit(323,1,'bypass',False,46))
    assert not ports.recalls and not ports.bypasses


def test_inherited_scalar_still_writes_only_the_declared_setting(device):
    dev,ports=device
    before=dev.capture().data()
    edit=SettingEdit(323,'DISTORT',11,5.5)
    dev.apply_setting(dev.review_setting(edit),external_audio_muted=True)
    after=dev.capture().data()
    expected=deepcopy(before)
    expected['bulk']['58'][1]=after['bulk']['58'][1]
    assert after==expected and len(ports.writes)==1 and not ports.recalls and not ports.bypasses


def test_literal_transition_frames_do_not_enable_generic_navigation():
    assert w.TransitionEdit(329,1,'bypass',False,118).frame()==[240,0,1,116,16,10,118,0,0,105,247]
    assert w.TransitionEdit(329,1,'scene',2).frame()==[240,0,1,116,16,1,36,0,0,0,1,0,1,0,0,0,0,0,0,0,0,48,247]


@pytest.mark.parametrize('expires',[0,True,float('nan'),float('inf'),'10'])
def test_bad_transition_expiry_refused_before_any_output(device,expires):
    dev,ports=device
    with pytest.raises(ReadOnly):
        with dev.outp._transition_once(w.TransitionEdit(323,1,'scene',2),expires):
            pytest.fail('Expired permit was armed')
    assert not ports.recalls and not ports.bypasses


def test_direct_unmeasured_mutations_and_realtime_messages_stay_refused(device):
    dev,ports=device
    frames=[p.envelope(10,[58,0,0]),p.envelope(11,[46,0,1]),
        p.envelope(1,[50,0,*([0]*13)]),p.envelope(119,[0]),p.envelope(125,[])]
    for frame in frames:
        with pytest.raises((ReadOnly,ValueError)):
            dev.outp.send(mido.Message('sysex',data=frame[1:-1]))
    for kind in ('program_change','control_change','note_on','clock'):
        with pytest.raises(ReadOnly):
            dev.outp.send(mido.Message(kind))
    assert not ports.recalls and not ports.bypasses and not ports.writes


def test_expiry_is_checked_again_after_permit_is_armed(device,monkeypatch):
    dev,ports=device
    edit=w.TransitionEdit(323,1,'bypass',False,46)
    expiry=time.monotonic()+10
    with dev.outp._transition_once(edit,expiry):
        with monkeypatch.context() as patch:
            patch.setattr(w.time,'monotonic',lambda:expiry)
            with pytest.raises(ReadOnly):
                dev.outp.send(mido.Message('sysex',data=edit.frame()[1:-1]))
    assert not ports.bypasses


def test_transition_permit_cannot_cross_threads(device):
    import threading
    dev,ports=device
    edit=w.TransitionEdit(323,1,'scene',2)
    errors=[]
    def foreign():
        try:
            dev.outp.send(mido.Message('sysex',data=edit.frame()[1:-1]))
        except ReadOnly:
            errors.append('refused')
    with dev.outp._transition_once(edit,time.monotonic()+10):
        thread=threading.Thread(target=foreign)
        thread.start();thread.join()
    assert errors==['refused'] and not ports.recalls


@pytest.mark.parametrize('eid,pid,word',[(70,4,58981),(70,2,32767),(66,1,32767),(78,10,50000)])
def test_enable_refuses_existing_unbounded_feedback_time_or_mix_before_recalls(device,eid,pid,word):
    dev,ports=device
    ports.words[eid][pid]=word
    with pytest.raises(ReadOnly,match='measured bounds'):
        dev.review_transition(w.TransitionEdit(323,1,'bypass',False,eid))
    assert not ports.recalls and not ports.bypasses
