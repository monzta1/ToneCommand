"""Independent fake traffic, not native hardware acceptance of the refactor."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import struct
import threading
import time

import mido
import pytest

from devices.axefx3 import protocol as p
from devices.axefx3 import settings_map as mapping, settings_writer as w
from devices.axefx3.adapter import ReadOnlyOutput
from fm9.device import ReadOnly
from fm9 import protocol as shared
from fm9.safety import BrickGuardRefusal
from tests.axefx3_3302_identity import RELEASE3302
from tests.test_axefx3_live_observation import ObservationPorts


# Independent observed layouts, not derived from the production table.
LAYOUTS = {58:(142,{0:0},False),118:(44,{0:8},True),78:(32,{0:3},True),
    90:(36,{0:0},False),70:(89,{0:0,1:0,9:0},True),66:(71,{0:0},True),
    46:(37,{12:0,6:0,16:0},True),50:(20,{15:4},True)}
RANGES = {58:{1:(0,10,10,''),3:(0,10,10,'')},
    118:{1:(0,10,10,''),2:(0,10,10,''),4:(0,100,100,' %')},
    78:{4:(0,100,100,' %'),10:(0,100,100,' %')},
    90:{5:(0,10,10,''),11:(0,100,100,' %')},
    70:{2:(1,16000,1000,' ms'),4:(-100,100,100,' %'),17:(0,100,100,' %')},
    66:{1:(.1,100,1,' s'),13:(0,100,100,' %')},
    46:{0:(-60,20,1,' dB'),11:(0,100,100,' %')},
    50:{i:(-12,12,1,'') for i in range(10)}}


class SettingsPorts(ObservationPorts):
    def __init__(self):
        super().__init__()
        self.identity = RELEASE3302
        self.cells = [(0,i,eid,False,0 if i==0 else 2) for i,eid in enumerate(LAYOUTS)]
        self.cells.append((0,8,206,False,2))
        self.status = {eid:[0,bypassed] for eid,(_,_,bypassed) in LAYOUTS.items()}
        for eid,(stride,required,_) in LAYOUTS.items():
            channel = [32767]*stride
            for pid,value in required.items(): channel[pid] = value
            self.words[eid] = channel * 4
        self.words[58][1] = self.words[58][3] = 32767
        self.words[70][4] = 36044
        self.writes, self.behavior = [], 'apply'

    def send(self, message):
        f = message.bytes()
        if f[5] == 1 and f[6:8] in ([9,0],[82,0]):
            self.writes.append(f)
            if self.behavior == 'raise': raise OSError('Unknown transport result')
            if self.behavior == 'ignore': return
            eid,pid = f[8] | f[9]<<7,f[10] | f[11]<<7
            low,high,divisor,_ = RANGES[eid][pid]
            scalar = struct.unpack('<f',sum(b<<(7*i) for i,b in enumerate(f[12:17])).to_bytes(4,'little'))[0]
            value = low + scalar*(high-low) if f[6] == 82 else scalar*divisor
            self.words[eid][pid] = round((value-low)/(high-low)*65534)
            if self.behavior == 'other_channel': self.words[eid][LAYOUTS[eid][0]+pid] += 1
            if self.behavior == 'other_param': self.words[eid][-1] += 1
            if self.behavior == 'system': self.words[200][0] -= 1
            if self.behavior == 'other_block': self.words[206][0] -= 1
            if self.behavior == 'modifier': self.words[34][24] -= 1
            if self.behavior == 'channel': self.status[eid][0] = 1
            if self.behavior == 'bypass': self.status[eid][1] = not self.status[eid][1]
            return
        if f[5:8] == [1,16,0]:
            self.sent.append(f)
            eid,pid = f[8] | f[9]<<7,f[10] | f[11]<<7
            if (eid,pid) == (70,9):
                text = 'NONE' if self.words[70][9] == 0 else '1/4'
            else:
                low,high,_,suffix = RANGES[eid][pid]
                value = low + self.words[eid][pid]/65534*(high-low)
                if self.behavior == 'wrong_display': value += 1
                text = f'{value:.0f} ms' if (eid,pid)==(70,2) else f'{value:.2f}'+suffix
            if self.behavior == 'units': text += ' Hz'
            raw = (text+'\0Retained').encode().ljust(28,b'\0')
            if self.behavior == 'no_nul': raw = b'7'*28
            bits = ''.join(f'{b:08b}' for b in raw)
            data = [int(bits[i:i+7],2) for i in range(0,224,7)]
            padding = [0]*5
            if self.behavior == 'padding': padding[-1] = 1
            self.queue.append(mido.Message('sysex',data=p.envelope(1,
                [16,0,eid,0,pid,0,*([0]*7),len(data),0,*data,*padding])[1:-1]))
            return
        return super().send(message)

    def answer(self, f):
        if f[5] == 19:
            values = [v for eid,(channel,bypass) in self.status.items()
                for v in (eid,0,64+2*channel+int(bypass))]
            return [p.envelope(19,[*values,78,1,64,72,1,16,73,1,16])[1:-1]]
        return super().answer(f)


@pytest.fixture
def device(monkeypatch):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr(w.time,'sleep',lambda _:None)
    ports = SettingsPorts()
    dev = w.SettingsWriter((ports.inp,ports.outp))
    yield dev,ports
    dev.close()


@pytest.mark.parametrize('key',list(mapping.PARAMS))
def test_every_setting_writes_once_and_preserves_every_other_word(device,key):
    dev,ports = device
    row = mapping.PARAMS[key]
    value = 5.5 if key[0]=='DISTORT' else row.dmin
    original = dev.capture().data()
    edit = w.SettingEdit(323,*key,value)
    review = dev.review_setting(edit)
    assert review.preview()['shared_channel'] and not ports.writes
    assert dev.apply_setting(review,external_audio_muted=True) == dict(verified=True,sent=True,stored=False)
    assert len(ports.writes) == 1
    assert ports.writes[0] == edit.frame()
    after = dev.capture().data()
    after['bulk'][str(edit.fixture.effect_id)][row.word] = original['bulk'][str(edit.fixture.effect_id)][row.word]
    assert after == original
    assert not dev.capabilities().verifies_writes and not dev.capabilities().stores_presets
    with pytest.raises(ReadOnly): dev.apply_setting(review,external_audio_muted=True)


@pytest.mark.parametrize('key,value,scalar',[
    (('COMP',0),0,.75),(('GEQ',0),0,.5),(('DELAY',14),0,.5),
    (('CHORUS',10),0,0),(('DELAY',0),0,0), (('FUZZ',1),0,0)])
def test_true_zero_uses_the_measured_signed_encoding(device,key,value,scalar):
    dev,ports = device
    if key == ('GEQ',0): ports.words[50][0] = 50000
    edit = w.SettingEdit(323,*key,value)
    review = dev.review_setting(edit)
    dev.apply_setting(review,external_audio_muted=True)
    assert ports.writes[0][6] == 82
    assert ports.writes[0][12:17] == list(shared.encode_f32_septets(scalar))


@pytest.mark.parametrize('fault',['model','layout','channel','bypass','modifier','identity','target',
    'system','units','wrong_display','padding','no_nul'])
def test_changed_preflight_refuses_without_set(device,fault):
    dev,ports = device
    review = dev.review_setting(w.SettingEdit(323,'FUZZ',2,3))
    if fault=='model': ports.words[118][0] = 0
    elif fault=='layout': ports.words[118].pop()
    elif fault=='channel': ports.status[118][0] = 1
    elif fault=='bypass': ports.status[118][1] = False
    elif fault=='modifier': ports.words[3][8:10] = [118,2]
    elif fault=='identity': ports.identity = tuple(p.envelope(8,[33,2])[1:-1])
    elif fault=='target': ports.preset = 324
    elif fault=='system': ports.words[200][0] -= 1
    else: ports.behavior = fault
    with pytest.raises((ReadOnly,ValueError)): dev.apply_setting(review,external_audio_muted=True)
    assert not ports.writes


@pytest.mark.parametrize('fault',['raise','ignore','other_channel','other_param','system','other_block','modifier','channel','bypass'])
def test_uncertainty_never_retries_or_restores(device,fault):
    dev,ports = device
    review = dev.review_setting(w.SettingEdit(323,'FUZZ',2,3))
    ports.behavior = fault
    with pytest.raises(w.SettingsReadbackError): dev.apply_setting(review,external_audio_muted=True)
    assert dev._uncertain and len(ports.writes) == 1
    with pytest.raises(ReadOnly): dev.review_setting(w.SettingEdit(323,'FUZZ',2,4))


def test_dependency_and_modifier_preflights(device):
    dev,ports = device
    for eid,pid,key in [(70,9,('DELAY',12)),(46,6,('COMP',0)),(46,16,('COMP',0))]:
        ports.words[eid][pid] = 1
        with pytest.raises(ReadOnly): dev.review_setting(w.SettingEdit(323,*key,10 if eid==70 else -30))
        ports.words[eid][pid] = 0
        ports.words[3][8:10] = [eid,pid]
        with pytest.raises(ReadOnly): dev.review_setting(w.SettingEdit(323,*key,10 if eid==70 else -30))
        ports.words[3][8:10] = [78,77]
    assert not ports.writes


def test_matching_noop_and_maximum_amp_delta(device):
    dev,ports = device
    with pytest.raises(ReadOnly): dev.review_setting(w.SettingEdit(323,'DISTORT',11,8))
    review = dev.review_setting(w.SettingEdit(323,'DISTORT',11,5))
    assert not dev.apply_setting(review,external_audio_muted=True)['sent']
    assert not ports.writes


def test_review_identity_expiry_replacement_and_consent(device,monkeypatch):
    dev,ports = device
    first = dev.review_setting(w.SettingEdit(323,'FUZZ',2,3))
    latest = dev.review_setting(w.SettingEdit(323,'FUZZ',2,4))
    for bad in (first,replace(latest),None):
        with pytest.raises(ReadOnly): dev.apply_setting(bad,external_audio_muted=True)
    for consent in (False,1,None):
        with pytest.raises(ReadOnly): dev.apply_setting(latest,external_audio_muted=consent)
    monkeypatch.setattr(w.time,'monotonic',lambda:latest.expires+1)
    with pytest.raises(ReadOnly): dev.apply_setting(latest,external_audio_muted=True)
    assert not ports.writes


def test_output_boundary_cross_thread_once_and_expiry(device,monkeypatch):
    dev,ports = device
    edit = w.SettingEdit(323,'FUZZ',2,3)
    message = mido.Message('sysex',data=edit.frame()[1:-1])
    for out in (dev.outp,ReadOnlyOutput(ports.outp,'mk2')):
        with pytest.raises((ReadOnly,BrickGuardRefusal)): out.send(message)
    for eid,pid in [(70,0),(46,12),(50,15),(58,0),(118,0)]:
        with pytest.raises(ReadOnly): dev.outp.send(mido.Message('sysex',data=p.envelope(1,[16,0,eid,0,pid,0])[1:-1]))
    denied = []
    with dev.outp._once(edit,time.monotonic()+10):
        def foreign():
            try: dev.outp.send(message)
            except ReadOnly: denied.append(True)
        t = threading.Thread(target=foreign); t.start(); t.join()
        dev.outp.send(message)
        with pytest.raises(ReadOnly): dev.outp.send(message)
    assert denied == [True] and len(ports.writes)==1
    deadline = time.monotonic()+10
    with dev.outp._once(edit,deadline):
        monkeypatch.setattr(w.time,'monotonic',lambda:deadline+1)
        with pytest.raises(ReadOnly): dev.outp.send(message)
    assert len(ports.writes)==1


def test_audited_uncertainty_handler():
    data = json.loads((Path(__file__).resolve().parents[1]/'tests/data/broad_except_audit.json').read_text(encoding='utf-8'))
    assert any(r.get('function')=='SettingsWriter.apply_setting' for r in data['component_blocks'])


@pytest.mark.parametrize('chassis',['mk1','unknown','turbo'])
def test_unqualified_chassis_never_opens_midi(chassis,monkeypatch):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No MIDI'))
    with pytest.raises(ReadOnly): w.SettingsWriter(chassis=chassis)
