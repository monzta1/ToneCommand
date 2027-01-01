"""Independent fake reset traffic; not native/editor acceptance."""
from copy import deepcopy
from dataclasses import replace
import struct
import threading
import time

import mido
import pytest

from devices.axefx3 import model_writer as w, protocol as p
from devices.axefx3.current_writer import TransitionEdit
from devices.axefx3.settings_writer import SettingEdit,SettingsReadbackError
from fm9.device import ReadOnly
from fm9.safety import BrickGuardRefusal
from tests.test_axefx3_current_writer import CurrentPorts


class ModelPorts(CurrentPorts):
    def __init__(self):
        super().__init__()
        self.maps[0][58]=[0,True]
        self.words[58][21]=round(.68*65534)
        self.words[58][28]=1
        self.model_sets=[]
        self.model_fault=''

    def send(self,message):
        f=message.bytes()
        if f[5:12]==[1,9,0,58,0,0,0]:
            self.model_sets.append(f)
            if self.model_fault=='raise':
                raise OSError('Unknown model transmission')
            if self.model_fault=='ignore':
                return
            ordinal=struct.unpack('<f',sum(b<<(7*i) for i,b in enumerate(f[12:17])).to_bytes(4,'little'))[0]
            assert ordinal in (0,14)
            self.words[58][0]=int(ordinal)
            self.words[58][1:5]=[1234,5678,8765,4321]
            if self.model_fault=='wrong_model': self.words[58][0]=0
            if self.model_fault=='other_channel': self.words[58][142]+=1
            if self.model_fault=='opaque': self.words[206][0]-=1
            if self.model_fault=='system': self.words[201][0]-=1
            if self.model_fault=='modifier': self.words[34][-1]-=1
            if self.model_fault=='level': self.words[58][21]-=1
            if self.model_fault=='bypass_word': self.words[58][28]=0
            if self.model_fault=='engage': self.maps[0][58][1]=False
            if self.model_fault=='other_scene': self.maps[3][78][1]=not self.maps[3][78][1]
            if self.model_fault=='identity': self.identity=tuple(p.envelope(8,[33,2])[1:-1])
            return
        if f[5:12]==[1,16,0,58,0,21,0]:
            self.sent.append(f)
            text=f'{self.words[58][21]/65534*100-80:.2f} dB'
            if self.model_fault=='bad_display': text='BAD'
            if self.model_fault=='units': text=text.replace('dB','Hz')
            raw=(text+'\0').encode().ljust(28,b'\0')
            if self.model_fault=='no_nul': raw=b'7'*28
            bits=''.join(f'{b:08b}' for b in raw)
            data=[int(bits[i:i+7],2) for i in range(0,224,7)]
            tail=[0]*5
            if self.model_fault=='padding': tail[0]=1
            self.queue.append(mido.Message('sysex',data=p.envelope(1,
                [16,0,58,0,21,0,*([0]*7),len(data),0,*data,*tail])[1:-1]))
            return
        return super().send(message)


