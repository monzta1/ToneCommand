"""Normal AI/review/SEND batch contract, injected ports/provider only."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_planning as planning,edit_routes
from devices.axefx3.batch_settings import BatchSettingsWriter
from devices.axefx3.settings_map import PARAMS
from fm9.device import ReadOnly
from tests.test_axefx3_settings_writer import SettingsPorts
from tests.test_axefx3_settings_planning import transition_body

FLAG='TONECOMMAND_AXEFX3_AI_BATCH_3302'
OTHER_AI=('TONECOMMAND_AXEFX3_AI_3302','TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302',
    'TONECOMMAND_AXEFX3_AI_MODELS_3302','TONECOMMAND_AXEFX3_AI_STAGED_MODELS_3302')
ACTIONS=[dict(kind='set_param',block='reverb',instance=1,param='REVERB_TIME',value=2.,reason='A little more space'),
    dict(kind='set_param',block='reverb',instance=1,param='REVERB_MIX',value=17.,reason='A little more ambience')]


@pytest.fixture
def live_host(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.settings_writer.time.sleep',lambda _:None)
    for flag in (*OTHER_AI,*edit_routes.OTHER_WRITER_FLAGS):monkeypatch.delenv(flag,raising=False)
    monkeypatch.setenv(FLAG,'1')
    ports=SettingsPorts()
    ports.words[66][1]=PARAMS['REVERB',11].expected_word(1.8)
    ports.words[66][13]=PARAMS['REVERB',0].expected_word(15.)
    dev=BatchSettingsWriter((ports.inp,ports.outp))
    monkeypatch.setattr(server,'device_context',lambda:SimpleNamespace(kind='axefx3',adapter=dev))
    monkeypatch.setattr(server,'device_target',lambda:('axefx3',[]))
    monkeypatch.setattr(server,'_gig_mode',{'on':False})
    monkeypatch.setattr(server,'_profile',{'loaded':None})
    monkeypatch.setattr(server,'_plan_revisions',{})
    server._afx3_edit_workflow.discard()
    try:yield dev,ports
    finally:server._afx3_edit_workflow.discard();dev.close()


def fake_plan(monkeypatch,actions=None,after=None,question=None):
    def plan(prompt,state,reference,**kwargs):
        assert kwargs['schema']['properties']['actions']['maxItems']==2
        assert 'one or two existing Small Room' in kwargs['system']
        assert 'One or two set_param' in reference and 'No partial plan admission' in reference
        result=kwargs['validate'](dict(summary='A little more space',clarification=question,
            actions=deepcopy(ACTIONS if actions is None else actions)))
        if after:after()
        return dict(result,backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',plan)


def prepared(client):
    reply=client.post('/api/plan',json={'prompt':'A little more Reverb Time and Mix; preserve everything else'})
    assert reply.status_code==200,reply.text
    return reply.json()


def confirmed(client,plan):
    reply=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket']))
    assert reply.status_code==200,reply.text
    reply=client.post('/api/axefx3/edit/confirm',json=transition_body(reply.json(),True))
    assert reply.status_code==200,reply.text
    return reply.json()


@pytest.mark.parametrize('bypassed',[False,True])
def test_real_registered_plan_review_one_confirm_send_two_preserved_settings(live_host,monkeypatch,bypassed):
    dev,ports=live_host
    ports.status[66][1]=bypassed
    before=dev.capture().data()
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        plan=prepared(client)
        assert len(plan['actions'])==2 and plan['change']['batch'] and plan['change']['count']==2
        assert plan['values']=={'REVERB_TIME':1.8,'REVERB_MIX':15.}
        assert not ports.writes
        ticket=confirmed(client,plan)
        assert not ports.writes
        result=client.post('/api/axefx3/edit/send',json=transition_body(ticket,True))
        assert result.status_code==200,result.text
        out=result.json()
        assert out['verified'] and out['batch'] and out['sent']==out['checked']==2
        assert len(out['results'])==2 and all(r['ok'] for r in out['results']) and not out['stored']
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409
    assert len(ports.writes)==2 and not dev._uncertain
    after=dev.capture().data()
    for word in (1,13):after['bulk']['66'][word]=before['bulk']['66'][word]
    assert after==before


@pytest.mark.parametrize('actions',[
    [ACTIONS[0]]*3,[ACTIONS[0],ACTIONS[0]],
    [ACTIONS[0],dict(ACTIONS[1],value=99)],
    [ACTIONS[0],dict(ACTIONS[1],value=True)],
    [ACTIONS[0],dict(kind='set_scene',value=2)],
    [ACTIONS[0],dict(kind='set_bypass',block='reverb',bypassed=False)],
    [ACTIONS[0],dict(kind='set_type',block='amp',type_name='Brit 800 2204 High')],
    [ACTIONS[0],dict(ACTIONS[1],block='amp',param='DISTORT_DRIVE',value=5.5)]])
def test_no_partial_admission_or_other_family_rights(live_host,actions):
    dev,ports=live_host
    with pytest.raises((ReadOnly,ValueError,TypeError)):
        planning.validate(dict(summary='Not supported',clarification=None,actions=actions),planning.inspect(dev))
    assert not ports.writes


def test_old_context_keeps_one_action_and_old_schema(live_host):
    dev,ports=live_host
    context=planning.inspect(dev)
    assert context.batch and len(context.entries)==2
    old=replace(context,batch=False)
    assert planning.schema_for(old)['properties']['actions']['maxItems']==1
    with pytest.raises(ValueError):planning.validate(dict(summary='Two',clarification=None,actions=ACTIONS),old)
    assert not ports.writes


@pytest.mark.parametrize('flag',[*OTHER_AI,*edit_routes.OTHER_WRITER_FLAGS])
def test_batch_flag_conflicts_refuse_before_open(live_host,monkeypatch,flag):
    monkeypatch.setenv(flag,'1')
    assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly):edit_routes.connect('mk2')


def test_no_default_or_mk1_promotion(live_host,monkeypatch):
    assert edit_routes.configured_writer() is BatchSettingsWriter
    with pytest.raises(ReadOnly):edit_routes.connect('mk1')
    monkeypatch.delenv(FLAG)
    assert edit_routes.configured_writer() is None


def test_manual_prepare_refuses_and_question_or_stale_plans_authorize_nothing(live_host,monkeypatch):
    _,ports=live_host
    with TestClient(server.app) as client:
        response=client.post('/api/axefx3/edit/prepare',json=dict(actions=[ACTIONS[0]],expected_preset=323,expected_scene=1))
        assert response.status_code==409
        fake_plan(monkeypatch,question='How much ambience?')
        assert not prepared(client)['actions']
        fake_plan(monkeypatch,after=lambda:ports.words[200].__setitem__(0,ports.words[200][0]-1))
        response=client.post('/api/plan',json={'prompt':'A little more space'})
        assert response.status_code==409
    assert not ports.writes


def test_late_changed_second_action_disarms_whole_batch(live_host,monkeypatch):
    _,ports=live_host
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        ticket=confirmed(client,prepared(client))
        payload=transition_body(ticket,True)
        payload['actions'][1]['value']=18.
        assert client.post('/api/axefx3/edit/send',json=payload).status_code==409
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409
    assert not ports.writes


def test_partial_second_write_failure_is_uncertain_without_retry_or_store(live_host,monkeypatch):
    dev,ports=live_host
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        ticket=confirmed(client,prepared(client))
        original=dev.outp._port.send
        def partial(message):
            if len(ports.writes)==1:ports.behavior='raise'
            return original(message)
        monkeypatch.setattr(dev.outp._port,'send',partial)
        response=client.post('/api/axefx3/edit/send',json=transition_body(ticket,True))
        assert response.status_code==409,response.text
        assert response.json()['uncertain'] and not response.json()['retry_allowed'] and not response.json()['stored']
        assert len(ports.writes)==2 and dev._uncertain
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409


def test_streaming_and_chat_use_the_same_two_setting_scope(live_host,monkeypatch):
    _,ports=live_host
    fake_plan(monkeypatch)
    assert 'One or two set_param' in server._chat_context()
    with TestClient(server.app) as client:
        response=client.post('/api/plan/stream',json={'prompt':'More ambience'})
        assert response.status_code==200 and 'event: plan' in response.text and '"batch": true' in response.text
    assert not ports.writes
