"""Measured active context is scalar permission, never Amp engage permission."""
import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_map as mapping, settings_planning as planning
from devices.axefx3.settings_writer import SettingEdit
from devices.axefx3.current_writer import BYPASS_IDS,TransitionEdit
from fm9.device import ReadOnly
from tests.test_axefx3_brit800_settings import device
from tests.test_axefx3_settings_planning import live_host,fake_plan,transition_body


@pytest.mark.parametrize('bypassed',[False,True])
@pytest.mark.parametrize('pid',[11,13])
def test_each_scalar_retains_both_independently_qualified_states(device,bypassed,pid):
    dev,ports=device
    ports.status[58][1]=bypassed
    before=dev.capture().data()
    review=dev.review_setting(SettingEdit(323,'DISTORT',pid,5.6))
    assert review.preview()['model']=='Brit 800 2204 High' and not ports.writes
    assert dev.apply_setting(review,external_audio_muted=True)['verified']
    after=dev.capture().data()
    after['bulk']['58'][{11:1,13:3}[pid]]=before['bulk']['58'][{11:1,13:3}[pid]]
    assert after==before and len(ports.writes)==1 and ports.status[58][1] is bypassed


def test_active_context_does_not_authorize_engage_model_or_extra_scalars(device):
    dev,ports=device
    ports.status[58][1]=False
    context=planning.inspect(dev)
    assert {e[1] for e in context.entries if e[0]=='DISTORT'}=={11,13}
    assert not context.transitions and not context.models and not ports.writes
    assert 58 not in BYPASS_IDS and mapping.FIXTURES['DISTORT'].required_words==((0,0),)
    with pytest.raises(ValueError):TransitionEdit(323,1,'bypass',False,58)


@pytest.mark.parametrize('bypassed',[False,True])
def test_bypass_changed_after_review_refuses_without_set(device,bypassed):
    dev,ports=device
    ports.status[58][1]=bypassed
    review=dev.review_setting(SettingEdit(323,'DISTORT',11,5.6))
    ports.status[58][1]=not bypassed
    with pytest.raises(ReadOnly):dev.apply_setting(review,external_audio_muted=True)
    assert not ports.writes


def test_actual_stage_owner_retains_active_amp_and_one_scalar(live_host,monkeypatch):
    dev,ports=live_host
    ports.words[58][0],ports.words[58][21]=14,44563
    ports.status[58][1]=False
    before=dev.capture().data()
    fake_plan(monkeypatch)
    with TestClient(server.app) as client:
        plan=client.post('/api/plan',json={'prompt':'A little more active Brit Gain, keep the rest'}).json()
        assert plan['change']['model']=='Brit 800 2204 High'
        review=client.post('/api/axefx3/edit/review',json=transition_body(plan['afx3_ticket'])).json()
        confirm=client.post('/api/axefx3/edit/confirm',json=transition_body(review,True)).json()
        assert not ports.writes
        out=client.post('/api/axefx3/edit/send',json=transition_body(confirm,True))
        assert out.status_code==200 and out.json()['verified'] and not out.json()['stored']
    after=dev.capture().data()
    after['bulk']['58'][1]=before['bulk']['58'][1]
    assert after==before and len(ports.writes)==1 and ports.status[58][1] is False
