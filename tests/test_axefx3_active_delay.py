"""Active Digital Mono rows retain the existing transport and strict context."""
from copy import deepcopy
import pytest
from devices.axefx3 import settings_map as mapping,settings_writer as writer,settings_planning as planning
from fm9.device import ReadOnly
from tests.test_axefx3_settings_writer import SettingsPorts

ANCHORS={12:320.,14:0.,0:15.}
TARGETS={12:340.,14:5.,0:17.}


@pytest.fixture
def active(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr(writer.time,'sleep',lambda _:None)
    ports=SettingsPorts();ports.status[70][1]=False
    for pid,value in ANCHORS.items():
        row=mapping.PARAMS['DELAY',pid];ports.words[70][row.word]=row.expected_word(value)
    dev=writer.SettingsWriter((ports.inp,ports.outp))
    try:yield dev,ports
    finally:dev.close()


@pytest.mark.parametrize('pid',ANCHORS)
@pytest.mark.parametrize('bypassed',[False,True])
def test_each_existing_row_preserves_active_or_bypassed_state_and_restores(active,pid,bypassed):
    dev,ports=active;ports.status[70][1]=bypassed
    original=dev.capture().data();edit=writer.SettingEdit(323,'DELAY',pid,TARGETS[pid])
    review=dev.review_setting(edit)
    assert not ports.writes
    assert dev.apply_setting(review,external_audio_muted=True)==dict(verified=True,sent=True,stored=False)
    after=dev.capture().data();masked=deepcopy(after)
    masked['bulk']['70'][edit.row.word]=original['bulk']['70'][edit.row.word]
    assert masked==original and len(ports.writes)==1 and ports.writes[0]==edit.frame()
    restore=writer.SettingEdit(323,'DELAY',pid,ANCHORS[pid])
    dev.apply_setting(dev.review_setting(restore),external_audio_muted=True)
    assert dev.capture().data()==original and len(ports.writes)==2
    assert not dev.capabilities().verifies_writes and not dev.capabilities().stores_presets


@pytest.mark.parametrize('fault',['model','left_tempo','right_tempo','channel','layout','modifier','dependency_modifier'])
@pytest.mark.parametrize('pid',ANCHORS)
def test_active_context_does_not_remove_existing_dependency_guards(active,pid,fault):
    dev,ports=active;row=mapping.PARAMS['DELAY',pid]
    if fault=='model':ports.words[70][0]=1
    elif fault=='left_tempo':ports.words[70][1]=1
    elif fault=='right_tempo':ports.words[70][9]=1
    elif fault=='channel':ports.status[70][0]=1
    elif fault=='layout':ports.words[70].pop()
    else:ports.words[3][8:10]=[70,9 if fault=='dependency_modifier' else row.word]
    with pytest.raises((ReadOnly,ValueError)):
        dev.review_setting(writer.SettingEdit(323,'DELAY',pid,TARGETS[pid]))
    assert not ports.writes


def test_bypass_change_after_review_still_refuses_and_planner_only_sees_existing_rows(active):
    dev,ports=active
    context=planning.inspect(dev)
    entries={pid for family,pid,*_ in context.entries if family=='DELAY'}
    assert entries==set(ANCHORS)
    assert len(planning.validate(dict(summary='A little more delay',clarification=None,
        actions=[dict(kind='set_param',block='delay',instance=1,param='DELAY_MIX',value=17)]),context)['actions'])==1
    review=dev.review_setting(writer.SettingEdit(323,'DELAY',0,17))
    ports.status[70][1]=True
    with pytest.raises(ReadOnly):dev.apply_setting(review,external_audio_muted=True)
    assert not ports.writes


@pytest.mark.parametrize('fault',['raise','ignore','other_param','other_channel','system','bypass'])
def test_active_unknown_result_latches_without_retry_or_automatic_restore(active,fault):
    dev,ports=active;edit=writer.SettingEdit(323,'DELAY',0,17)
    review=dev.review_setting(edit);ports.behavior=fault
    with pytest.raises(writer.SettingsReadbackError):dev.apply_setting(review,external_audio_muted=True)
    assert dev._uncertain and len(ports.writes)==1
    with pytest.raises(ReadOnly):dev.review_setting(edit)


def test_other_effect_active_qualification_is_not_inferred():
    assert mapping.FIXTURES['DELAY'].bypassed is None
    assert mapping.FIXTURES['CHORUS'].bypassed is None
    assert mapping.FIXTURES['FUZZ'].bypassed is None
    for family in ('COMP','GEQ'):
        assert mapping.FIXTURES[family].bypassed is True
