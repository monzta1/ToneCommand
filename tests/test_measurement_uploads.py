"""Synthetic, non-musical PCM and fake ports only. No user audio or writes."""
import base64
import io
import json
from pathlib import Path
import threading
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

import server
from fm9 import measure, measurement_uploads as U


def wav_bytes(rate=48000, channels=2, width=2, seconds=1.1, frequency=500, level=.1):
    t = np.arange(int(rate * seconds)) / rate
    x = (level * np.sin(2 * np.pi * frequency * t) * 32767).astype('<i2')
    raw = np.repeat(x[:, None], channels, axis=1).tobytes() if width == 2 else bytes(len(x) * channels * width)
    with io.BytesIO() as data:
        with wave.open(data, 'wb') as w:
            w.setnchannels(channels); w.setsampwidth(width); w.setframerate(rate); w.writeframes(raw)
        return data.getvalue()


def body(data):
    return dict(data=base64.b64encode(data).decode('ascii'), authorized=True)


@pytest.fixture
def client(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('No device, planner, capture or path reads in upload workflow')
    monkeypatch.setattr(server, '_measurement_uploads', U.Uploads())
    monkeypatch.setattr(server, 'get_fm9', forbidden)
    monkeypatch.setattr(server.planner, 'plan', forbidden)
    monkeypatch.setattr(server.sound_check, 'capture_scenes', forbidden)
    return TestClient(server.app)


def test_stream_and_path_use_the_same_engine_without_changing_old_path_contract(tmp_path):
    data = wav_bytes()
    path = tmp_path/'signal.wav'; path.write_bytes(data)
    old = measure.measure(path).as_dict()
    new = measure.measure(io.BytesIO(data)).as_dict()
    assert new.pop('evidence')['source'] == 'manually uploaded WAV'
    old.pop('evidence')
    assert new == old
    with pytest.raises(measure.MeasureError, match='not 16-bit'):
        measure.load_wav(io.BytesIO(wav_bytes(width=1)))


def test_actual_upload_and_comparison_reuse_shared_measure(client, monkeypatch):
    original = measure.compare
    seen = []
    def compare(*args):
        seen.append(args[2]); return original(*args)
    monkeypatch.setattr(measure, 'compare', compare)
    first = client.post('/api/measure/upload', json=body(wav_bytes())).json()
    second = client.post('/api/measure/upload', json=body(wav_bytes(frequency=2500, level=.05))).json()
    assert first['audio_stored'] is False
    assert first['measurement']['valid'] and len(first['sha256']) == 64
    response = client.post('/api/measure', json=dict(upload=second['id'], baseline_upload=first['id'], baseline_label='reference'))
    assert response.status_code == 200, response.text
    result = response.json()
    assert seen == ['reference'] and result['hardware_written'] is False
    assert result['direction'] == 'upload minus named baseline'
    assert result['aggregate_tone_score'] is None and not result['same_content']
    assert result['compare']['loudness_delta_lu'] is not None
    swapped = client.post('/api/measure', json=dict(upload=first['id'], baseline_upload=second['id'])).json()
    assert all(swapped['compare']['band_deltas_db'][key] == -value for key, value in result['compare']['band_deltas_db'].items())
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('rate', U.RATES)
@pytest.mark.parametrize('channels', (1, 2))
def test_supported_rates_and_missing_facts_remain_explicit(rate, channels):
    result = U.Uploads().upload(body(wav_bytes(rate=rate, channels=channels)))['measurement']
    assert result['valid']
    assert (result['loudness'] is not None) == (rate == 48000)
    assert (result['stereo'] is not None) == (channels == 2)
    if rate != 48000:
        assert any('not 48 kHz' in fact for fact in result['missing_facts'])
    if channels == 1:
        assert any('mono' in fact for fact in result['missing_facts'])
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('kwargs', [dict(level=0), dict(level=1), dict(seconds=.2)])
def test_acquisition_invalid_is_not_a_tone_pass(kwargs):
    store = U.Uploads()
    a = store.upload(body(wav_bytes(**kwargs)))
    b = store.upload(body(wav_bytes()))
    result = store.compare(dict(upload=a['id'], baseline_upload=b['id']))
    assert a['measurement']['valid'] is False and a['measurement']['status'] == 'invalid'
    assert 'error' in result['compare'] and result['aggregate_tone_score'] is None
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('data', [b'not audio', b'RIFF'+b'\0'*100,
    wav_bytes(width=1), wav_bytes(width=3), wav_bytes(channels=3), wav_bytes(rate=22050)],
    ids=['not-wav', 'empty-header', '8-bit', '24-bit', 'three-channels', 'uncovered-rate'])
def test_invalid_or_uncovered_formats_do_not_enter_cache(data):
    store = U.Uploads()
    with pytest.raises(U.UploadError): store.upload(body(data))
    assert not store.records and not store.analysis.locked()


def test_truncated_overlong_and_ambiguous_wavs_refused():
    original = wav_bytes()
    truncated = bytearray(original[:-10]); truncated[4:8] = (len(truncated)-8).to_bytes(4, 'little')
    too_long = bytearray(original); too_long[40:44] = (48000*31*4).to_bytes(4, 'little')
    second_data = bytearray(original+b'data\0\0\0\0'); second_data[4:8] = (len(second_data)-8).to_bytes(4, 'little')
    for data in (original[:-1], bytes(truncated), bytes(too_long), bytes(second_data)):
        with pytest.raises(U.UploadError): U.Uploads().upload(body(data))


@pytest.mark.parametrize('payload', [dict(path='../secret.wav'), dict(url='https://invalid.example/a.wav'),
    dict(data='', authorized=False), dict(data='', authorized=1), dict(data='%%%%', authorized=True),
    dict(data='\u00ff', authorized=True), dict(data=3, authorized=True), dict(data='', authorized=True, name='../file.wav')])
def test_permission_paths_urls_and_unknown_fields_refused(client, payload):
    response = client.post('/api/measure/upload', json=payload)
    assert response.status_code == 400
    assert len(response.content) < 400 and not server._measurement_uploads.records


def test_limit_checked_before_decoding_or_analysis(monkeypatch):
    monkeypatch.setattr(U, 'MAX_BYTES', 10)
    def forbidden(*a, **k): raise AssertionError('Oversized content was decoded')
    monkeypatch.setattr(U.base64, 'b64decode', forbidden)
    with pytest.raises(U.UploadError) as error: U.Uploads().upload(dict(data='A'*20, authorized=True))
    assert error.value.status == 413


def test_expiry_eviction_and_deep_copy_do_not_remeasure_mutable_files(monkeypatch):
    clock = [0.]
    store = U.Uploads(clock=lambda: clock[0])
    monkeypatch.setattr(U, 'MAX_RECORDS', 2)
    a = store.upload(body(wav_bytes()))
    b = store.upload(body(wav_bytes()))
    a['measurement']['bands'].clear()
    assert store.compare(dict(upload=a['id'], baseline_upload=b['id']))['same_content']
    c = store.upload(body(wav_bytes()))
    with pytest.raises(U.UploadError, match='expired'): store.compare(dict(upload=a['id'], baseline_upload=c['id']))
    clock[0] = U.TTL
    with pytest.raises(U.UploadError, match='expired'): store.compare(dict(upload=b['id'], baseline_upload=c['id']))
    assert not store.records


def test_policy_is_frozen_per_upload_and_policy_drift_refuses_comparison(monkeypatch):
    store = U.Uploads()
    a = store.upload(body(wav_bytes()))
    policy = measure.policy()
    policy['acquisition']['min_seconds'] = .9
    monkeypatch.setattr(measure, 'policy', lambda: policy)
    b = store.upload(body(wav_bytes()))
    assert a['method']['policy_sha256'] != b['method']['policy_sha256']
    with pytest.raises(U.UploadError, match='policies differ'):
        store.compare(dict(upload=a['id'], baseline_upload=b['id']))


def test_analysis_failure_caches_nothing_and_releases_slot(monkeypatch):
    store = U.Uploads()
    def broken(*args, **kwargs): raise measure.MeasureError('injected analysis failure')
    monkeypatch.setattr(measure, 'measure', broken)
    with pytest.raises(measure.MeasureError, match='injected'):
        store.upload(body(wav_bytes()))
    assert not store.analysis.locked() and not store.records


def test_only_one_measurement_runs_and_failure_releases_slot(monkeypatch):
    store = U.Uploads(); entered = threading.Event(); release = threading.Event()
    real = measure.measure
    def delayed(*args, **kwargs):
        entered.set(); assert release.wait(5); return real(*args, **kwargs)
    monkeypatch.setattr(measure, 'measure', delayed)
    failures = []
    def run():
        try: store.upload(body(wav_bytes()))
        except AssertionError as error: failures.append(str(error))
    thread = threading.Thread(target=run); thread.start()
    try:
        assert entered.wait(5)
        with pytest.raises(U.UploadError) as error: store.upload(body(wav_bytes()))
        assert error.value.status == 429
    finally: release.set(); thread.join(10)
    assert not thread.is_alive() and not failures and not store.analysis.locked()


def test_uploaded_bytes_are_snapshots_not_paths_or_symlink_authority(client, tmp_path, monkeypatch):
    path = tmp_path/'source.wav'; path.write_bytes(wav_bytes())
    a = client.post('/api/measure/upload', json=body(path.read_bytes())).json()
    path.write_bytes(b'changed after upload')
    b = client.post('/api/measure/upload', json=body(wav_bytes())).json()
    def forbidden(*args, **kwargs): raise AssertionError('Upload comparison tried to read a filesystem path')
    monkeypatch.setattr(Path, 'open', forbidden)
    result = server._measurement_uploads.compare(dict(upload=a['id'], baseline_upload=b['id']))
    assert result['same_content'] and not result['audio_stored']
    with pytest.raises(U.UploadError): server._measurement_uploads.compare(dict(upload='../../file', baseline_upload=b['id']))
    assert all('data' not in record and 'path' not in record for _, record in server._measurement_uploads.records.values())


def test_upload_requires_existing_access_key_and_same_origin(client, monkeypatch):
    monkeypatch.setattr(server, '_REQUIRE_ACCESS_KEY', True)
    from fm9 import access
    monkeypatch.setattr(access, 'matches', lambda key: key == 'test-key')
    payload = body(wav_bytes())
    assert client.post('/api/measure/upload', json=payload).status_code == 401
    assert client.post('/api/measure/upload', json=payload, headers={'X-ToneCommand-Key':'test-key','Origin':'https://elsewhere.invalid'}).status_code == 403
    response = client.post('/api/measure/upload', json=payload, headers={'X-ToneCommand-Key':'test-key'})
    assert response.status_code == 200, response.text


def test_comparison_refuses_mixed_paths_stale_ids_and_injected_labels(client):
    a = client.post('/api/measure/upload', json=body(wav_bytes())).json()
    base = dict(upload=a['id'], baseline_upload='f'*32)
    assert client.post('/api/measure', json=base).status_code == 404
    assert client.post('/api/measure', json=dict(base, path='/tmp/audio.wav')).status_code == 400
    assert client.post('/api/measure', json=dict(base, baseline_label='a\nb')).status_code == 400
    assert client.post('/api/measure', json=dict(base, baseline_upload=a['id'])).status_code == 400
