"""Registered 33.02 review stages with independent fake ports, never native MIDI."""
from copy import deepcopy
from itertools import combinations
import pytest
from fastapi.testclient import TestClient
import server
from devices.axefx3 import edit_routes
from devices.axefx3.adapter import ReadOnlyRegistry
from devices.axefx3.release3302_amp_writer import Release3302AmpWriter
from tests.test_axefx3_3302_amp_writer import device

FLAGS = ('TONECOMMAND_AXEFX3_REVIEWED_AMP', 'TONECOMMAND_AXEFX3_REVIEWED_AMP_BETA5',
    'TONECOMMAND_AXEFX3_REVIEWED_AMP_3302')

@pytest.mark.parametrize('param,value', [('DISTORT_DRIVE', 3.3), ('DISTORT_MID', 5.6)])
def test_full_review_path_with_exact_writer_once_only(device, monkeypatch, param, value):
    dev, ports = device
    for flag in FLAGS:
        monkeypatch.delenv(flag, raising=False)
    monkeypatch.setenv(FLAGS[-1], '1')
    monkeypatch.setattr(server, '_context', server.DeviceContext('axefx3', ReadOnlyRegistry(), dev, 'Axe-Fx III'))
    monkeypatch.setattr(server, '_selected_kind', {'kind': 'axefx3'})
    monkeypatch.setattr(server, '_gig_mode', {'on': False})
    monkeypatch.setattr(server, '_plan_revisions', {})
    flow = server._afx3_edit_workflow
    flow.discard()
    client = TestClient(server.app)
    try:
        assert edit_routes.configured_writer() is Release3302AmpWriter
        assert client.get('/api/axefx3/edit/state').json()['available']
        response = client.post('/api/axefx3/edit/prepare', json=dict(actions=[dict(kind='set_param',
            block='amp', param=param, value=value)], expected_preset=329, expected_scene=1))
        assert response.status_code == 200, response.text
        view = response.json()
        for stage in ('review', 'confirm', 'send'):
            payload = {key: deepcopy(view[key]) for key in ('token', 'actions', 'plan_digest', 'expected_preset', 'expected_scene')}
            if stage != 'review':
                payload.update(target_confirmed=True, external_audio_muted=True)
            if stage == 'send':
                assert not ports.writes
            response = client.post('/api/axefx3/edit/' + stage, json=payload)
            assert response.status_code == 200, response.text
            if stage != 'send':
                view = response.json()
        assert response.json()['verified'] and response.json()['stored'] is False
        assert len(ports.writes) == 1
        assert client.post('/api/axefx3/edit/send', json=payload).status_code == 409
        assert len(ports.writes) == 1
    finally:
        client.close()
        flow.discard()

@pytest.mark.parametrize('pair', list(combinations(FLAGS, 2)))
def test_conflicting_flags_refuse_without_ports(monkeypatch, pair):
    for flag in FLAGS:
        monkeypatch.delenv(flag, raising=False)
    for flag in pair:
        monkeypatch.setenv(flag, '1')
    from fm9.device import ReadOnly
    with pytest.raises(ReadOnly):
        edit_routes.connect('mk2')


def test_new_flag_never_promotes_mk1(monkeypatch):
    for flag in FLAGS:
        monkeypatch.delenv(flag, raising=False)
    monkeypatch.setenv(FLAGS[-1], '1')
    from fm9.device import ReadOnly
    with pytest.raises(ReadOnly, match='MK2'):
        edit_routes.connect('mk1')
