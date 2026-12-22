"""Ordinary plan/review/send with synthetic MIDI and an isolated fake AI.

No real provider, account or hardware acceptance is claimed by this suite.
"""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_planning as planning
from devices.axefx3 import settings_writer as writer
from devices.axefx3 import edit_routes
from fm9.device import ReadOnly
from tests.test_axefx3_settings_writer import SettingsPorts


ACTION = dict(kind='set_param',block='amp',instance=1,param='DISTORT_DRIVE',value=5.5,reason='More bite')


@pytest.fixture
def context():
    return planning.Context(json.dumps(dict(preset=[323,'Read Test'],scene=1)),
        (('DISTORT',11,'DISTORT_DRIVE','Gain',5,4,6,.1),
         ('FUZZ',2,'FUZZ_TONE','Tone',5,0,10,.1)))


def test_note_and_validator_use_the_same_current_sound_ranges(context):
    note = planning.plan_note(context)
    assert 'DISTORT_DRIVE' in note and '4..6' in note and 'No add_block' in note
    result = planning.validate(dict(summary='A little more bite',clarification=None,actions=[ACTION]),context)
    assert result['actions'][0]['block']=='DISTORT'
    assert result['actions'][0]['param']=='DISTORT_DRIVE'
    assert ACTION['block']=='amp'


@pytest.mark.parametrize('change',[
    {'kind':'store'},{'kind':'set_type'},{'kind':'set_channel'},
    {'kind':'set_scene'},{'kind':'set_bypass'},{'kind':'bind_pedal'},{'kind':'add_block'},
    {'block':'amp 2','instance':2},{'instance':True},{'value':True},
    {'value':float('nan')},{'value':float('inf')},{'value':7},
    {'value':5.51},{'param':'DISTORT_LEVEL'},{'param':'WAH_CONTROL'},
    {'param':'FUZZ_TONE'},{'param':'GEQ_GAIN1'},{'param':None},
    {'bypassed':False},{'type_name':'Brit 800'},{'bank':1},{'arbitrary':True},
    {'reason':None},{'value':'5.5'},{'param':''},{'param':' '},{'param':'Gain'},{'block':'invented'},
])
def test_unsupported_output_is_refused_before_review(context,change):
    with pytest.raises((ReadOnly,ValueError,TypeError,KeyError)):
        planning.validate(dict(summary='Plan',clarification=None,actions=[dict(ACTION,**change)]),context)


def test_no_partial_admission_and_clarification_never_authorizes_actions(context):
    with pytest.raises(ValueError):
        planning.validate(dict(summary='Two changes',clarification=None,actions=[ACTION,ACTION]),context)
    assert planning.validate(dict(summary='Question',clarification='Which control?',actions=[ACTION]),context)['actions']==[]
    assert planning.validate(dict(summary='No change',clarification=None,actions=[]),context)['actions']==[]


