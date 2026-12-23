"""One existing Small Room can be adjusted without changing its bypass state."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_writer as writer
from fm9.device import ReadOnly
from tests.test_axefx3_settings_writer import device
from tests.test_axefx3_settings_planning import live_host, transition_body


@pytest.mark.parametrize('bypassed', [False, True])
@pytest.mark.parametrize('pid,value', [(11, 2.0), (0, 20.0)])
def test_active_or_bypassed_reverb_one_scalar_preserves_every_other_surface(device, bypassed, pid, value):
    dev, ports = device
    ports.status[66][1] = bypassed
    before = dev.capture().data()
    edit = writer.SettingEdit(323, 'REVERB', pid, value)
    review = dev.review_setting(edit)
    assert not ports.writes
    result = dev.apply_setting(review, external_audio_muted=True)
    assert result == dict(verified=True, sent=True, stored=False)
    assert ports.writes == [edit.frame()]
    after = dev.capture().data()
    after['bulk']['66'][edit.row.word] = before['bulk']['66'][edit.row.word]
    assert after == before
    assert not any(frame[5:8] == [1, 36, 0] for frame in ports.sent)


@pytest.mark.parametrize('fault', ['model', 'channel', 'modifier', 'bypass'])
def test_active_reverb_changed_review_is_refused_without_write(device, fault):
    dev, ports = device
    ports.status[66][1] = False
    review = dev.review_setting(writer.SettingEdit(323, 'REVERB', 0, 20))
    if fault == 'model':
        ports.words[66][0] = 1
    elif fault == 'channel':
        ports.status[66][0] = 1
    elif fault == 'modifier':
        ports.words[3][8:10] = [66, 13]
    else:
        ports.status[66][1] = True
    with pytest.raises((ReadOnly, ValueError)):
        dev.apply_setting(review, external_audio_muted=True)
    assert not ports.writes


@pytest.mark.parametrize('fault', ['ignore', 'other_channel', 'other_block', 'bypass'])
def test_active_reverb_uncertainty_still_latches_and_never_retries(device, fault):
    dev, ports = device
    ports.status[66][1] = False
    review = dev.review_setting(writer.SettingEdit(323, 'REVERB', 0, 20))
    ports.behavior = fault
    with pytest.raises(writer.SettingsReadbackError):
        dev.apply_setting(review, external_audio_muted=True)
    assert dev._uncertain and len(ports.writes) == 1
    with pytest.raises(ReadOnly):
        dev.review_setting(writer.SettingEdit(323, 'REVERB', 0, 21))


def test_more_active_reverb_reaches_existing_ai_review_and_send(live_host, monkeypatch):
    dev, ports = live_host
    ports.status[66][1] = False
    before = dev.capture().data()
    action = dict(kind='set_param', block='reverb', instance=1,
                  param='REVERB_MIX', value=20, reason='A little more existing room')

    def plan(prompt, state, reference, **kwargs):
        assert 'REVERB_MIX' in reference
        raw = dict(summary='More existing room; preserve bypass', clarification=None,
                   actions=[deepcopy(action)])
        return dict(kwargs['validate'](raw), backend='isolated-fake', model='test', attempts=[])

    monkeypatch.setattr(server.planner, 'plan', plan)
    with TestClient(server.app) as client:
        response = client.post('/api/plan', json={'prompt': 'Give the active reverb a little more mix; change nothing else'})
        assert response.status_code == 200, response.text
        proposal = response.json()
        assert proposal['actions'][0]['param'] == 'REVERB_MIX'
        assert not ports.writes
        response = client.post('/api/axefx3/edit/review', json=transition_body(proposal['afx3_ticket']))
        assert response.status_code == 200, response.text
        response = client.post('/api/axefx3/edit/confirm', json=transition_body(response.json(), True))
        assert response.status_code == 200, response.text
        payload = transition_body(response.json(), True)
        response = client.post('/api/axefx3/edit/send', json=payload)
        assert response.status_code == 200, response.text
        assert response.json()['verified'] and response.json()['stored'] is False
        assert client.post('/api/axefx3/edit/send', json=payload).status_code == 409
    assert len(ports.writes) == 1 and ports.writes[0][8:12] == [66, 0, 13, 0]
    after = dev.capture().data()
    after['bulk']['66'][13] = before['bulk']['66'][13]
    assert after == before
