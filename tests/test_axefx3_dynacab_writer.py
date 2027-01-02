"""Synthetic transport tests. Real editor/native acceptance is recorded separately."""
from copy import deepcopy
from dataclasses import replace
import math
import struct
import threading
import time

import mido
import pytest

from fm9.device import ReadOnly
from fm9 import protocol as shared
from devices.axefx3 import protocol as protocol
from devices.axefx3 import dynacab_map as mapping, settings_writer as scalar
from devices.axefx3.dynacab_map import DynaCabEdit
from devices.axefx3.dynacab_writer import DynaCabWriter
from devices.axefx3.dynacab_intent import (
    CatalogContext, CatalogStatus, DynaCabIntent, assess_intent,
)
from tests.test_axefx3_settings_writer import SettingsPorts


class DynaPorts(SettingsPorts):
    def __init__(self):
        super().__init__()
        self.cells.append((0,9,62,False,2))
        self.status[62]=[0,False]
        channel=[0]*106
        channel[31]=1;channel[93]=32767;channel[97]=13107
        self.words[62]=channel*4

    def send(self,message):
        f=message.bytes()
        if f[5:8]==[1,9,0] and f[8:10]==[62,0]:
            self.writes.append(f)
            if self.behavior=='raise':raise OSError('Unknown native result')
            if self.behavior=='ignore':return
            pid=f[10]|f[11]<<7
            scalar_value=struct.unpack('<f',sum(b<<(7*i) for i,b in enumerate(f[12:17])).to_bytes(4,'little'))[0]
            if pid not in (31,85,89,93,97):raise AssertionError('Unexpected setting')
            self.words[62][pid]=round(scalar_value) if pid in (31,85,89) else round(scalar_value*65534)
            if self.behavior=='other_channel':self.words[62][106+pid]+=1
            if self.behavior=='other_param':self.words[62][28]+=1
            if self.behavior=='other_block':self.words[58][1]+=1
            if self.behavior=='system':self.words[200][0]-=1
            if self.behavior=='modifier':self.words[34][24]-=1
            if self.behavior=='channel':self.status[62][0]=1
            if self.behavior=='bypass':self.status[62][1]=True
            return
        if f[5:8]==[1,16,0] and f[8:10]==[62,0]:
            self.sent.append(f);pid=f[10]|f[11]<<7;word=self.words[62][pid]
            if pid==31:text=('Legacy','Dyna-Cab')[word]
            elif pid==85:text=mapping.CABINETS[word]  # Protocol corpus tests verify the roster separately.
            elif pid==89:text=('Condenser','Ribbon','Dynamic 1','Dynamic 2')[word]
            elif pid==93:
                text='Cap' if word==0 else 'Edge' if word==65534 else f'{word/65534*10:.2f}'
            elif pid==97:text=f'{word/65534*24:.2f} cm'
            else:raise AssertionError('Unexpected display')
            if self.behavior=='wrong_display':text='unknown'
            if self.behavior=='units':text+=' Hz'
            raw=(text+'\0').encode('ascii').ljust(28,b'\0')
            if self.behavior=='no_nul':raw=b'x'*28
            bits=''.join(f'{b:08b}' for b in raw)
            data=[int(bits[i:i+7],2) for i in range(0,224,7)]
            padding=[0]*5
            if self.behavior=='padding':padding[0]=1
            self.queue.append(mido.Message('sysex',data=protocol.envelope(1,
                [16,0,62,0,pid,0,*([0]*7),32,0,*data,*padding])[1:-1]))
            return
        return super().send(message)


