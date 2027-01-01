"""Synthetic batch qualification, never real hardware or an AI account."""
from copy import deepcopy
from dataclasses import replace
import json

import pytest

from fm9.device import ReadOnly
from devices.axefx3 import batch_settings as batch, settings_planning
from devices.axefx3.settings_writer import SettingEdit, SettingsReadbackError, SettingsWriter
from tests.test_axefx3_settings_writer import SettingsPorts


@pytest.fixture
def device(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.settings_writer.time.sleep',lambda _:None)
    ports=SettingsPorts()
    dev=batch.BatchSettingsWriter((ports.inp,ports.outp))
    try: yield dev,ports
    finally: dev.close()


def edits():
    return (SettingEdit(323,'DISTORT',11,5.5),SettingEdit(323,'DISTORT',13,5.7))


def test_review_reads_only_then_one_consent_two_exact_sets_complete_preservation(device):
    dev,ports=device
    before=dev.capture().data()
    review=dev.review_settings(edits())
    assert len(review.changes)==2 and not ports.writes
    result=dev.apply_settings(review,external_audio_muted=True)
    assert result==dict(verified=True,sent=2,checked=2,stored=False)
    assert len(ports.writes)==2
    assert [f[10] for f in ports.writes]==[1,3]
    after=dev.capture().data()
    for word in (1,3): after['bulk']['58'][word]=before['bulk']['58'][word]
    assert after==before
    with pytest.raises(ReadOnly): dev.apply_settings(review,external_audio_muted=True)
    assert len(ports.writes)==2


@pytest.mark.parametrize('bad',[(),[],tuple(edits()*5),(edits()[0],edits()[0]),
    (edits()[0],SettingEdit(324,'DISTORT',13,5.5)),('not an edit',)])
def test_bad_batch_is_refused_before_any_set(device,bad):
    dev,ports=device
    with pytest.raises(ValueError): dev.review_settings(bad)
    assert not ports.writes


def test_invalid_last_setting_cannot_send_valid_first_setting(device):
    dev,ports=device
    # Existing measured per-step delta is still enforced during whole review.
    with pytest.raises(ReadOnly):
        dev.review_settings((edits()[0],SettingEdit(323,'DISTORT',13,8)))
    assert not ports.writes


@pytest.mark.parametrize('consent',[False,1,'true',None])
def test_consent_is_strict_and_foreign_review_never_writes(device,consent):
    dev,ports=device
    review=dev.review_settings(edits())
    with pytest.raises(ReadOnly): dev.apply_settings(review,external_audio_muted=consent)
    with pytest.raises(ReadOnly): dev.apply_settings(replace(review),external_audio_muted=True)
    assert not ports.writes


def test_stale_sound_refuses_before_first_write(device):
    dev,ports=device
    review=dev.review_settings(edits())
    ports.words[200][0]-=1
    with pytest.raises(ReadOnly): dev.apply_settings(review,external_audio_muted=True)
    assert not ports.writes


@pytest.mark.parametrize('fault',['raise','ignore','other_channel','other_param','system','other_block','modifier','channel','bypass'])
def test_uncertain_first_write_latches_and_skips_rest(device,fault):
    dev,ports=device
    review=dev.review_settings(edits())
    ports.behavior=fault
    with pytest.raises(SettingsReadbackError):dev.apply_settings(review,external_audio_muted=True)
    assert len(ports.writes)==1 and dev._uncertain
    with pytest.raises(ReadOnly): dev.review_settings(edits())


def test_external_change_between_steps_is_not_a_new_approved_baseline(device,monkeypatch):
    dev,ports=device
    review=dev.review_settings(edits())
    original=SettingsWriter.apply_setting
    def changed(self,inner,**kwargs):
        result=original(self,inner,**kwargs)
        ports.words[200][0]-=1
        return result
    monkeypatch.setattr(SettingsWriter,'apply_setting',changed)
    with pytest.raises(SettingsReadbackError):dev.apply_settings(review,external_audio_muted=True)
    assert dev._uncertain and len(ports.writes)==1


def test_scalar_review_invalidates_batch_review(device):
    dev,ports=device
    review=dev.review_settings(edits())
    dev.review_setting(edits()[0])
    with pytest.raises(ReadOnly):dev.apply_settings(review,external_audio_muted=True)
    assert not ports.writes


def test_late_change_to_the_requested_word_is_not_adopted_as_verified(device,monkeypatch):
    dev,ports=device
    review=dev.review_settings(edits())
    original=SettingsWriter.apply_setting
    def changed(self,inner,**kwargs):
        result=original(self,inner,**kwargs)
        ports.words[58][1]-=100
        return result
    monkeypatch.setattr(SettingsWriter,'apply_setting',changed)
    with pytest.raises(SettingsReadbackError):dev.apply_settings(review,external_audio_muted=True)
    assert dev._uncertain and len(ports.writes)==1


def test_expiry_never_extends_to_a_fresh_inner_review(device,monkeypatch):
    dev,ports=device
    review=dev.review_settings(edits())
    monkeypatch.setattr(batch.time,'monotonic',lambda:review.expires)
    with pytest.raises(ReadOnly):dev.apply_settings(review,external_audio_muted=True)
    assert not ports.writes


def test_second_write_failure_keeps_first_verified_change_without_rollback(device,monkeypatch):
    dev,ports=device
    review=dev.review_settings(edits())
    original=dev.outp._port.send
    def fail_second(message):
        if len(ports.writes)==1: ports.behavior='raise'
        return original(message)
    monkeypatch.setattr(dev.outp._port,'send',fail_second)
    with pytest.raises(SettingsReadbackError):dev.apply_settings(review,external_audio_muted=True)
    assert dev._uncertain and len(ports.writes)==2
    assert abs(ports.words[58][1]-edits()[0].row.expected_word(5.5))<=1


def test_matching_batch_is_read_only_without_spurious_set(device):
    dev,ports=device
    matching=(SettingEdit(323,'DISTORT',11,5),SettingEdit(323,'DISTORT',13,5))
    before=dev.capture().data()
    result=dev.apply_settings(dev.review_settings(matching),external_audio_muted=True)
    assert result==dict(verified=True,sent=0,checked=2,stored=False)
    assert not ports.writes and dev.capture().data()==before


def test_validator_is_all_or_none_with_no_duplicates_or_structural_actions():
    context=settings_planning.Context(json.dumps(dict(preset=[323,'Test'],scene=1)),
        (('DISTORT',11,'DISTORT_DRIVE','Gain',5,4,6,.1),
         ('DISTORT',13,'DISTORT_MID','Mid',5,4,6,.1)))
    first=dict(kind='set_param',block='amp',instance=1,param='DISTORT_DRIVE',value=5.5,reason='Gain')
    second=dict(first,param='DISTORT_MID',value=5.7)
    raw=dict(summary='More body',clarification=None,actions=[first,second])
    assert len(batch.validate(raw,context)['actions'])==2
    for actions in ([first,first],[first,dict(second,value=9)],
            [first,dict(kind='set_type',block='amp',type_name='Brit 800')], [first]*9):
        with pytest.raises((ValueError,ReadOnly)):
            batch.validate(dict(raw,actions=actions),context)
    assert not batch.validate(dict(raw,clarification='Which sound?'),context)['actions']
    assert batch.SCHEMA['properties']['actions']['maxItems']==8
