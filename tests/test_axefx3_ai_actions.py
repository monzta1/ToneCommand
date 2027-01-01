"""Ordinary current-sound AI/SEND using independent fake ports, no provider."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_planning as planning,edit_routes
from devices.axefx3.current_writer import CurrentSoundWriter
from fm9.device import ReadOnly
from tests.test_axefx3_current_writer import CurrentPorts
from tests.test_axefx3_settings_planning import transition_body


BYPASS=dict(kind='set_bypass',block='chorus',instance=1,bypassed=False,reason='Use the existing chorus in this scene')
SCENE=dict(kind='set_scene',value=2,reason='Select the existing scene')


@pytest.fixture
def context():
    state=dict(preset=[323,'Read Test'],scene=1,scenes=[[n,f'S{n}'] for n in range(1,9)])
    return planning.Context(json.dumps(state),(),(('CHORUS',True),),True)


def test_note_and_schema_agree_on_measured_transitions_without_claiming_a_build(context):
    note=planning.plan_note(context)
    assert 'set_bypass' in note and 'set_scene' in note and 'Scene8: S8' in note
    assert 'Existing bypass stays unchanged' not in note
    assert 'one measured setting, effect bypass or existing scene recall' in planning.system_for(context)
    for action in (BYPASS,SCENE):
        result=planning.validate(dict(summary='One edit',clarification=None,actions=[action]),context)
        assert result['actions'][0]['kind']==action['kind']


@pytest.mark.parametrize('action',[
    dict(BYPASS,bypassed=0),dict(BYPASS,bypassed='false'),dict(BYPASS,block='wah'),
    dict(BYPASS,block='drive'),dict(BYPASS,param='CHORUS_MIX'),dict(BYPASS,value=20),
    dict(BYPASS,instance=2),dict(BYPASS,reason=None),
    dict(SCENE,value=True),dict(SCENE,value=2.),dict(SCENE,value='2'),dict(SCENE,value=0),
    dict(SCENE,value=9),dict(SCENE,block='amp'),dict(SCENE,param='DISTORT_DRIVE'),
    dict(SCENE,bypassed=False),dict(SCENE,type_name='New scene'),dict(SCENE,kind='store'),
])
def test_unqualified_or_ambiguous_raw_actions_decline_before_review(context,action):
    with pytest.raises((ReadOnly,ValueError)):
        planning.validate(dict(summary='Refuse',clarification=None,actions=[action]),context)


def test_scalar_only_context_does_not_inherit_transition_authority(context):
    old=planning.Context(context.baseline,())
    with pytest.raises(ValueError,match='no qualified transition'):
        planning.validate(dict(summary='Refuse',clarification=None,actions=[SCENE]),old)
    result=planning.validate(dict(summary='Question',clarification='Which existing scene?',actions=[SCENE]),context)
    assert not result['actions']


@pytest.fixture
def live_host(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.current_writer.time.sleep',lambda _:None)
    monkeypatch.delenv('TONECOMMAND_AXEFX3_AI_3302',raising=False)
    monkeypatch.setenv('TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302','1')
    for flag in edit_routes.OTHER_WRITER_FLAGS:
        monkeypatch.delenv(flag,raising=False)
    ports=CurrentPorts()
    dev=CurrentSoundWriter((ports.inp,ports.outp))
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


def fake_plan(monkeypatch,action,after=None):
    def plan(prompt,state,reference,**kwargs):
        assert 'set_bypass' in reference and 'set_scene' in reference
        assert kwargs['schema']==planning.TRANSITION_SCHEMA
        result=kwargs['validate'](dict(summary='One measured edit',clarification=None,actions=[deepcopy(action)]))
        if after:
            after()
        return dict(result,backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',plan)


@pytest.mark.parametrize('action',[BYPASS,SCENE])
def test_typed_request_review_confirm_are_read_only_then_send_verifies_all_maps(live_host,monkeypatch,action):
    dev,ports=live_host
    fake_plan(monkeypatch,action)
    original=dev.capture().data()
    maps=deepcopy(ports.maps)
    with TestClient(server.app) as client:
        response=client.post('/api/plan',json={'prompt':'Use the existing sound, one small adjustment'})
        assert response.status_code==200,response.text
        plan=response.json()
        assert plan['afx3_edit'] and plan['change']['transition'] in ('bypass','scene')
        assert 'verification scene recalls' in plan['warning']
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket']))
        assert review.status_code==200,review.text
        confirm=client.post('/api/axefx3/edit/confirm',json=transition_body(review.json(),True))
        assert confirm.status_code==200,confirm.text
        assert not ports.recalls and not ports.bypasses and not ports.writes
        out=client.post('/api/axefx3/edit/send',json=transition_body(confirm.json(),True))
        assert out.status_code==200,out.text
        assert out.json()['scene_maps_checked'] and out.json()['verified'] and not out.json()['stored']
        before_repeat=(len(ports.recalls),len(ports.bypasses))
        repeat=client.post('/api/axefx3/edit/send',json=transition_body(confirm.json(),True))
        assert repeat.status_code==409 and before_repeat==(len(ports.recalls),len(ports.bypasses))
    if action['kind']=='set_scene':
        assert ports.scene==1 and ports.maps==maps and not ports.bypasses
    else:
        assert ports.scene==0 and len(ports.bypasses)==1
        assert all(ports.maps[n]==maps[n] for n in range(1,8))
        after=dev.capture().data()
        next(b for b in after['status'] if b['effect_id']==78)['bypassed']=True
        assert after==original


def test_transition_context_and_api_prepare_do_not_survey_scenes(live_host):
    dev,ports=live_host
    context=planning.inspect(dev)
    assert len(context.bypasses)==5 and context.transitions
    assert 'set_bypass' in server._chat_context()
    with TestClient(server.app) as client:
        state=client.get('/api/axefx3/edit/state').json()
        assert state['ai_planning'] and not state['available']
        response=client.post('/api/axefx3/edit/prepare',json=dict(actions=[BYPASS],expected_preset=323,expected_scene=1))
        assert response.status_code==409,response.text
        assert 'request field' in response.json()['error']
    assert not ports.recalls and not ports.bypasses and not ports.writes


def test_scene_change_during_model_reply_refuses_before_review(live_host,monkeypatch):
    _,ports=live_host
    fake_plan(monkeypatch,BYPASS,lambda:setattr(ports,'scene',1))
    with TestClient(server.app) as client:
        response=client.post('/api/plan',json={'prompt':'Enable the current chorus'})
        assert response.status_code==409,response.text
    assert not ports.recalls and not ports.bypasses


def test_streaming_twin_uses_the_same_transition_validation(live_host,monkeypatch):
    # Fake traffic has no elapsed I/O. Model its clock, not a loaded runner's
    # scheduler pauses; production request/parser deadlines remain unchanged.
    from devices.axefx3 import live_observation
    ticks=[0.]
    def clock():
        ticks[0]+=.001
        return ticks[0]
    monkeypatch.setattr(live_observation,'time',SimpleNamespace(monotonic=clock,sleep=lambda _:None))
    _,ports=live_host
    fake_plan(monkeypatch,SCENE)
    with TestClient(server.app) as client:
        response=client.post('/api/plan/stream',json={'prompt':'Select existing scene2'})
        assert response.status_code==200 and 'event: plan' in response.text and 'afx3_ticket' in response.text
    assert not ports.recalls and not ports.bypasses


@pytest.mark.parametrize('flag',['TONECOMMAND_AXEFX3_AI_3302',*edit_routes.OTHER_WRITER_FLAGS])
def test_transition_flag_conflicts_refuse_before_any_port_open(live_host,monkeypatch,flag):
    monkeypatch.setenv(flag,'1')
    assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly):
        edit_routes.connect('mk2')


def test_default_and_unqualified_chassis_are_not_promoted(live_host,monkeypatch):
    assert edit_routes.configured_writer() is CurrentSoundWriter
    with pytest.raises(ReadOnly):
        edit_routes.connect('mk1')
    monkeypatch.delenv('TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302')
    assert edit_routes.configured_writer() is None
