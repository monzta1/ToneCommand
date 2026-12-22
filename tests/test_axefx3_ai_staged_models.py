"""Synthetic ordinary AI/SEND for an explicit current-scene bypass stage."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_planning as planning,edit_routes
from devices.axefx3.staged_model_writer import StagedModelWriter
from fm9.device import ReadOnly
from tests.test_axefx3_staged_model import StagedPorts
from tests.test_axefx3_ai_models import ACTION,reset_body
from tests.test_axefx3_settings_planning import transition_body


FLAG='TONECOMMAND_AXEFX3_AI_STAGED_MODELS_3302'
OTHER_AI=('TONECOMMAND_AXEFX3_AI_3302','TONECOMMAND_AXEFX3_AI_TRANSITIONS_3302','TONECOMMAND_AXEFX3_AI_MODELS_3302')


@pytest.fixture
def live_host(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.staged_model_writer.time.sleep',lambda _:None)
    for flag in (*OTHER_AI,*edit_routes.OTHER_WRITER_FLAGS): monkeypatch.delenv(flag,raising=False)
    monkeypatch.setenv(FLAG,'1')
    ports=StagedPorts()
    dev=StagedModelWriter((ports.inp,ports.outp))
    monkeypatch.setattr(server,'device_context',lambda:SimpleNamespace(kind='axefx3',adapter=dev))
    monkeypatch.setattr(server,'device_target',lambda:('axefx3',[]))
    monkeypatch.setattr(server,'_gig_mode',{'on':False})
    monkeypatch.setattr(server,'_profile',{'loaded':None})
    monkeypatch.setattr(server,'_plan_revisions',{})
    server._afx3_edit_workflow.discard()
    try: yield dev,ports
    finally:
        server._afx3_edit_workflow.discard();dev.close()


def fake_plan(monkeypatch,after=None,question=None):
    def plan(prompt,state,reference,**kwargs):
        assert kwargs['schema']==planning.MODEL_SCHEMA
        assert 'first bypasses an active amp' in reference and 'Bypass is not audio mute' in kwargs['system']
        assert 'Existing bypass and Level remain' not in reference
        result=kwargs['validate'](dict(summary='One explicit staged reset',clarification=question,actions=[deepcopy(ACTION)]))
        if after: after()
        return dict(result,backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',plan)


def test_typed_active_request_review_and_confirm_read_only_then_exact_stage_send(live_host,monkeypatch):
    dev,ports=live_host
    fake_plan(monkeypatch)
    before=dev.capture().data()
    maps=deepcopy(ports.maps)
    with TestClient(server.app) as client:
        p=client.post('/api/plan',json={'prompt':'Replace current Amp A with Brit 800 defaults, bypass it first, preserve everything else'})
        assert p.status_code==200,p.text
        plan=p.json()
        assert plan['change']['amp_bypass_staging'] and plan['change']['before']=='Double Verb Vibrato'
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket']))
        confirm=client.post('/api/axefx3/edit/confirm',json=reset_body(review.json()))
        assert confirm.status_code==200,confirm.text
        assert not ports.stages and not ports.model_sets and not ports.recalls
        out=client.post('/api/axefx3/edit/send',json=reset_body(confirm.json()))
        assert out.status_code==200,out.text
        assert out.json()['verified'] and out.json()['scene_maps_checked'] and not out.json()['stored']
        repeat=client.post('/api/axefx3/edit/send',json=reset_body(confirm.json()))
        assert repeat.status_code==409
    assert len(ports.stages)==len(ports.model_sets)==1 and len(ports.recalls)==40
    after=dev.capture().data()
    after['bulk']['58'][:142]=before['bulk']['58'][:142]
    next(b for b in after['status'] if b['effect_id']==58)['bypassed']=False
    assert after==before and all(ports.maps[n]==maps[n] for n in range(1,8))


def test_legacy_generic_consent_does_not_authorize_active_stage(live_host,monkeypatch):
    _,ports=live_host
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        plan=client.post('/api/plan',json={'prompt':'Use Brit 800'}).json()
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket'])).json()
        out=client.post('/api/axefx3/edit/confirm',json=transition_body(review,True))
        assert out.status_code==409
    assert not ports.stages and not ports.model_sets and not ports.recalls


def test_questions_and_late_baseline_changes_never_stage(live_host,monkeypatch):
    _,ports=live_host
    with TestClient(server.app) as client:
        fake_plan(monkeypatch,question='This replaces shared Amp A voicing; is that your intention?')
        out=client.post('/api/plan',json={'prompt':'Use Brit 800'})
        assert out.status_code==200 and not out.json()['actions']
        fake_plan(monkeypatch,after=lambda:ports.words[201].__setitem__(0,ports.words[201][0]-1))
        out=client.post('/api/plan',json={'prompt':'Use Brit 800'})
        assert out.status_code==409
    assert not ports.stages and not ports.recalls


@pytest.mark.parametrize('fault',['loud','modifier','source','channel'])
def test_unqualified_active_context_never_offers_models_or_auto_stages(live_host,fault):
    dev,ports=live_host
    if fault=='loud': ports.words[58][21]=round(.8*65534)
    if fault=='modifier': ports.words[3][8:10]=[58,0]
    if fault=='source': ports.words[58][0]=200
    if fault=='channel': ports.maps[0][58][0]=1
    context=planning.inspect(dev)
    assert context.staged_models and not context.models
    with pytest.raises(ValueError): planning.validate(dict(summary='No reset',clarification=None,actions=[ACTION]),context)
    assert not ports.stages and not ports.model_sets and not ports.recalls


@pytest.mark.parametrize('field',['amp_bypass_staging','amp_staged','acknowledge_channel_reset','stage','engage_after'])
def test_model_cannot_self_authorize_or_change_staging_contract(live_host,field):
    dev,ports=live_host
    context=planning.inspect(dev)
    with pytest.raises(ValueError):
        planning.validate(dict(summary='Refuse',clarification=None,actions=[dict(ACTION,**{field:True})]),context)
    assert not ports.stages and not ports.recalls


def test_streaming_twin_uses_same_read_only_staged_preparation(live_host,monkeypatch):
    _,ports=live_host
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        out=client.post('/api/plan/stream',json={'prompt':'Use Brit 800, bypassing Amp A first'})
        assert out.status_code==200 and 'amp_bypass_staging' in out.text and 'event: plan' in out.text
    assert not ports.stages and not ports.model_sets and not ports.recalls


@pytest.mark.parametrize('flag',[*OTHER_AI,*edit_routes.OTHER_WRITER_FLAGS])
def test_new_optin_cannot_overlap_any_older_writer(live_host,monkeypatch,flag):
    monkeypatch.setenv(flag,'1')
    assert edit_routes.configured_writer() is None
    with pytest.raises(ReadOnly): edit_routes.connect('mk2')


def test_no_default_or_mk1_promotion(live_host,monkeypatch):
    assert edit_routes.configured_writer() is StagedModelWriter
    with pytest.raises(ReadOnly): edit_routes.connect('mk1')
    monkeypatch.delenv(FLAG)
    assert edit_routes.configured_writer() is None


def test_planner_receives_verified_current_model_bypass_and_independent_level(live_host):
    dev,ports=live_host
    context=planning.inspect(dev)
    assert context.model_state==('Double Verb Vibrato',False,-12)
    note=planning.plan_note(context)
    assert 'Current verified Amp1/A: Double Verb Vibrato; bypassed=False; Level=-12 dB' in note
    assert not ports.stages and not ports.model_sets and not ports.recalls