@pytest.fixture
def live_host(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr(writer.time,'sleep',lambda _:None)
    for flag in ('TONECOMMAND_AXEFX3_REVIEWED_AMP','TONECOMMAND_AXEFX3_REVIEWED_AMP_BETA5'):
        monkeypatch.delenv(flag,raising=False)
    monkeypatch.setenv('TONECOMMAND_AXEFX3_AI_3302','1')
    ports = SettingsPorts()
    dev = writer.SettingsWriter((ports.inp,ports.outp))
    monkeypatch.setattr(server,'device_context',lambda:SimpleNamespace(kind='axefx3',adapter=dev))
    monkeypatch.setattr(server,'device_target',lambda:('axefx3',[]))
    monkeypatch.setattr(server,'_gig_mode',{'on':False})
    monkeypatch.setattr(server,'_profile',{'loaded':None})
    monkeypatch.setattr(server,'_plan_revisions',{})
    server._afx3_edit_workflow.discard()
    try:
        yield dev,ports
    finally:
        server._afx3_edit_workflow.discard()
        dev.close()


def fake_plan(monkeypatch,change=None):
    def plan(prompt,state,reference,**kwargs):
        assert 'current-sound' in kwargs['system'] and 'DISTORT_DRIVE' in reference
        result = kwargs['validate'](dict(summary='A little more bite',clarification=None,actions=[deepcopy(ACTION)]))
        if change: change()
        return dict(result,backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',plan)


def transition_body(ticket,consent=False):
    payload = {key:ticket[key] for key in ('token','actions','plan_digest','expected_preset','expected_scene')}
    if consent: payload.update(target_confirmed=True,external_audio_muted=True)
    return payload


def test_typed_request_to_ordinary_review_confirm_send_without_generic_executor(live_host,monkeypatch):
    dev,ports = live_host
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        reply = client.post('/api/plan',json={'prompt':'Give the current sound a little more bite'})
        assert reply.status_code==200,reply.text
        plan = reply.json()
        assert plan['afx3_edit'] and plan['actions'][0]['value']==5.5
        assert plan['cab_selection'] is None and not ports.writes
        ticket = plan['afx3_ticket']
        review = client.post('/api/axefx3/edit/review',json=transition_body(ticket))
        assert review.status_code==200,review.text
        confirm = client.post('/api/axefx3/edit/confirm',json=transition_body(review.json(),True))
        assert confirm.status_code==200,confirm.text
        result = client.post('/api/axefx3/edit/send',json=transition_body(confirm.json(),True))
        assert result.status_code==200,result.text
        assert result.json()['verified'] and result.json()['stored'] is False
        assert len(ports.writes)==1 and ports.writes[0][8:12]==[58,0,1,0]
        repeat = client.post('/api/axefx3/edit/send',json=transition_body(confirm.json(),True))
        assert repeat.status_code==409 and len(ports.writes)==1


def test_changed_observation_while_planning_refuses_without_send(live_host,monkeypatch):
    _,ports = live_host
    fake_plan(monkeypatch,lambda:ports.words[200].__setitem__(0,100))
    with TestClient(server.app) as client:
        result = client.post('/api/plan',json={'prompt':'More bite'})
        assert result.status_code==409 and not ports.writes


def test_observation_is_rechecked_inside_preparation_lock(live_host,monkeypatch):
    _,ports = live_host
    fake_plan(monkeypatch)
    prepare = server._afx3_edit_workflow.prepare
    def changed(*args,**kwargs):
        ports.words[200][0] = 100
        return prepare(*args,**kwargs)
    monkeypatch.setattr(server._afx3_edit_workflow,'prepare',changed)
    with TestClient(server.app) as client:
        result = client.post('/api/plan',json={'prompt':'More bite'})
        assert result.status_code==409 and not ports.writes


def test_whole_rig_and_foreign_writer_flags_do_not_open_any_port(live_host,monkeypatch):
    _,ports = live_host
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        assert client.post('/api/plan',json={'prompt':'New preset', 'whole_rig':True}).status_code==409
    monkeypatch.setenv('TONECOMMAND_AXEFX3_REVIEWED_AMP','1')
    assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly): edit_routes.connect('mk2')
    assert not ports.writes


def test_streaming_plan_reaches_the_same_review_gate(live_host,monkeypatch):
    _,ports = live_host
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        response = client.post('/api/plan/stream',json={'prompt':'A little more bite'})
        assert response.status_code==200
        assert 'event: plan' in response.text and 'afx3_ticket' in response.text
        assert not ports.writes


def test_conversation_sees_the_same_available_vocabulary(live_host):
    _,ports = live_host
    context = server._chat_context()
    assert 'DEVICE LIMITS' in context and 'DISTORT_DRIVE' in context and 'one scalar' in context
    assert not ports.writes


@pytest.mark.parametrize('flag',edit_routes.OTHER_WRITER_FLAGS)
def test_every_older_writer_conflict_is_refused_before_open(live_host,monkeypatch,flag):
    monkeypatch.setenv(flag,'1')
    assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly): edit_routes.connect('mk2')


def test_backend_configuration_failure_is_reported_without_any_send(live_host,monkeypatch):
    _,ports = live_host
    def failed(*args,**kwargs): raise RuntimeError('No planner backend configured')
    monkeypatch.setattr(server.planner,'plan',failed)
    with TestClient(server.app) as client:
        response = client.post('/api/plan',json={'prompt':'More bite'})
        assert response.status_code==502 and 'No planner backend' in response.text
    assert not ports.writes


def test_state_labels_the_limited_ai_mode_without_claiming_generic_controls(live_host,monkeypatch):
    dev,ports = live_host
    monkeypatch.setattr(server,'get_fm9',lambda:dev)
    monkeypatch.setattr(server,'device_block',lambda:{'active':'axefx3'})
    monkeypatch.setattr(server,'_fm3_auto_reconnect',lambda:None)
    with TestClient(server.app) as client:
        response = client.get('/api/state')
        assert response.status_code==200
        data = response.json()
        assert data['ai_current_sound'] is True and data['read_only'] is True
        assert 'current-sound' in data['read_only_reason']
    assert not ports.writes
