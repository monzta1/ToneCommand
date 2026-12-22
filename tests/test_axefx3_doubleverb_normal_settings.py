"""Synthetic active clean-voice extension; native evidence is separate."""
import pytest
from fastapi.testclient import TestClient
import server
from devices.axefx3 import settings_map as mapping,settings_planning as planning
from devices.axefx3.settings_writer import SettingsWriter,SettingEdit
from devices.axefx3.current_writer import BYPASS_IDS,TransitionEdit
from fm9.device import ReadOnly
from tests.test_axefx3_settings_writer import SettingsPorts
from tests.test_axefx3_settings_planning import live_host,fake_plan,transition_body


@pytest.fixture
def device(monkeypatch):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.settings_writer.time.sleep',lambda _:None)
    ports=SettingsPorts()
    ports.words[58][0],ports.words[58][21]=225,44563
    ports.status[58][1]=False
    dev=SettingsWriter((ports.inp,ports.outp))
    try:yield dev,ports
    finally:dev.close()


@pytest.mark.parametrize('pid',[11,13])
def test_exact_clean_voice_scalar_and_matching_noop_preserve_every_other_word(device,pid):
    dev,ports=device;before=dev.capture().data()
    edit=SettingEdit(323,'DISTORT',pid,5.6)
    review=dev.review_setting(edit)
    assert review.preview()['model']=='Double Verb Normal' and not ports.writes
    assert dev.apply_setting(review,external_audio_muted=True)==dict(verified=True,sent=True,stored=False)
    after=dev.capture().data();after['bulk']['58'][{11:1,13:3}[pid]]=before['bulk']['58'][{11:1,13:3}[pid]]
    assert after==before and len(ports.writes)==1 and ports.status[58][1] is False
    assert not dev.apply_setting(dev.review_setting(edit),external_audio_muted=True)['sent']
    assert len(ports.writes)==1


@pytest.mark.parametrize('fault',['model','level','bypass','channel','modifier','model_modifier','level_modifier','delta'])
def test_unqualified_clean_context_never_writes(device,fault):
    dev,ports=device
    if fault=='model':ports.words[58][0]=226
    if fault=='level':ports.words[58][21]+=1
    if fault=='bypass':ports.status[58][1]=True
    if fault=='channel':ports.status[58][0]=1
    if fault=='modifier':ports.words[3][8:10]=[58,1]
    if fault=='model_modifier':ports.words[3][8:10]=[58,0]
    if fault=='level_modifier':ports.words[3][8:10]=[58,21]
    with pytest.raises(ReadOnly):dev.review_setting(SettingEdit(323,'DISTORT',11,7 if fault=='delta' else 5.6))
    assert not ports.writes


def test_only_measured_gain_mid_and_one_unit_window_are_offered(device):
    dev,ports=device;context=planning.inspect(dev)
    amp=[entry for entry in context.entries if entry[0]=='DISTORT']
    assert {e[1] for e in amp}=={11,13} and all(e[5:7]==(4,6) for e in amp)
    assert not context.transitions and not context.models and not ports.writes
    assert mapping.FIXTURES['DISTORT'].required_words==((0,0),) and 58 not in BYPASS_IDS
    with pytest.raises(ValueError):TransitionEdit(323,1,'bypass',False,58)


@pytest.mark.parametrize('word,value',[(0,4),(21,44564)])
def test_dependency_changed_after_review_refuses_without_set(device,word,value):
    dev,ports=device;review=dev.review_setting(SettingEdit(323,'DISTORT',11,5.6))
    ports.words[58][word]=value
    with pytest.raises(ReadOnly):dev.apply_setting(review,external_audio_muted=True)
    assert not ports.writes


def test_real_route_owner_uses_the_same_scalar_review_and_send(live_host,monkeypatch):
    dev,ports=live_host
    ports.words[58][0],ports.words[58][21]=225,44563;ports.status[58][1]=False
    before=dev.capture().data();fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        reply=client.post('/api/plan',json={'prompt':'A little more Gain on the active Double Verb Normal, preserve the rest'})
        assert reply.status_code==200,reply.text
        plan=reply.json();assert plan['change']['model']=='Double Verb Normal'
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket'])).json()
        confirm=client.post('/api/axefx3/edit/confirm',json=transition_body(review,True)).json()
        assert not ports.writes
        response=client.post('/api/axefx3/edit/send',json=transition_body(confirm,True))
        assert response.status_code==200 and response.json()['verified'] and not response.json()['stored']
    after=dev.capture().data();after['bulk']['58'][1]=before['bulk']['58'][1]
    assert after==before and len(ports.writes)==1 and ports.status[58][1] is False
