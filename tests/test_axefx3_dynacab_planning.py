"""Synthetic native Dyna-Cab requests; real-provider/hardware evidence is separate."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
import server
from fm9.device import ReadOnly
from devices.axefx3 import dynacab_planning as dyna, settings_planning as planning, edit_routes
from devices.axefx3.dynacab_map import DynaCabEdit
from devices.axefx3.batch_settings import BatchSettingsWriter
from tests.test_axefx3_dynacab_writer import DynaPorts
from tests.test_axefx3_settings_planning import transition_body

FLAG='TONECOMMAND_AXEFX3_AI_DYNACAB_3302'
OTHERS=('TONECOMMAND_AXEFX3_AI_3302','TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302',
    'TONECOMMAND_AXEFX3_AI_MODELS_3302','TONECOMMAND_AXEFX3_AI_STAGED_MODELS_3302',
    'TONECOMMAND_AXEFX3_AI_BATCH_3302','TONECOMMAND_AXEFX3_AI_MULTIFAMILY_3302',
    'TONECOMMAND_AXEFX3_AI_GUITAR_BATCH_3302')

def action(key,value):
    return dict(kind='set_param',block='CABINET',instance=1,param=dyna.PARAMETERS[key],
                value=value,type_name='dynacab',reason='Explicit native Dyna-Cab adjustment')

ACTIONS=[action('cabinet',45),action('microphone',3),action('position',7.5),action('distance',12)]

@pytest.fixture
def host(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.settings_writer.time.sleep',lambda _:None)
    for flag in (*OTHERS,*edit_routes.OTHER_WRITER_FLAGS):monkeypatch.delenv(flag,raising=False)
    monkeypatch.setenv(FLAG,'1')
    ports=DynaPorts();dev=dyna.DynaCabBatchWriter((ports.inp,ports.outp))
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
        assert kwargs['schema']['properties']['actions']['maxItems']==4
        assert 'Factory IR, User IR and Dyna-Cab are distinct' in reference
        assert 'ONE' in kwargs['system'] and '58' not in kwargs['system']
        result=kwargs['validate'](dict(summary='A native cabinet adjustment',clarification=question,
                                      actions=deepcopy(ACTIONS if actions is None else actions)))
        if after:after()
        return dict(result,backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',plan)

def prepared(client,source='dynacab'):
    reply=client.post('/api/plan',json=dict(prompt='Use native Dyna-Cab with a different microphone position.',
                                          cabinet_source=source))
    assert reply.status_code==200,reply.text
    return reply.json()

@pytest.mark.parametrize('bypassed',[False,True])
def test_normal_request_review_confirm_send_reuses_native_preserving_writer(host,monkeypatch,bypassed):
    dev,ports=host;ports.status[62][1]=bypassed
    before=dev.capture().data();fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        plan=prepared(client);assert len(plan['actions'])==4 and not ports.writes
        assert plan['change']['source']=='dynacab' and plan['change']['blocks']==['Cab 1/A/IR1']
        reviewed=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket']))
        assert reviewed.status_code==200,reviewed.text
        confirmed=client.post('/api/axefx3/edit/confirm',json=transition_body(reviewed.json(),True))
        assert confirmed.status_code==200,confirmed.text
        assert not ports.writes
        result=client.post('/api/axefx3/edit/send',json=transition_body(confirmed.json(),True))
        assert result.status_code==200,result.text
        assert result.json()['sent']==result.json()['checked']==4 and not result.json()['stored']
        assert client.post('/api/axefx3/edit/send',json=transition_body(confirmed.json(),True)).status_code==409
    after=dev.capture().data()
    for word in (85,89,93,97):after['bulk']['62'][word]=before['bulk']['62'][word]
    assert before==after and len(ports.writes)==4 and not dev._uncertain

@pytest.mark.parametrize('source',[None,'factory_ir','user_ir'])
def test_other_sources_ask_before_ai_or_review_without_ir_fallback(host,monkeypatch,source):
    dev,ports=host
    monkeypatch.setattr(server.planner,'plan',lambda *a,**k:pytest.fail('No AI call before source choice'))
    with TestClient(server.app) as client:
        result=prepared(client,source)
        assert result['clarification'] and result['actions']==[]
    assert not ports.writes

@pytest.mark.parametrize('change',[{'type_name':None},{'type_name':'factory_ir'},
    {'kind':'set_cab'},{'block':'amp'},{'instance':2},{'instance':True},
    {'value':True},{'value':float('nan')},{'value':-1},{'value':10.01},
    {'param':'CAB_LEFT'},{'bank':0},{'pedal':1},{'channel':'B'},{'slot':2}])
def test_unqualified_requests_are_refused_before_any_native_write(host,change):
    dev,ports=host;context=planning.inspect(dev)
    with pytest.raises((ReadOnly,ValueError,TypeError)):
        planning.validate(dict(summary='No fallback',clarification=None,
                               actions=[dict(action('position',5),**change)]),context)
    assert not ports.writes

def test_mode_change_is_explicit_separate_and_no_partial_admission(host):
    dev,ports=host;context=planning.inspect(dev)
    for actions in ([action('mode',0),action('position',5)],ACTIONS+[action('mode',0)],
                    [action('position',5),action('position',6)]):
        with pytest.raises(ValueError):
            planning.validate(dict(summary='Explicit only',clarification=None,actions=actions),context)
    assert planning.validate(dict(summary='Legacy only',clarification=None,actions=[action('mode',0)]),context)['actions']
    assert not ports.writes

def test_legacy_fixture_offers_only_explicit_mode_conversion(host):
    dev,ports=host;ports.words[62][31]=0
    context=planning.inspect(dev)
    assert dict(context.controls)=={'mode':0}
    with pytest.raises(ValueError):
        planning.validate(dict(summary='Not yet available',clarification=None,actions=ACTIONS),context)
    assert not ports.writes

@pytest.mark.parametrize('other',OTHERS+edit_routes.OTHER_WRITER_FLAGS)
def test_profile_is_exclusive_and_never_opens_a_second_connection(host,monkeypatch,other):
    monkeypatch.setenv(other,'1')
    assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly):edit_routes.connect('mk2')

def test_default_old_batch_rejects_new_edit_type(host):
    dev,ports=host
    old=BatchSettingsWriter((ports.inp,ports.outp))
    try:
        with pytest.raises(ValueError):old.review_settings((DynaCabEdit(323,'position',4),))
    finally:old.close()
    assert not ports.writes

def test_changed_sound_during_ai_never_prepares_or_sends(host,monkeypatch):
    dev,ports=host
    fake_plan(monkeypatch,after=lambda:ports.words[62].__setitem__(28,1))
    with TestClient(server.app) as client:
        result=client.post('/api/plan',json=dict(prompt='Move the mic.',cabinet_source='dynacab'))
        assert result.status_code==409
        assert result.json().get('error') and 'afx3_ticket' not in result.json()
    assert not ports.writes

def test_refused_replacement_disarms_previous_native_batch(host):
    dev,ports=host
    original=dev.review_settings((DynaCabEdit(323,'position',7.5),))
    with pytest.raises(ValueError):
        dev.review_settings((DynaCabEdit(323,'mode',0),DynaCabEdit(323,'position',4)))
    with pytest.raises(ReadOnly):dev.apply_settings(original,external_audio_muted=True)
    assert not ports.writes

def test_explicit_mode_roundtrip_is_not_hidden_in_other_changes(host,monkeypatch):
    dev,ports=host
    fake_plan(monkeypatch,[action('mode',0)])
    with TestClient(server.app) as client:
        plan=prepared(client)
        assert len(plan['actions'])==1 and plan['change']['changes'][0]['after']=='Legacy'
        reviewed=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket']))
        confirmed=client.post('/api/axefx3/edit/confirm',json=transition_body(reviewed.json(),True))
        result=client.post('/api/axefx3/edit/send',json=transition_body(confirmed.json(),True))
        assert result.status_code==200,result.text
        assert result.json()['sent']==1 and ports.words[62][31]==0

def test_unsupported_source_enum_refuses_before_planner(host,monkeypatch):
    dev,ports=host
    monkeypatch.setattr(server.planner,'plan',lambda *a,**k:pytest.fail('No AI'))
    with TestClient(server.app) as client:
        assert client.post('/api/plan',json=dict(prompt='Cab',cabinet_source='guessed_ir')).status_code==422
    assert not ports.writes
