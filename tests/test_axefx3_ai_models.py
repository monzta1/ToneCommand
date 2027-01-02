"""Ordinary AI model caller, independent fake MIDI/provider and reset consent."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_planning as planning,edit_routes
from devices.axefx3.model_writer import ModelCurrentWriter
from devices.axefx3.settings_writer import SettingEdit
from fm9.device import ReadOnly
from tests.test_axefx3_model_writer import ModelPorts
from tests.test_axefx3_settings_planning import transition_body


ACTION=dict(kind='set_type',block='amp',instance=1,type_name='Brit 800 2204 High',reason='Replace shared Amp A voicing explicitly')
MODEL_FLAG='TONECOMMAND_AXEFX3_AI_MODELS_3302'


@pytest.fixture
def live_host(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.model_writer.time.sleep',lambda _:None)
    for flag in ('TONECOMMAND_AXEFX3_AI_3302','TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302',*edit_routes.OTHER_WRITER_FLAGS):
        monkeypatch.delenv(flag,raising=False)
    monkeypatch.setenv(MODEL_FLAG,'1')
    ports=ModelPorts()
    dev=ModelCurrentWriter((ports.inp,ports.outp))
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


def fake_plan(monkeypatch,after=None,question=None):
    def plan(prompt,state,reference,**kwargs):
        assert 'replaces all Amp A voicing' in reference
        assert kwargs['schema']==planning.MODEL_SCHEMA
        assert 'leaves the amp bypassed' in kwargs['system']
        result=kwargs['validate'](dict(summary='One explicit shared-channel reset',clarification=question,actions=[deepcopy(ACTION)]))
        if after: after()
        return dict(result,backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',plan)


def prepare(client,monkeypatch):
    fake_plan(monkeypatch)
    r=client.post('/api/plan',json={'prompt':'Replace shared Amp A with the measured Brit 800'})
    assert r.status_code==200,r.text
    return r.json()


def reset_body(view,consent=True):
    body=transition_body(view,True)
    if consent is not None: body['acknowledge_channel_reset']=consent
    return body


@pytest.mark.parametrize('flag,writer',[
    ('TONECOMMAND_AXEFX3_AI_3302',edit_routes.SettingsWriter),
    ('TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302',edit_routes.CurrentSoundWriter),
    ('TONECOMMAND_AXEFX3_AI_MODELS_3302',edit_routes.ModelCurrentWriter),
    ('TONECOMMAND_AXEFX3_AI_STAGED_MODELS_3302',edit_routes.StagedModelWriter)])
@pytest.mark.parametrize('action',[ACTION,dict(kind='set_bypass',block='chorus',instance=1,bypassed=False),
    dict(kind='set_scene',value=2),dict(kind='set_param',block='amp',instance=1,param='DISTORT_DRIVE',value=5.5)])
def test_ai_prepare_requires_planner_and_never_touches_ports(live_host,monkeypatch,flag,writer,action):
    _,ports=live_host
    for selected in ('TONECOMMAND_AXEFX3_AI_3302','TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302',
            'TONECOMMAND_AXEFX3_AI_MODELS_3302','TONECOMMAND_AXEFX3_AI_STAGED_MODELS_3302'):
        monkeypatch.delenv(selected,raising=False)
    monkeypatch.setenv(flag,'1')
    # Selection alone must refuse, before invoking any method on this object.
    dev=object.__new__(writer)
    monkeypatch.setattr(server,'device_context',lambda:SimpleNamespace(kind='axefx3',adapter=dev))
    before=deepcopy(ports.sent)
    with TestClient(server.app) as client:
        result=client.post('/api/axefx3/edit/prepare',json=dict(actions=[action],expected_preset=323,expected_scene=1))
    assert result.status_code==409 and 'request field' in result.json()['error']
    assert ports.sent==before and not ports.model_sets and not ports.recalls


def test_real_routes_typed_plan_review_explicit_reset_confirm_send_preserve_maps(live_host,monkeypatch):
    dev,ports=live_host
    fake_plan(monkeypatch)
    before=dev.capture().data()
    maps=deepcopy(ports.maps)
    with TestClient(server.app) as client:
        r=client.post('/api/plan',json={'prompt':'Replace the bypassed Amp A with the measured Brit 800; preserve everything else'})
        assert r.status_code==200,r.text
        plan=r.json()
        assert plan['change']['model_reset'] and plan['change']['leaves_bypassed']
        assert 'replaces Amp A voicing' in plan['warning'] and not plan['values']
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket']))
        assert review.status_code==200,review.text
        confirm=client.post('/api/axefx3/edit/confirm',json=reset_body(review.json()))
        assert confirm.status_code==200,confirm.text
        assert not ports.model_sets and not ports.recalls and not ports.writes
        result=client.post('/api/axefx3/edit/send',json=reset_body(confirm.json()))
        assert result.status_code==200,result.text
        assert result.json()['verified'] and result.json()['scene_maps_checked'] and not result.json()['stored']
        repeat=client.post('/api/axefx3/edit/send',json=reset_body(confirm.json()))
        assert repeat.status_code==409
    assert len(ports.model_sets)==1 and len(ports.recalls)==16 and ports.maps==maps
    after=dev.capture().data()
    assert after['bulk']['58'][0]==14
    after['bulk']['58'][:142]=before['bulk']['58'][:142]
    assert after==before


@pytest.mark.parametrize('consent',[None,False,1,'true'])
def test_generic_target_and_mute_cannot_authorize_model_reset(live_host,monkeypatch,consent):
    _,ports=live_host
    with TestClient(server.app) as client:
        plan=prepare(client,monkeypatch)
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan))
        result=client.post('/api/axefx3/edit/confirm',json=reset_body(review.json(),consent))
        assert result.status_code in (409,422),result.text
    assert not ports.model_sets and not ports.recalls


def test_send_requires_reset_ack_again_and_no_matching_model_reset_is_sent(live_host,monkeypatch):
    _,ports=live_host
    with TestClient(server.app) as client:
        plan=prepare(client,monkeypatch)
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan)).json()
        confirm=client.post('/api/axefx3/edit/confirm',json=reset_body(review)).json()
        result=client.post('/api/axefx3/edit/send',json=reset_body(confirm,None))
        assert result.status_code==409 and not ports.model_sets and not ports.recalls
        ports.words[58][0]=14
        plan=prepare(client,monkeypatch)
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan)).json()
        confirm=client.post('/api/axefx3/edit/confirm',json=reset_body(review)).json()
        result=client.post('/api/axefx3/edit/send',json=reset_body(confirm))
        assert result.status_code==200 and result.json()['verified'] and not result.json()['sent']
    assert not ports.model_sets and not ports.recalls


@pytest.mark.parametrize('change',[{'type_name':'Double Verb Vibrato'},{'type_name':'Brit 800'},
    {'type_name':'NAM'},{'type_name':14},{'block':'cab'},{'instance':2},{'instance':True},
    {'value':14},{'param':'DISTORT_DRIVE'},{'bypassed':False},{'bank':1},{'arbitrary':True},
    {'reason':None},{'kind':'store'}])
def test_raw_model_scope_refused_before_review(live_host,change):
    dev,ports=live_host
    context=planning.inspect(dev)
    with pytest.raises((ReadOnly,ValueError,TypeError)):
        planning.validate(dict(summary='Refuse',clarification=None,actions=[dict(ACTION,**change)]),context)
    assert not ports.model_sets and not ports.recalls


@pytest.mark.parametrize('fault',['active','channel','model','loud','modifier'])
def test_unqualified_model_is_not_offered_or_auto_staged(live_host,fault):
    dev,ports=live_host
    if fault=='active': ports.maps[0][58][1]=False
    if fault=='channel': ports.maps[0][58][0]=1
    if fault=='model': ports.words[58][0]=4
    if fault=='loud': ports.words[58][21]=round(.8*65534)
    if fault=='modifier': ports.words[3][8:10]=[58,0]
    context=planning.inspect(dev)
    assert context.transitions and not context.models and planning.schema_for(context)==planning.TRANSITION_SCHEMA
    with pytest.raises(ValueError):
        planning.validate(dict(summary='No reset',clarification=None,actions=[ACTION]),context)
    assert not ports.model_sets and not ports.recalls and not ports.bypasses and not ports.writes


def test_late_changed_baseline_refuses_and_question_authorizes_nothing(live_host,monkeypatch):
    _,ports=live_host
    with TestClient(server.app) as client:
        fake_plan(monkeypatch,after=lambda:ports.words[200].__setitem__(0,ports.words[200][0]-1))
        result=client.post('/api/plan',json={'prompt':'Use Brit 800'})
        assert result.status_code==409,result.text
        fake_plan(monkeypatch,question='This resets shared Amp A voicing; is that what you want?')
        result=client.post('/api/plan',json={'prompt':'Use Brit 800'})
        assert result.status_code==200 and not result.json()['actions']
    assert not ports.model_sets and not ports.recalls


def test_streaming_twin_uses_same_model_scope(live_host,monkeypatch):
    _,ports=live_host
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        result=client.post('/api/plan/stream',json={'prompt':'Replace bypassed Amp A with Brit 800'})
        assert result.status_code==200 and 'event: plan' in result.text and 'model_reset' in result.text
    assert not ports.model_sets and not ports.recalls


@pytest.mark.parametrize('flag',['TONECOMMAND_AXEFX3_AI_3302','TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302',*edit_routes.OTHER_WRITER_FLAGS])
def test_optins_never_overlap_or_open_fallback_ports(live_host,monkeypatch,flag):
    monkeypatch.setenv(flag,'1')
    assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly): edit_routes.connect('mk2')


def test_new_optin_never_promotes_default_or_mk1(live_host,monkeypatch):
    assert edit_routes.configured_writer() is ModelCurrentWriter
    with pytest.raises(ReadOnly): edit_routes.connect('mk1')
    monkeypatch.delenv(MODEL_FLAG)
    assert edit_routes.configured_writer() is None


def test_new_model_does_not_inherit_unmeasured_amp_scalar_rights(live_host):
    dev,ports=live_host
    ports.words[58][0]=14
    # Brit Gain/Mid now have their own separate qualification at exactly the
    # retained -12 dB word. A model selection alone cannot grant that context.
    ports.words[58][21]+=1
    context=planning.inspect(dev)
    assert context.models and not any(e[0]=='DISTORT' for e in context.entries)
    with pytest.raises(ReadOnly): dev.review_setting(SettingEdit(323,'DISTORT',11,5.5))
    assert not ports.writes and not ports.model_sets and not ports.recalls