def test_recorded_inventory_consumes_the_pure_contract_without_authorizing_writes():
    catalog = mapping.measured_catalog()
    assert catalog.context == CatalogContext('axe-fx-iii', 'mk2', mapping.FIRMWARE)
    assert tuple(entry.name for entry in catalog.cabinets) == mapping.CABINETS
    assert len(catalog.cabinets) == 58
    assert all(entry.microphones == mapping.MICROPHONES for entry in catalog.cabinets)
    assert mapping.CACHE_SHA256 in catalog.provenance
    intent = DynaCabIntent('4x12 1960B T75', 'Dynamic 1')
    result = assess_intent(intent, catalog.context, catalog)
    assert result.catalog_status is CatalogStatus.MATCHED
    assert not result.can_execute and result.pending_qualification
    other_chassis = CatalogContext('axe-fx-iii', 'mk1', mapping.FIRMWARE)
    assert assess_intent(intent, other_chassis, catalog).catalog_status is CatalogStatus.CONTEXT_MISMATCH
    other_firmware = CatalogContext('axe-fx-iii', 'mk2', 'unqualified-next-firmware')
    assert assess_intent(intent, other_firmware, catalog).catalog_status is CatalogStatus.CONTEXT_MISMATCH


@pytest.fixture
def device(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr(scalar.time,'sleep',lambda _:None)
    ports=DynaPorts();dev=DynaCabWriter((ports.inp,ports.outp))
    try:yield dev,ports
    finally:dev.close()


@pytest.mark.parametrize('control,value',[('mode',0),('cabinet',1),('microphone',3),('position',2.5),('distance',12)])
def test_shared_engine_writes_one_exact_control_and_preserves_everything_else(device,control,value):
    dev,ports=device
    before=dev.capture().data()
    edit=DynaCabEdit(323,control,value);review=dev.review_setting(edit)
    assert review.preview()['source']=='dynacab' and not ports.writes
    assert dev.apply_setting(review,external_audio_muted=True)==dict(verified=True,sent=True,stored=False)
    after=dev.capture().data()
    after['bulk']['62'][edit.row.word]=before['bulk']['62'][edit.row.word]
    assert after==before and ports.writes==[edit.frame()]
    assert not dev.capabilities().verifies_writes and not dev.capabilities().stores_presets
    with pytest.raises(ReadOnly):dev.apply_setting(review,external_audio_muted=True)


@pytest.mark.parametrize('control',['mode','cabinet','microphone','position','distance'])
def test_literal_zero_keeps_captured09_not_generic82(device,control):
    dev,ports=device
    edit=DynaCabEdit(323,control,0)
    ports.words[62][edit.row.word]=1 if edit.row.labels else 32767
    review=dev.review_setting(edit)
    assert dev.apply_setting(review,external_audio_muted=True)['sent']
    assert ports.writes[0][6]==9 and ports.writes[0][12:17]==[0]*5
    assert ports.words[62][edit.row.word]==0


@pytest.mark.parametrize('fault',['mode','channel','layout','modifier','identity','target',
                                'system','wrong_display','units','padding','no_nul'])
def test_changed_preflight_refuses_without_a_set(device,fault):
    dev,ports=device;review=dev.review_setting(DynaCabEdit(323,'position',7.5))
    if fault=='mode':ports.words[62][31]=0
    elif fault=='channel':ports.status[62][0]=1
    elif fault=='layout':ports.words[62].pop()
    elif fault=='modifier':ports.words[3][8:10]=[62,93]
    elif fault=='identity':ports.identity=tuple(protocol.envelope(8,[33,2])[1:-1])
    elif fault=='target':ports.preset=324
    elif fault=='system':ports.words[200][0]-=1
    else:ports.behavior=fault
    with pytest.raises((ReadOnly,ValueError)):dev.apply_setting(review,external_audio_muted=True)
    assert not ports.writes


@pytest.mark.parametrize('fault',['raise','ignore','other_channel','other_param','other_block',
                                'system','modifier','channel','bypass'])
def test_uncertain_write_latches_and_never_retries_or_restores(device,fault):
    dev,ports=device;review=dev.review_setting(DynaCabEdit(323,'distance',12))
    ports.behavior=fault
    with pytest.raises(scalar.SettingsReadbackError):dev.apply_setting(review,external_audio_muted=True)
    assert dev._uncertain and len(ports.writes)==1
    with pytest.raises(ReadOnly):dev.review_setting(DynaCabEdit(323,'distance',6))


def test_default_scalar_boundary_never_gains_dynacab_rights(device):
    dev,ports=device;edit=DynaCabEdit(323,'position',7.5)
    old=scalar._SettingsOutput(ports.outp,'mk2')
    with pytest.raises(ReadOnly):
        with old._once(edit,time.monotonic()+10):pass
    with pytest.raises(ReadOnly):old.send(mido.Message('sysex',data=edit.frame()[1:-1]))
    old_edit=scalar.SettingEdit(323,'FUZZ',2,3)
    with pytest.raises(ReadOnly):
        with dev.outp._once(old_edit,time.monotonic()+10):pass
    assert not ports.writes


def test_once_only_cross_thread_and_expiring_boundary(device,monkeypatch):
    dev,ports=device;edit=DynaCabEdit(323,'microphone',1)
    message=mido.Message('sysex',data=edit.frame()[1:-1])
    with pytest.raises(ReadOnly):dev.outp.send(message)
    denied=[]
    with dev.outp._once(edit,time.monotonic()+10):
        def foreign():
            try:dev.outp.send(message)
            except ReadOnly:denied.append(True)
        thread=threading.Thread(target=foreign);thread.start();thread.join()
        dev.outp.send(message)
        with pytest.raises(ReadOnly):dev.outp.send(message)
    assert denied==[True] and len(ports.writes)==1
    expires=time.monotonic()+10
    with dev.outp._once(edit,expires):
        monkeypatch.setattr(scalar.time,'monotonic',lambda:expires+1)
        with pytest.raises(ReadOnly):dev.outp.send(message)
    assert len(ports.writes)==1


def test_owned_review_consent_and_noop(device):
    dev,ports=device;old=dev.review_setting(DynaCabEdit(323,'position',7.5))
    latest=dev.review_setting(DynaCabEdit(323,'position',5))
    for bad in (old,replace(latest),None):
        with pytest.raises(ReadOnly):dev.apply_setting(bad,external_audio_muted=True)
    for consent in (False,1,None):
        with pytest.raises(ReadOnly):dev.apply_setting(latest,external_audio_muted=consent)
    assert not dev.apply_setting(latest,external_audio_muted=True)['sent'] and not ports.writes


@pytest.mark.parametrize('ordinal',range(58))
def test_names_and_native_ids_are_not_editor_display_numbers(ordinal):
    name=mapping.CABINETS[ordinal]
    assert mapping.cabinet_ordinal(name.swapcase())==ordinal
    frame=DynaCabEdit(329,'cabinet',ordinal).frame()
    assert frame[8:12]==[62,0,85,0]
    assert frame[12:17]==list(shared.encode_f32_septets(ordinal))
    assert protocol.valid_reply(frame[1:-1])
    assert sorted(mapping.DISPLAY_NUMBERS)==list(range(1,59))
    with pytest.raises(ValueError):mapping.cabinet_ordinal(str(mapping.DISPLAY_NUMBERS[ordinal]))


@pytest.mark.parametrize('control,value',[
    ('mode',2),('mode',True),('mode',1.),('cabinet',58),('microphone',4),
    ('microphone','Ribbon'),('position',-1),('position',10.01),('position',.001),
    ('distance',24.01),('distance',True),('distance',math.inf),('position',math.nan),
    ('level',-6),('bank',0),('slot',1),('position','5')])
def test_unqualified_controls_units_and_values_refuse(control,value):
    with pytest.raises(ValueError):DynaCabEdit(329,control,value)


@pytest.mark.parametrize('eid,word',[(62,86),(62,90),(63,85),(62,28),(62,31.0),(True,31)])
def test_other_slots_blocks_levels_and_reads_remain_closed(eid,word):
    with pytest.raises(ValueError):mapping.display_query(eid,word)


@pytest.mark.parametrize('chassis',['mk1','turbo','unknown'])
def test_other_chassis_never_opens_midi(chassis,monkeypatch):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No MIDI'))
    with pytest.raises(ReadOnly):DynaCabWriter(chassis=chassis)
