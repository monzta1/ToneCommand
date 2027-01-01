"""Existing active drive controls, not broader model or transport permission."""
from copy import deepcopy

import mido
import pytest
from fastapi.testclient import TestClient

import server
from devices.axefx3 import settings_map as mapping, settings_writer as writer, settings_planning as planning
from fm9.device import ReadOnly
from fm9.registry import Registry
from tests.axefx3_3302_identity import RELEASE3302
from tests.test_axefx3_settings_writer import SettingsPorts
from tests.test_axefx3_settings_planning import live_host, transition_body

FAMILY='FUZZ'
EID=118
ANCHORS={1:4.,2:5.,4:100.}
TARGETS={1:4.2,2:5.2,4:98.}


@pytest.fixture
def active(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr(writer.time,'sleep',lambda _:None)
    ports=SettingsPorts()
    ports.status[EID][1]=False
    for pid,value in ANCHORS.items():
        row=mapping.PARAMS[FAMILY,pid]
        ports.words[EID][row.word]=row.expected_word(value)
    dev=writer.SettingsWriter((ports.inp,ports.outp))
    try:yield dev,ports
    finally:dev.close()


@pytest.mark.parametrize('pid',ANCHORS)
@pytest.mark.parametrize('bypassed',[False,True])
def test_each_measured_row_writes_once_preserves_every_other_surface_and_restores(active,pid,bypassed):
    dev,ports=active
    ports.status[EID][1]=bypassed
    before=dev.capture().data()
    edit=writer.SettingEdit(323,FAMILY,pid,TARGETS[pid])
    review=dev.review_setting(edit)
    assert not ports.writes
    assert dev.apply_setting(review,external_audio_muted=True)==dict(verified=True,sent=True,stored=False)
    after=dev.capture().data()
    after['bulk'][str(EID)][edit.row.word]=before['bulk'][str(EID)][edit.row.word]
    assert after==before and ports.writes==[edit.frame()]
    restore=writer.SettingEdit(323,FAMILY,pid,ANCHORS[pid])
    dev.apply_setting(dev.review_setting(restore),external_audio_muted=True)
    assert dev.capture().data()==before and ports.writes==[edit.frame(),restore.frame()]
    assert not any(frame[5:8]==[1,36,0] for frame in ports.sent)
    assert not dev.capabilities().verifies_writes and not dev.capabilities().stores_presets


@pytest.mark.parametrize('pid',ANCHORS)
def test_measured_zero_law_and_checked_noop_are_retained(active,pid):
    dev,ports=active
    edit=writer.SettingEdit(323,FAMILY,pid,0)
    assert dev.apply_setting(dev.review_setting(edit),external_audio_muted=True)['sent']
    assert ports.writes==[edit.frame()] and edit.frame()[6]==82
    assert not dev.apply_setting(dev.review_setting(edit),external_audio_muted=True)['sent']
    assert len(ports.writes)==1 and not dev._uncertain


@pytest.mark.parametrize('pid',ANCHORS)
@pytest.mark.parametrize('fault',['model','channel_b','channel_c','channel_d','layout','modifier_none','identity','target'])
def test_fresh_unqualified_context_never_reaches_a_set(active,pid,fault):
    dev,ports=active
    row=mapping.PARAMS[FAMILY,pid]
    if fault=='model':ports.words[EID][0]=1
    elif fault.startswith('channel_'):ports.status[EID][0]={'channel_b':1,'channel_c':2,'channel_d':3}[fault]
    elif fault=='layout':ports.words[EID].pop()
    elif fault=='modifier_none':ports.words[3][8:10]=[EID,row.word]
    elif fault=='identity':ports.identity=tuple([*RELEASE3302[:-1],RELEASE3302[-1]^1])
    else:ports.preset=324
    with pytest.raises((ReadOnly,ValueError)):
        dev.review_setting(writer.SettingEdit(323,FAMILY,pid,TARGETS[pid]))
    assert not ports.writes


@pytest.mark.parametrize('fault',['model','channel','bypass','other_word','modifier','system','scene'])
def test_complete_review_baseline_is_still_pinned(active,fault):
    dev,ports=active
    pid=next(iter(ANCHORS))
    review=dev.review_setting(writer.SettingEdit(323,FAMILY,pid,TARGETS[pid]))
    if fault=='model':ports.words[EID][0]=1
    elif fault=='channel':ports.status[EID][0]=1
    elif fault=='bypass':ports.status[EID][1]=True
    elif fault=='other_word':ports.words[EID][-1]-=1
    elif fault=='modifier':ports.words[3][8:10]=[EID,mapping.PARAMS[FAMILY,pid].word]
    elif fault=='system':ports.words[200][0]-=1
    else:ports.scene=2
    with pytest.raises((ReadOnly,ValueError)):
        dev.apply_setting(review,external_audio_muted=True)
    assert not ports.writes


@pytest.mark.parametrize('fault',['raise','ignore','other_param','other_channel','other_block','system',
    'modifier','channel','bypass','wrong_display'])
def test_unknown_or_unpreserved_result_latches_without_retry_or_automatic_restore(active,monkeypatch,fault):
    dev,ports=active
    pid=next(iter(ANCHORS))
    edit=writer.SettingEdit(323,FAMILY,pid,TARGETS[pid])
    review=dev.review_setting(edit)
    if fault=='wrong_display':
        transmit=dev._send
        def display_changes_only_after_set(frame):
            result=transmit(frame)
            if frame==edit.frame():ports.behavior='wrong_display'
            return result
        monkeypatch.setattr(dev,'_send',display_changes_only_after_set)
    else:ports.behavior=fault
    with pytest.raises(writer.SettingsReadbackError):
        dev.apply_setting(review,external_audio_muted=True)
    assert dev._uncertain and ports.writes==[edit.frame()]
    with pytest.raises(ReadOnly):dev.review_setting(edit)
    assert len(ports.writes)==1


@pytest.mark.parametrize('fault',['wrong_display','units','padding','no_nul'])
def test_bad_preflight_display_refuses_before_write_without_uncertainty(active,fault):
    dev,ports=active
    pid=next(iter(ANCHORS))
    review=dev.review_setting(writer.SettingEdit(323,FAMILY,pid,TARGETS[pid]))
    ports.behavior=fault
    with pytest.raises(ReadOnly):dev.apply_setting(review,external_audio_muted=True)
    assert not ports.writes and not dev._uncertain


def test_planner_only_exposes_existing_qualified_rows_and_requires_explicit_mute(active):
    dev,ports=active
    context=planning.inspect(dev)
    assert {pid for family,pid,*_ in context.entries if family==FAMILY}==set(ANCHORS)
    pid=next(iter(ANCHORS))
    edit=writer.SettingEdit(323,FAMILY,pid,TARGETS[pid])
    review=dev.review_setting(edit)
    for mute in (False,None,1,'true'):
        with pytest.raises(ReadOnly):dev.apply_setting(review,external_audio_muted=mute)
    with pytest.raises(ReadOnly):
        dev.outp.send(mido.Message('sysex',data=edit.frame()[1:-1]))
    assert not ports.writes
    assert mapping.FIXTURES[FAMILY].bypassed is None
    assert mapping.FIXTURES['CHORUS'].bypassed is None
    for other in ('COMP','GEQ'):
        assert mapping.FIXTURES[other].bypassed is True


@pytest.mark.parametrize('stream',[False,True])
def test_actual_registered_ai_routes_keep_one_review_confirm_send_and_no_store(live_host,monkeypatch,stream):
    dev,ports=live_host
    ports.status[EID][1]=False
    for pid,value in ANCHORS.items():
        row=mapping.PARAMS[FAMILY,pid]
        ports.words[EID][row.word]=row.expected_word(value)
    before=dev.capture().data()
    pid=next(iter(ANCHORS))
    param=Registry().spec(FAMILY,pid,1).name
    action=dict(kind='set_param',block='drive',instance=1,param=param,value=TARGETS[pid],reason='A little more existing character')
    def fake_plan(prompt,state,reference,**kwargs):
        assert param in reference
        raw=dict(summary='Adjust the existing active drive, preserve everything else',clarification=None,actions=[deepcopy(action)])
        return dict(kwargs['validate'](raw),backend='isolated-fake',model='test',attempts=[])
    monkeypatch.setattr(server.planner,'plan',fake_plan)
    with TestClient(server.app) as client:
        route='/api/plan/stream' if stream else '/api/plan'
        response=client.post(route,json={'prompt':'Adjust the existing active drive; preserve all other settings; do not save'})
        assert response.status_code==200,response.text
        if stream:
            import json
            proposal=next(json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ') and 'afx3_ticket' in line)
        else:proposal=response.json()
        assert proposal['actions'][0]['param']==param and not ports.writes
        response=client.post('/api/axefx3/edit/review',json=transition_body(proposal['afx3_ticket']))
        assert response.status_code==200,response.text
        response=client.post('/api/axefx3/edit/confirm',json=transition_body(response.json(),True))
        assert response.status_code==200,response.text
        consent=transition_body(response.json(),True)
        response=client.post('/api/axefx3/edit/send',json=consent)
        assert response.status_code==200,response.text
        assert response.json()['verified'] and not response.json()['stored']
        assert client.post('/api/axefx3/edit/send',json=consent).status_code==409
    edit=writer.SettingEdit(323,FAMILY,pid,TARGETS[pid])
    assert ports.writes==[edit.frame()]
    after=dev.capture().data()
    after['bulk'][str(EID)][edit.row.word]=before['bulk'][str(EID)][edit.row.word]
    assert after==before