@pytest.fixture
def device(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr(w.time,'sleep',lambda _:None)
    ports=ModelPorts()
    dev=w.ModelCurrentWriter((ports.inp,ports.outp))
    yield dev,ports
    dev.close()


def edit(name='Brit 800 2204 High'):
    return w.ModelEdit(323,1,name)


def test_review_reads_only_reset_keeps_all_unrelated_state_and_maps(device):
    dev,ports=device
    before=dev.capture().data()
    maps=deepcopy(ports.maps)
    review=dev.review_model(edit())
    assert review.preview()['model_reset'] and review.preview()['leaves_bypassed']
    assert review.preview()['before']=='59 Bassguy Bright'
    assert not ports.model_sets and not ports.recalls and not ports.writes
    result=dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert result==dict(verified=True,sent=True,stored=False,scene_maps_checked=True)
    assert len(ports.model_sets)==1 and len(ports.recalls)==16
    assert ports.model_sets[0][6:17]==[9,0,58,0,0,0,0,0,0,11,4]
    assert ports.maps==maps and ports.scene==0
    after=dev.capture().data()
    assert after['bulk']['58'][0]==14 and after['bulk']['58'][1:5]!=before['bulk']['58'][1:5]
    after['bulk']['58'][:142]=before['bulk']['58'][:142]
    assert after==before
    assert not dev.capabilities().stores_presets
    with pytest.raises(ReadOnly): dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert len(ports.model_sets)==1


def test_model_zero_is_discrete_selector_and_matching_choice_never_surveys(device):
    dev,ports=device
    before=dev.capture().data()
    result=dev.apply_model(dev.review_model(edit('59 Bassguy Bright')),
        external_audio_muted=True,acknowledge_channel_reset=True)
    assert not result['sent'] and not result['scene_maps_checked']
    assert not ports.model_sets and not ports.recalls and dev.capture().data()==before
    ports.words[58][0]=14
    dev.apply_model(dev.review_model(edit('59 Bassguy Bright')),
        external_audio_muted=True,acknowledge_channel_reset=True)
    assert ports.words[58][0]==0 and ports.model_sets[0][6:17]==[9,0,58,0,0,0,0,0,0,0,0]


@pytest.mark.parametrize('fault',['active','channel','short','unknown_model','modifier',
    'loud','bad_display','units','no_nul','padding','wrong_scene','wrong_preset','wrong_identity'])
def test_unqualified_context_never_stages_or_surveys(device,fault):
    dev,ports=device
    if fault=='active': ports.maps[0][58][1]=False
    elif fault=='channel': ports.maps[0][58][0]=1
    elif fault=='short': ports.words[58].pop()
    elif fault=='unknown_model': ports.words[58][0]=4
    elif fault=='modifier': ports.words[3][8:10]=[58,99]
    elif fault=='loud': ports.words[58][21]=round(.8*65534)
    elif fault=='wrong_scene': ports.scene=1
    elif fault=='wrong_preset': ports.preset=324
    elif fault=='wrong_identity': ports.identity=tuple(p.envelope(8,[33,2])[1:-1])
    else: ports.model_fault=fault
    with pytest.raises((ReadOnly,ValueError)): dev.review_model(edit())
    assert not ports.model_sets and not ports.recalls and not ports.writes


@pytest.mark.parametrize('fault',['raise','ignore','wrong_model','other_channel','opaque','system',
    'modifier','level','bypass_word','engage','other_scene','identity'])
def test_unknown_model_outcome_latches_without_retry_or_rollback(device,fault):
    dev,ports=device
    review=dev.review_model(edit())
    ports.model_fault=fault
    with pytest.raises(SettingsReadbackError):
        dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert dev._uncertain and len(ports.model_sets)==1
    count=len(ports.recalls)
    with pytest.raises(ReadOnly): dev.review_model(edit('59 Bassguy Bright'))
    assert len(ports.model_sets)==1 and len(ports.recalls)==count


@pytest.mark.parametrize('fault',['recall_raise','recall_ignore','recall_bulk','recall_modifier'])
def test_prewrite_survey_uncertainty_also_latches_without_a_model_set(device,fault):
    dev,ports=device
    review=dev.review_model(edit())
    ports.fault=fault
    with pytest.raises(SettingsReadbackError):
        dev.apply_model(review,external_audio_muted=True,acknowledge_channel_reset=True)
    assert dev._uncertain and len(ports.recalls)==1 and not ports.model_sets


@pytest.mark.parametrize('mute,reset',[(False,False),(True,False),(False,True),(1,True),(True,1)])
def test_reset_and_mute_consents_are_distinct_exact_booleans(device,mute,reset):
    dev,ports=device
    review=dev.review_model(edit())
    with pytest.raises(ReadOnly):
        dev.apply_model(review,external_audio_muted=mute,acknowledge_channel_reset=reset)
    assert not ports.model_sets and not ports.recalls


def test_stale_review_and_complete_baseline_race_refuse_before_mutation(device,monkeypatch):
    dev,ports=device
    old=dev.review_model(edit())
    fresh=dev.review_model(edit())
    for bad in (old,replace(fresh),None):
        with pytest.raises(ReadOnly): dev.apply_model(bad,external_audio_muted=True,acknowledge_channel_reset=True)
    ports.words[201][0]-=1
    with pytest.raises(ReadOnly): dev.apply_model(fresh,external_audio_muted=True,acknowledge_channel_reset=True)
    newer=dev.review_model(edit())
    monkeypatch.setattr(w.time,'monotonic',lambda:newer.expires)
    with pytest.raises(ReadOnly): dev.apply_model(newer,external_audio_muted=True,acknowledge_channel_reset=True)
    assert not ports.recalls and not ports.model_sets and not dev._uncertain


@pytest.mark.parametrize('preset,scene,name',[(True,1,'59 Bassguy Bright'),(1024,1,'59 Bassguy Bright'),
    (323,True,'59 Bassguy Bright'),(323,1.,'59 Bassguy Bright'),(323,9,'59 Bassguy Bright'),
    (323,1,'NAM'),(323,1,'Double Verb Vibrato'),(323,1,'brit 800 2204 high'),(323,1,14)])
def test_no_catalog_or_numeric_coercion_grants_model_authority(preset,scene,name):
    with pytest.raises(ValueError): w.ModelEdit(preset,scene,name)


@pytest.mark.parametrize('expires',[0,True,float('nan'),float('inf'),'10'])
def test_expiry_type_is_exact_and_finite(device,expires):
    dev,ports=device
    with pytest.raises(ReadOnly):
        with dev.outp._model_once(edit(),expires): pytest.fail('Bad permit accepted')
    assert not ports.model_sets


def test_permits_are_exact_one_shot_thread_bound_and_mutually_exclusive(device,monkeypatch):
    dev,ports=device
    expiry=time.monotonic()+10
    msg=mido.Message('sysex',data=edit().frame()[1:-1])
    with pytest.raises(ReadOnly): dev.outp.send(msg)
    scalar=SettingEdit(323,'DISTORT',11,5.5)
    transition=TransitionEdit(323,1,'scene',2)
    errors=[]
    def foreign():
        try: dev.outp.send(msg)
        except ReadOnly: errors.append(True)
    with dev.outp._model_once(edit(),expiry):
        for permit in (dev.outp._once(scalar,expiry),dev.outp._transition_once(transition,expiry)):
            with pytest.raises(ReadOnly):
                with permit: pytest.fail('Overlapping permit')
        thread=threading.Thread(target=foreign);thread.start();thread.join()
        with pytest.raises(ReadOnly): dev.outp.send(mido.Message('sysex',data=edit('59 Bassguy Bright').frame()[1:-1]))
        dev.outp.send(msg)
        with pytest.raises(ReadOnly): dev.outp.send(msg)
    assert errors==[True] and len(ports.model_sets)==1
    for permit in (dev.outp._once(scalar,expiry),dev.outp._transition_once(transition,expiry)):
        with permit:
            with pytest.raises(ReadOnly):
                with dev.outp._model_once(edit(),expiry): pytest.fail('Overlapping model permit')
    with dev.outp._model_once(edit(),expiry):
        monkeypatch.setattr(w.time,'monotonic',lambda:expiry)
        with pytest.raises(ReadOnly): dev.outp.send(msg)
    assert len(ports.model_sets)==1


def test_inherited_scalar_and_bypass_work_without_adding_generic_write_rights(device):
    dev,ports=device
    dev.apply_setting(dev.review_setting(SettingEdit(323,'DISTORT',11,5.5)),external_audio_muted=True)
    dev.apply_transition(dev.review_transition(TransitionEdit(323,1,'bypass',False,46)),external_audio_muted=True)
    assert len(ports.writes)==1 and len(ports.bypasses)==1 and not ports.model_sets
    frames=[p.envelope(119,[0]),p.envelope(125,[]),p.envelope(1,[50,0,*([0]*13)])]
    for f in frames:
        with pytest.raises((ReadOnly,BrickGuardRefusal)):
            dev.outp.send(mido.Message('sysex',data=f[1:-1]))
    with pytest.raises(ReadOnly): dev.outp.send(mido.Message('program_change',program=0))


@pytest.mark.parametrize('chassis',['mk1','turbo','unknown'])
def test_unqualified_chassis_refuses_before_midi_open(chassis,monkeypatch):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No ports'))
    with pytest.raises(ReadOnly): w.ModelCurrentWriter(chassis=chassis)
