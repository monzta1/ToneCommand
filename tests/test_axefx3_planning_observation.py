"""One read-only observation cohort is not a cached write authorization."""
import pytest
from devices.axefx3 import settings_map as mapping,settings_planning as planning
from devices.axefx3.settings_writer import SettingsWriter,SettingEdit
from fm9.device import ReadOnly
from tests.test_axefx3_settings_writer import SettingsPorts


@pytest.fixture
def device(monkeypatch):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    monkeypatch.setattr('devices.axefx3.settings_writer.time.sleep',lambda _:None)
    ports=SettingsPorts()
    dev=SettingsWriter((ports.inp,ports.outp))
    try:yield dev,ports
    finally:dev.close()


def test_all_rows_share_two_complete_planning_captures_but_no_permit(device,monkeypatch):
    dev,ports=device
    capture=dev.capture;calls=[]
    def counted():calls.append(True);return capture()
    monkeypatch.setattr(dev,'capture',counted)
    context=planning.inspect(dev)
    assert len(context.entries)==len(mapping.PARAMS)==26 and len(calls)==2
    assert not ports.writes and dev._review is None and dev.outp._permit is None


@pytest.mark.parametrize('fault',['opaque_word','target','modifier'])
def test_drift_inside_the_display_cohort_is_refused_before_any_review(device,monkeypatch,fault):
    dev,ports=device
    display=dev._display;seen=[]
    def changed(edit):
        if not seen:
            seen.append(True)
            if fault=='opaque_word':ports.words[200][-1]-=1
            if fault=='target':ports.words[58][1]+=100
            if fault=='modifier':ports.words[3][8:10]=[58,1]
        return display(edit)
    monkeypatch.setattr(dev,'_display',changed)
    with pytest.raises(ReadOnly):planning.inspect(dev)
    assert not ports.writes and dev._review is None and dev.outp._permit is None


def test_review_and_send_still_take_fresh_complete_observations(device,monkeypatch):
    dev,ports=device
    context=planning.inspect(dev)
    capture=dev.capture;calls=[]
    def counted():calls.append(True);return capture()
    monkeypatch.setattr(dev,'capture',counted)
    review=dev.review_setting(SettingEdit(context.state['preset'][0],'DISTORT',11,5.6))
    assert len(calls)==2 and not ports.writes
    calls.clear()
    assert dev.apply_setting(review,external_audio_muted=True)['verified']
    assert len(calls)>=4 and len(ports.writes)==1


def test_drift_after_planning_is_not_authorized_by_the_frozen_cohort(device):
    dev,ports=device
    context=planning.inspect(dev)
    ports.words[58][0]=15
    with pytest.raises(ReadOnly):dev.review_setting(SettingEdit(context.state['preset'][0],'DISTORT',11,5.6))
    assert not ports.writes and dev._review is None
