"""Separate three-setting caller across five already measured families."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
import server
from fm9.device import ReadOnly
from devices.axefx3 import edit_routes,settings_planning as planning
from devices.axefx3.batch_profiles import GuitarSettingsWriter,MultiFamilySettingsWriter,scope_for,GUITAR
from devices.axefx3.batch_settings import BatchSettingsWriter
from devices.axefx3.settings_map import PARAMS
from tests.test_axefx3_settings_writer import SettingsPorts
from tests.test_axefx3_settings_planning import transition_body

FLAG='TONECOMMAND_AXEFX3_AI_GUITAR_BATCH_3302'
OTHERS=('TONECOMMAND_AXEFX3_AI_3302','TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302',
        'TONECOMMAND_AXEFX3_AI_MODELS_3302','TONECOMMAND_AXEFX3_AI_STAGED_MODELS_3302',
        'TONECOMMAND_AXEFX3_AI_BATCH_3302','TONECOMMAND_AXEFX3_AI_MULTIFAMILY_3302')
ACTIONS=[dict(kind='set_param',block='amp',instance=1,param='DISTORT_DRIVE',value=5.2),
         dict(kind='set_param',block='drive',instance=1,param='FUZZ_DRIVE',value=.2),
         dict(kind='set_param',block='chorus',instance=1,param='CHORUS_DEPTH',value=37.)]


@pytest.fixture
def host(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.settings_writer.time.sleep',lambda _:None)
    for flag in (*OTHERS,*edit_routes.OTHER_WRITER_FLAGS):monkeypatch.delenv(flag,raising=False)
    monkeypatch.setenv(FLAG,'1')
    ports=SettingsPorts()
    for family,pid,value,eid in (('FUZZ',1,0,118),('FUZZ',2,5,118),('FUZZ',4,100,118),
        ('CHORUS',4,35,78),('CHORUS',10,20,78),('DELAY',12,320,70),('DELAY',14,0,70),
        ('DELAY',0,15,70),('REVERB',11,1.8,66),('REVERB',0,15,66)):
        row=PARAMS[family,pid];ports.words[eid][row.word]=row.expected_word(value)
    dev=GuitarSettingsWriter((ports.inp,ports.outp))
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
        assert GUITAR.description in kwargs['system'] and GUITAR.instruction in reference
        assert 'No partial plan admission' in reference
        result=kwargs['validate'](dict(summary='A measured guitar adjustment',clarification=question,
            actions=deepcopy(ACTIONS if actions is None else actions)))
        if after:after()
        return dict(result,backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',plan)


def prepared(client):
    result=client.post('/api/plan',json={'prompt':'A little more amp gain, drive and chorus depth. Preserve all else; do not save.'})
    assert result.status_code==200,result.text
    return result.json()


def confirmed(client,plan):
    result=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket']))
    assert result.status_code==200,result.text
    result=client.post('/api/axefx3/edit/confirm',json=transition_body(result.json(),True))
    assert result.status_code==200,result.text
    return result.json()


@pytest.mark.parametrize('drive_bypassed',[False,True])
@pytest.mark.parametrize('chorus_bypassed',[False,True])
def test_combined_plan_one_confirm_send_retains_every_other_surface(host,monkeypatch,drive_bypassed,chorus_bypassed):
    dev,ports=host;ports.status[118][1]=drive_bypassed;ports.status[78][1]=chorus_bypassed
    original=dev.capture().data();fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        plan=prepared(client)
        assert len(plan['actions'])==3 and plan['change']['count']==3
        assert plan['change']['blocks']==['Amp 1/A','Drive 1/A','Chorus 1/A']
        ticket=confirmed(client,plan);assert not ports.writes
        result=client.post('/api/axefx3/edit/send',json=transition_body(ticket,True))
        assert result.status_code==200,result.text
        data=result.json();assert data['verified'] and data['sent']==data['checked']==3
        assert not data['stored'] and not data['undo_available']
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409
    after=dev.capture().data()
    for eid,word in ((58,1),(118,1),(78,4)):after['bulk'][str(eid)][word]=original['bulk'][str(eid)][word]
    assert after==original and len(ports.writes)==3 and not dev._uncertain


def test_exact_scope_and_old_callers_remain_separate(host):
    dev,ports=host;context=planning.inspect(dev)
    assert context.batch_scope=='guitar-settings' and len(context.entries)==12
    assert {family for family,*_ in context.entries}=={'DISTORT','FUZZ','CHORUS','DELAY','REVERB'}
    assert planning.schema_for(context)['properties']['actions']['maxItems']==3
    for old,limit in (('reverb',2),('amp-delay-reverb',3)):
        narrow=replace(context,batch_scope=old)
        assert planning.schema_for(narrow)['properties']['actions']['maxItems']==limit
        with pytest.raises(ValueError):planning.validate(dict(summary='No extra rights',clarification=None,actions=ACTIONS),narrow)
    schema=planning.schema_for(context);schema['properties']['actions']['maxItems']=100
    assert planning.schema_for(context)['properties']['actions']['maxItems']==3
    assert not ports.writes


@pytest.mark.parametrize('family,param,value', [('delay','DELAY_MIX',17.),('reverb','REVERB_MIX',17.)])
def test_existing_delay_and_reverb_rows_remain_available(host,monkeypatch,family,param,value):
    _,ports=host;actions=[*ACTIONS[1:],dict(kind='set_param',block=family,instance=1,param=param,value=value)]
    fake_plan(monkeypatch,actions)
    with TestClient(server.app) as client:
        plan=prepared(client);assert len(plan['actions'])==3 and not ports.writes


@pytest.mark.parametrize('actions',[
    [*ACTIONS,dict(ACTIONS[0],param='DISTORT_MID',value=5.2)],
    [ACTIONS[1],ACTIONS[1]],[dict(ACTIONS[1],value=True)],
    [dict(ACTIONS[1],param='FUZZ_LEVEL',value=0)],
    [ACTIONS[0],dict(ACTIONS[1],instance=2)],
    [ACTIONS[0],dict(ACTIONS[2],kind='set_bypass',bypassed=False)],
    [ACTIONS[0],dict(ACTIONS[2],block='compressor',param='COMP_MIX',value=50)],
    [dict(kind='store',instance=1,value=329)],
    [dict(kind='set_scene',instance=1,value=2)],
    [dict(kind='set_type',block='amp',instance=1,type_name='59 Bassguy Bright')]])
def test_invalid_or_unmeasured_action_rejects_entire_proposal(host,actions):
    dev,ports=host
    with pytest.raises((ReadOnly,ValueError,TypeError)):
        planning.validate(dict(summary='Not admitted',clarification=None,actions=actions),planning.inspect(dev))
    assert not ports.writes


@pytest.mark.parametrize('flag',[*OTHERS,*edit_routes.OTHER_WRITER_FLAGS])
def test_exclusive_selection_never_adds_rights_to_another_caller(host,monkeypatch,flag):
    monkeypatch.setenv(flag,'1');assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly):edit_routes.connect('mk2')


def test_default_mk1_and_arbitrary_subclasses_stay_blocked(host,monkeypatch):
    assert edit_routes.configured_writer() is GuitarSettingsWriter
    with pytest.raises(ReadOnly):edit_routes.connect('mk1')
    class Other(GuitarSettingsWriter):pass
    with pytest.raises(ReadOnly):scope_for(object.__new__(Other))
    monkeypatch.delenv(FLAG);assert edit_routes.configured_writer() is None
    monkeypatch.setenv(OTHERS[-1],'1');assert edit_routes.configured_writer() is MultiFamilySettingsWriter
    monkeypatch.delenv(OTHERS[-1]);monkeypatch.setenv(OTHERS[-2],'1')
    assert edit_routes.configured_writer() is BatchSettingsWriter


def test_late_drift_and_tampered_last_row_consume_the_whole_ticket(host,monkeypatch):
    _,ports=host;fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        ticket=confirmed(client,prepared(client));body=transition_body(ticket,True)
        body['actions'][-1]['value']=38
        assert client.post('/api/axefx3/edit/send',json=body).status_code==409
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409
        fake_plan(monkeypatch,after=lambda:ports.words[200].__setitem__(0,ports.words[200][0]-1))
        assert client.post('/api/plan',json={'prompt':'A small adjustment'}).status_code==409
    assert not ports.writes


@pytest.mark.parametrize('failure_at',[1,2])
def test_partial_second_or_third_write_latches_without_retry(host,monkeypatch,failure_at):
    dev,ports=host;fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        ticket=confirmed(client,prepared(client));raw=dev.outp._port.send
        def partial(message):
            if len(ports.writes)==failure_at:ports.behavior='raise'
            return raw(message)
        monkeypatch.setattr(dev.outp._port,'send',partial)
        result=client.post('/api/axefx3/edit/send',json=transition_body(ticket,True))
        assert result.status_code==409,result.text
        assert result.json()['uncertain'] and not result.json()['retry_allowed'] and not result.json()['stored']
        assert dev._uncertain
        assert len(ports.writes)==failure_at+1
        assert client.post('/api/axefx3/edit/send',json=transition_body(ticket,True)).status_code==409


def test_clarification_stream_and_metadata_use_same_scope(host,monkeypatch):
    _,ports=host;fake_plan(monkeypatch,question='How much chorus depth?')
    with TestClient(server.app) as client:
        assert not prepared(client)['actions']
        assert GUITAR.instruction in server._chat_context()
        fake_plan(monkeypatch)
        stream=client.post('/api/plan/stream',json={'prompt':'More amp gain, drive and chorus depth'})
        assert stream.status_code==200 and 'event: plan' in stream.text and '"batch": true' in stream.text
        data=client.get('/api/axefx3/edit/state').json()
        assert data['configured'] and data['batch'] and data['batch_limit']==3
        assert data['batch_scope']=='guitar-settings' and not data['available']
    assert not ports.writes
