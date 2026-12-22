"""Synthetic exact-fixture extension, not a native qualification claim."""
import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_map as mapping, settings_planning as planning
from devices.axefx3.settings_writer import SettingsWriter, SettingEdit
from devices.axefx3.current_writer import BYPASS_IDS, TransitionEdit
from fm9.device import ReadOnly
from tests.test_axefx3_settings_writer import SettingsPorts
from tests.test_axefx3_settings_planning import transition_body, live_host, fake_plan


@pytest.fixture
def device(monkeypatch):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.settings_writer.time.sleep',lambda _:None)
    ports=SettingsPorts()
    ports.words[58][0]=4
    ports.words[58][21]=44563
    dev=SettingsWriter((ports.inp,ports.outp))
    try: yield dev,ports
    finally: dev.close()


@pytest.mark.parametrize('pid',[11,13])
def test_exact_doubleverb_setting_once_and_complete_preservation(device,pid):
    dev,ports=device
    before=dev.capture().data()
    review=dev.review_setting(SettingEdit(323,'DISTORT',pid,5.6))
    assert review.preview()['model']=='Double Verb Vibrato' and not ports.writes
    result=dev.apply_setting(review,external_audio_muted=True)
    assert result==dict(verified=True,sent=True,stored=False) and len(ports.writes)==1
    after=dev.capture().data()
    after['bulk']['58'][{11:1,13:3}[pid]]=before['bulk']['58'][{11:1,13:3}[pid]]
    assert after==before


@pytest.mark.parametrize('fault',['model','level','bypass','channel','modifier',
    'model_modifier','level_modifier','delta'])
def test_new_fixture_does_not_inherit_other_contexts(device,fault):
    dev,ports=device
    if fault=='model': ports.words[58][0]=15
    if fault=='level': ports.words[58][21]+=1
    if fault=='bypass': ports.status[58][1]=True
    if fault=='channel': ports.status[58][0]=1
    if fault=='modifier': ports.words[3][8:10]=[58,1]
    if fault=='model_modifier': ports.words[3][8:10]=[58,0]
    if fault=='level_modifier': ports.words[3][8:10]=[58,21]
    with pytest.raises(ReadOnly):
        dev.review_setting(SettingEdit(323,'DISTORT',11,7 if fault=='delta' else 5.6))
    assert not ports.writes


def test_planner_exposes_qualified_scalar_only_and_same_delta_bound(device):
    dev,ports=device
    context=planning.inspect(dev)
    entries={row[1]:row for row in context.entries if row[0]=='DISTORT'}
    assert set(entries)=={11,13} and all(row[5:7]==(4,6) for row in entries.values())
    assert not context.transitions and not context.models and not ports.writes
    action=dict(kind='set_param',block='amp',instance=1,param='DISTORT_DRIVE',value=5.6,reason='Preserving gain')
    assert planning.validate(dict(summary='A little more gain',clarification=None,actions=[action]),context)['actions']
    with pytest.raises(ValueError):
        planning.validate(dict(summary='Too much',clarification=None,actions=[dict(action,value=6.1)]),context)


def test_default_model_and_bypass_metadata_stay_bassguy(device):
    assert mapping.FIXTURES['DISTORT'].required_words==((0,0),)
    assert 58 not in BYPASS_IDS
    with pytest.raises(ValueError): TransitionEdit(323,1,'bypass',True,58)


def test_altered_model_between_review_and_send_refuses_without_set(device):
    dev,ports=device
    review=dev.review_setting(SettingEdit(323,'DISTORT',11,5.6))
    ports.words[58][0]=0
    with pytest.raises(ReadOnly): dev.apply_setting(review,external_audio_muted=True)
    assert not ports.writes


def test_ordinary_typed_plan_review_confirm_send_reuses_same_writer(live_host,monkeypatch):
    dev,ports=live_host
    ports.words[58][0]=4
    ports.words[58][21]=44563
    before=dev.capture().data()
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        plan=client.post('/api/plan',json={'prompt':'A little more gain, preserve the current Double Verb model'}).json()
        assert plan['change']['model']=='Double Verb Vibrato'
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket'])).json()
        confirm=client.post('/api/axefx3/edit/confirm',json=transition_body(review,True)).json()
        assert not ports.writes
        out=client.post('/api/axefx3/edit/send',json=transition_body(confirm,True))
        assert out.status_code==200,out.text
        assert out.json()['verified'] and not out.json()['stored'] and len(ports.writes)==1
    after=dev.capture().data()
    after['bulk']['58'][1]=before['bulk']['58'][1]
    assert after==before
