"""Literal passive traffic and preservation refusals, never native qualification."""
from unittest.mock import Mock
import mido
import pytest
from devices.axefx3 import modifier_observation as source,protocol as p
from fm9.device import ReadOnly
from tests.test_axefx3_live_observation import ObservationPorts
from tests.axefx3_3302_identity import RELEASE3302
from devices.axefx3.live_observation import ObservationOutput
from devices.axefx3.settings_writer import display_query as scalar_display


def reply(query,text):
    raw=(text+'\0').encode().ljust(28,b'\0')
    bits=''.join(f'{b:08b}' for b in raw)
    packed=[int(bits[i:i+7],2) for i in range(0,224,7)]
    return p.envelope(1,[*query[6:12],*[0]*7,32,0,*packed,*[0]*5])[1:-1]


@pytest.mark.parametrize('slot',[1,2,16,32])
@pytest.mark.parametrize('field',[0,10,17])
def test_only_literal_passive_modifier_queries(slot,field):
    query=source.display_query(slot,field)
    assert source.passive_query(query) and query[5:8]==[1,16,0]
    assert source.parse_display(reply(query,'External 1'),query)=='External 1'
    output=Mock();guard=source.ModifierOutput(output,'mk2')
    guard.send(mido.Message('sysex',data=query[1:-1]));assert output.send.call_count==1


@pytest.mark.parametrize(('slot','field'),[(0,0),(33,0),(True,0),(1,False),(1,1),(1,18),(1,16384)])
def test_wrong_slots_fields_and_bools_are_not_queries(slot,field):
    with pytest.raises(ValueError):source.display_query(slot,field)


@pytest.mark.parametrize('frame',[
    p.envelope(1,[58,0,94,0,5,0]+[0]*9),
    p.envelope(1,[9,0,3,0,0,0]+[0]*9),
    p.envelope(1,[82,0,3,0,0,0]+[0]*9),
    p.envelope(1,[16,0,58,0,0,0]),
    p.envelope(12,[0]),
])
def test_no_allocation_source_set_model_get_or_navigation_permit(frame):
    output=Mock();guard=source.ModifierOutput(output,'mk2')
    assert not source.passive_query(frame)
    with pytest.raises(ReadOnly):guard.send(mido.Message('sysex',data=frame[1:-1]))
    output.send.assert_not_called()


def test_original_outputs_and_scalar_display_admission_are_unchanged():
    output=Mock();guard=ObservationOutput(output,'mk2');query=source.display_query(1,0)
    with pytest.raises(ReadOnly):guard.send(mido.Message('sysex',data=query[1:-1]))
    with pytest.raises(ReadOnly):scalar_display(3,0)
    output.send.assert_not_called()


@pytest.mark.parametrize('data',[None,'not MIDI',[],[0]*100000])
def test_wrong_or_oversized_display_input_is_not_decoded(data):
    assert source.parse_display(data,source.display_query(1,0)) is None


@pytest.mark.parametrize('fault',['checksum','length','address','padding','missing_nul'])
def test_display_parser_refuses_unmeasured_or_damaged_replies(fault):
    query=source.display_query(1,0);data=reply(query,'External 1')
    if fault=='checksum':data[-1]^=1
    elif fault=='length':data=data[:-1]
    else:
        payload=data[5:-1]
        if fault=='address':payload[2]=4
        elif fault=='padding':payload[-1]=1
        else:payload[15:47]=[127]*32
        data=p.envelope(1,payload)[1:-1]
    assert source.parse_display(data,query) is None


class Ports(ObservationPorts):
    def __init__(self):
        super().__init__();self.identity=RELEASE3302;self.display_calls=[];self.behavior='normal'
        for eid in range(3,35):self.words[eid]=[0]*25
        self.words[3][0]=12;self.words[3][8:10]=[94,5];self.words[3][10]=6;self.words[3][17]=1
    def send(self,message):
        frame=message.bytes()
        if source.passive_query(frame):
            self.display_calls.append(frame)
            eid=frame[8]|frame[9]<<7;field=frame[10]|frame[11]<<7
            value=self.words[eid][field]
            text={0:{0:'NONE',12:'External 1'},10:{0:'OFF',6:'FAST POS'},17:{0:'ALL',1:'CHAN A'}}[field][value]
            if self.behavior=='missing':return
            self.queue.append(mido.Message('sysex',data=reply(frame,text)))
            if self.behavior=='changed':self.words[34][24]=1
            return
        return super().send(message)


@pytest.fixture
def reader(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    ports=Ports();dev=source.ModifierReader((ports.inp,ports.outp),chassis='mk2')
    yield dev,ports
    dev.close()


def test_full_observations_bracket_display_labels_without_write_authority(reader):
    dev,ports=reader
    result=dev.observe([1,32])
    assert result['modifiers'][0]['source']=='External 1'
    assert result['modifiers'][0]['auto_engage']=='FAST POS'
    assert result['modifiers'][0]['channel_scope']=='CHAN A'
    assert result['modifiers'][1]['source']=='NONE'
    assert not result['hardware_written'] and not result['permissions_changed'] and not result['write_qualified']
    assert len(ports.display_calls)==6


@pytest.mark.parametrize('slots',[[],[0],[33],[True],[1,1],list(range(1,34)),'1'])
def test_selection_is_typed_unique_and_bounded_before_extra_queries(reader,slots):
    dev,ports=reader
    with pytest.raises(ValueError):dev.observe(slots)
    assert not ports.display_calls


@pytest.mark.parametrize('fault',['missing','changed'])
def test_missing_reply_or_changed_opaque_state_refuses_an_inventory(reader,fault):
    dev,ports=reader;ports.behavior=fault
    with pytest.raises(ValueError):dev.observe([1])
