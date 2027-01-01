"""Three measured families, same registered host stages and native batch core."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
import server
from devices.axefx3 import settings_planning as planning,edit_routes
from devices.axefx3.batch_profiles import MultiFamilySettingsWriter,scope_for
from devices.axefx3.batch_settings import BatchSettingsWriter
from devices.axefx3.settings_map import PARAMS
from fm9.device import ReadOnly
from tests.test_axefx3_settings_writer import SettingsPorts
from tests.test_axefx3_settings_planning import transition_body

FLAG='TONECOMMAND_AXEFX3_AI_MULTIFAMILY_3302'
OTHER_AI=('TONECOMMAND_AXEFX3_AI_3302','TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302',
    'TONECOMMAND_AXEFX3_AI_MODELS_3302','TONECOMMAND_AXEFX3_AI_STAGED_MODELS_3302',
    'TONECOMMAND_AXEFX3_AI_BATCH_3302')
ACTIONS=[dict(kind='set_param',block='amp',instance=1,param='DISTORT_DRIVE',value=5.5,reason='A little more sustain'),
    dict(kind='set_param',block='delay',instance=1,param='DELAY_MIX',value=17.,reason='A little more echo'),
    dict(kind='set_param',block='reverb',instance=1,param='REVERB_MIX',value=17.,reason='A little more space')]


@pytest.fixture
def host(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.settings_writer.time.sleep',lambda _:None)
    for flag in (*OTHER_AI,*edit_routes.OTHER_WRITER_FLAGS):monkeypatch.delenv(flag,raising=False)
    monkeypatch.setenv(FLAG,'1')
    ports=SettingsPorts()
    for family,pid,value in [('DELAY',12,320),('DELAY',14,0),('DELAY',0,15),('REVERB',11,1.8),('REVERB',0,15)]:
        eid={'DELAY':70,'REVERB':66}[family];row=PARAMS[family,pid]
        ports.words[eid][row.word]=row.expected_word(value)
    dev=MultiFamilySettingsWriter((ports.inp,ports.outp))
    monkeypatch.setattr(server,'device_context',lambda:SimpleNamespace(kind='axefx3',adapter=dev))
    monkeypatch.setattr(server,'device_target',lambda:('axefx3',[]))
    monkeypatch.setattr(server,'_gig_mode',{'on':False})
    monkeypatch.setattr(server,'_profile',{'loaded':None})
    monkeypatch.setattr(server,'_plan_revisions',{})
    server._afx3_edit_workflow.discard()
    try:yield dev,ports
    finally:server._afx3_edit_workflow.discard();dev.close()


def fake_plan(monkeypatch,actions=None,question=None,after=None):
    def plan(prompt,state,reference,**kwargs):
        assert kwargs['schema']['properties']['actions']['maxItems']==3
        assert 'up to three existing measured Amp, Delay or Reverb settings' in kwargs['system']
        assert 'One to three set_param' in reference and 'No partial plan admission' in reference
        result=kwargs['validate'](dict(summary='More sustain, echo and space',clarification=question,
            actions=deepcopy(ACTIONS if actions is None else actions)))
        if after:after()
        return dict(result,backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',plan)


def prepared(client):
    response=client.post('/api/plan',json={'prompt':'A little more sustain, echo and space. Preserve everything else; do not save.'})
    assert response.status_code==200,response.text
    return response.json()


def confirmed(client,plan):
    response=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket']))
    assert response.status_code==200,response.text
    response=client.post('/api/axefx3/edit/confirm',json=transition_body(response.json(),True))
    assert response.status_code==200,response.text
    return response.json()


@pytest.mark.parametrize('delay_bypassed',[False,True])
@pytest.mark.parametrize('reverb_bypassed',[False,True])
def test_three_families_one_confirm_send_preserve_all_other_state(host,monkeypatch,delay_bypassed,reverb_bypassed):
    dev,ports=host;ports.status[70][1]=delay_bypassed;ports.status[66][1]=reverb_bypassed
    original=dev.capture().data();fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        plan=prepared(client)
        assert len(plan['actions'])==3 and plan['change']['count']==3
        assert plan['change']['blocks']==['Amp 1/A','Delay 1/A','Reverb 1/A']
        assert plan['values']==dict(DISTORT_DRIVE=5.,DELAY_MIX=15.,REVERB_MIX=15.)
        ticket=confirmed(client,plan)
        assert not ports.writes
        response=client.post('/api/axefx3/edit/send',json=transition_body(ticket,True))
        assert response.status_code==200,response.text
        result=response.json()
        assert result['batch'] and result['verified'] and result['sent']==result['checked']==3
        assert len(result['results'])==3 and not result['stored'] and not result['undo_available']
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409
    after=dev.capture().data()
    for eid,word in ((58,1),(70,17),(66,13)):after['bulk'][str(eid)][word]=original['bulk'][str(eid)][word]
    assert after==original and len(ports.writes)==3 and not dev._uncertain


@pytest.mark.parametrize('actions',[
    [*ACTIONS,dict(ACTIONS[0],param='DISTORT_MID',value=5.5)],
    [ACTIONS[0],ACTIONS[0]],[dict(ACTIONS[0],value=8)],
    [ACTIONS[0],dict(ACTIONS[1],block='drive',param='FUZZ_DRIVE',value=3)],
    [ACTIONS[0],dict(ACTIONS[1],kind='set_scene',value=2)],
    [ACTIONS[0],dict(ACTIONS[1],kind='set_type',type_name='Digital Stereo')],
    [dict(ACTIONS[0],instance=2)],[dict(ACTIONS[0],value=True)],
    [dict(ACTIONS[1],param='DELAY_LEVEL',value=-6)],
    [ACTIONS[0],dict(ACTIONS[1],kind='bind_pedal',pedal=2)],
    [ACTIONS[0],dict(kind='store',instance=1,value=329)]])
def test_mixed_invalid_request_is_all_or_none(host,actions):
    dev,ports=host
    with pytest.raises((ReadOnly,ValueError,TypeError)):
        planning.validate(dict(summary='Not admitted',clarification=None,actions=actions),planning.inspect(dev))
    assert not ports.writes


def test_old_two_reverb_scope_stays_narrow_and_schema_is_detached(host):
    dev,ports=host;context=planning.inspect(dev)
    assert len(context.entries)==7 and context.batch_scope=='amp-delay-reverb'
    assert planning.schema_for(context)['properties']['actions']['maxItems']==3
    old=replace(context,batch_scope='reverb')
    assert planning.schema_for(old)['properties']['actions']['maxItems']==2
    with pytest.raises(ValueError):planning.validate(dict(summary='No Amp right',clarification=None,actions=[ACTIONS[0]]),old)
    schema=planning.schema_for(context);schema['properties']['actions']['maxItems']=100
    assert planning.schema_for(context)['properties']['actions']['maxItems']==3
    assert not ports.writes


@pytest.mark.parametrize('flag',[*OTHER_AI,*edit_routes.OTHER_WRITER_FLAGS])
def test_new_profile_never_overlaps_a_previous_writer(host,monkeypatch,flag):
    monkeypatch.setenv(flag,'1');assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly):edit_routes.connect('mk2')


def test_default_mk1_and_arbitrary_subclasses_do_not_gain_the_profile(host,monkeypatch):
    assert edit_routes.configured_writer() is MultiFamilySettingsWriter
    with pytest.raises(ReadOnly):edit_routes.connect('mk1')
    class Other(MultiFamilySettingsWriter):pass
    with pytest.raises(ReadOnly):scope_for(object.__new__(Other))
    monkeypatch.delenv(FLAG);assert edit_routes.configured_writer() is None
    monkeypatch.setenv('TONECOMMAND_AXEFX3_AI_BATCH_3302','1')
    assert edit_routes.configured_writer() is BatchSettingsWriter


def test_last_action_tampering_consumes_entire_ticket(host,monkeypatch):
    _,ports=host;fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        ticket=confirmed(client,prepared(client));body=transition_body(ticket,True)
        body['actions'][2]['value']=18
        assert client.post('/api/axefx3/edit/send',json=body).status_code==409
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409
    assert not ports.writes


@pytest.mark.parametrize('failure_at',[1,2])
def test_unknown_second_or_third_write_latches_and_never_retries(host,monkeypatch,failure_at):
    dev,ports=host;fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        ticket=confirmed(client,prepared(client));raw=dev.outp._port.send
        def partial(message):
            if len(ports.writes)==failure_at:ports.behavior='raise'
            return raw(message)
        monkeypatch.setattr(dev.outp._port,'send',partial)
        response=client.post('/api/axefx3/edit/send',json=transition_body(ticket,True))
        assert response.status_code==409,response.text
        assert response.json()['uncertain'] and not response.json()['retry_allowed'] and not response.json()['stored']
        assert dev._uncertain and len(ports.writes)==failure_at+1
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409


def test_clarification_stream_chat_and_late_drift_use_same_scope(host,monkeypatch):
    _,ports=host;fake_plan(monkeypatch,question='How much sustain?')
    with TestClient(server.app) as client:
        assert not prepared(client)['actions']
        assert 'One to three set_param' in server._chat_context()
        fake_plan(monkeypatch)
        response=client.post('/api/plan/stream',json={'prompt':'More sustain, echo and space'})
        assert response.status_code==200 and 'event: plan' in response.text and '"batch": true' in response.text
        fake_plan(monkeypatch,after=lambda:ports.words[200].__setitem__(0,ports.words[200][0]-1))
        assert client.post('/api/plan',json={'prompt':'More echo'}).status_code==409
    assert not ports.writes


def test_batch_expiry_and_manual_prepare_cannot_skip_host_review(host,monkeypatch):
    _,ports=host;fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        assert client.post('/api/axefx3/edit/prepare',json=dict(actions=[ACTIONS[0]],expected_preset=323,expected_scene=1)).status_code==409
        ticket=confirmed(client,prepared(client))
        monkeypatch.setattr(server._afx3_edit_workflow,'_clock',lambda:float('inf'))
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409
    assert not ports.writes


def test_actual_state_metadata_describes_only_selected_scope_without_writes(host):
    dev,ports=host
    with TestClient(server.app) as client:
        response=client.get('/api/axefx3/edit/state')
        assert response.status_code==200
        data=response.json()
        assert data['configured'] and data['batch'] and data['ai_planning'] and not data['available']
        assert data['batch_scope']=='amp-delay-reverb' and data['batch_limit']==3
    assert not ports.writes and not dev.capabilities().verifies_writes and not dev.capabilities().stores_presets
