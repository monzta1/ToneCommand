"""The synthetic observation clock neither changes real time nor disables expiry."""
import time
import pytest
from devices.axefx3 import live_observation as live
from tests.test_axefx3_live_observation import ObservationPorts


@pytest.fixture
def device(monkeypatch,axefx3_observation_clock):
    monkeypatch.setattr('fm9.midi_transport.open_ports',lambda *a,**k:pytest.fail('No real MIDI'))
    ports=ObservationPorts();dev=live.LiveReader((ports.inp,ports.outp),chassis='mk2')
    try:yield dev,ports,axefx3_observation_clock
    finally:dev.close()


def test_packet_clock_is_module_local_and_monotonic(axefx3_observation_clock):
    clock=axefx3_observation_clock
    assert live.time is clock and time is not clock
    first,second=clock.monotonic(),clock.monotonic()
    assert second>first and second-first==pytest.approx(.001)
    assert time.monotonic()>second


def test_immediate_fake_reply_retains_literal_identity_and_no_write(device):
    dev,ports,_=device
    before=list(ports.sent)
    assert dev._request(8,[],tuple)==tuple(ports.identity)
    assert len(ports.sent)==len(before)+1 and ports.sent[-1][5]==8


def test_missing_fake_reply_still_expires_at_the_requested_bound(device,monkeypatch):
    dev,ports,clock=device
    monkeypatch.setattr(ports,'answer',lambda _:[])
    before=clock.monotonic()
    assert dev._request(8,[],tuple,timeout=.01) is None
    assert .01<=clock.monotonic()-before<=.03
    assert ports.sent[-1][5]==8


def test_even_a_ready_reply_is_not_parsed_after_its_deadline(device,monkeypatch):
    dev,ports,clock=device
    times=iter((0.,2.))
    monkeypatch.setattr(clock,'monotonic',lambda:next(times))
    assert dev._request(8,[],tuple,timeout=.6) is None
    assert ports.sent[-1][5]==8
