"""#349: an FM9's preset numbering starts where its owner says, 0 or 1.

One FM9 shows wire 0 as 001; another (fw 11.00, FM9-Edit 1.03.22) shows wire
3 as 003, and presets meant for editor slots 385-392 landed at 384-391. The
unit setting behind it is not identified, so the owner chooses in Settings.
Only how a number is shown and typed may change: every wire number, and the
store whitelist kept in them, stays exactly where it was.
"""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import server
from fm9 import numbering
from fm9 import protocol as p
from fm9.device import get_store_slots
from fm9.sim import SimFM3, SimFM9

ROOT = Path(__file__).resolve().parent.parent
UI = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
SAMPLE = (0, 3, 133, 148, 384, 391, 511)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "_fm9", SimFM9(server.reg))
    return TestClient(server.app)


# --- the setting --------------------------------------------------------------

def test_the_default_is_one_so_no_current_owner_sees_a_change():
    assert numbering.DEFAULT_START == 1
    assert not numbering.numbering_path().exists()
    assert numbering.get_numbering_start() == 1
    SimFM9()
    assert p.editor_number(0) == 1
    assert p.slot_label(386) == "387 (wire 386)"


def test_the_setting_is_kept_in_the_isolated_file():
    assert "preset_numbering.json" in (ROOT / ".gitignore").read_text(encoding="utf-8")
    numbering.set_numbering_start(0)
    assert numbering.get_numbering_start() == 0
    assert numbering.numbering_path().read_text(encoding="utf-8").strip() == '{"start": 0}'


@pytest.mark.parametrize("bad", [2, -1, "0", None, True, 0.5])
def test_only_zero_or_one_is_accepted(bad):
    with pytest.raises(ValueError):
        numbering.set_numbering_start(bad)
    assert not numbering.numbering_path().exists()


@pytest.mark.parametrize("raw", ["not json", '{"start": 7}', '{"start": true}', "[]"])
def test_a_damaged_file_reads_as_the_default(raw):
    numbering.numbering_path().write_text(raw, encoding="utf-8")
    assert numbering.get_numbering_start() == 1


# --- both offsets: every surface agrees ----------------------------------------

@pytest.mark.parametrize("start", [0, 1])
def test_connecting_an_fm9_applies_the_owners_choice(start):
    numbering.set_numbering_start(start)
    SimFM9()
    assert p.editor_offset() == start
    assert p.editor_number(3) == 3 + start


@pytest.mark.parametrize("start", [0, 1])
def test_label_number_and_parse_agree(start):
    numbering.set_numbering_start(start)
    SimFM9()
    for wire in SAMPLE:
        shown = p.editor_number(wire)
        assert shown == wire + start
        assert p.slot_label(wire) == f"{shown} (wire {wire})"
        assert p.SlotName(wire, "x").editor == shown
        assert p.SlotName(wire, "x").label == p.slot_label(wire)
        # a slot number typed by a person maps to the slot shown under it
        assert p.wire_from_editor(shown) == wire
    assert p.slot_set_label([384, 385, 386]) == f"{384 + start}-{386 + start} (wire 384-386)"


@pytest.mark.parametrize("start", [0, 1])
def test_a_typed_number_outside_the_unit_maps_to_nothing(start):
    numbering.set_numbering_start(start)
    SimFM9()
    assert p.wire_from_editor(start - 1) is None
    assert p.wire_from_editor(512 + start) is None
    assert p.wire_from_editor(511 + start) == 511


def test_the_issue_case_editor_385_is_wire_385_on_a_zero_based_unit():
    numbering.set_numbering_start(0)
    SimFM9()
    assert [p.wire_from_editor(n) for n in range(385, 393)] == list(range(385, 393))
    numbering.set_numbering_start(1)
    SimFM9()
    assert [p.wire_from_editor(n) for n in range(385, 393)] == list(range(384, 392))


@pytest.mark.parametrize("start", [0, 1])
def test_the_fm3_keeps_its_own_numbering(start):
    numbering.set_numbering_start(start)
    SimFM3()
    assert p.editor_offset() == 0


# --- the whitelist is wire numbers and never moves ------------------------------

def test_the_store_whitelist_is_the_same_wire_set_under_both_offsets(client):
    seen = {}
    for start in (1, 0, 1):
        r = client.post("/api/preset-numbering", json={"start": start}).json()
        assert r["start"] == start and r["shown"] == start
        d = client.get("/api/store-slots").json()
        wires = {s["number"] for s in d["slots"]}
        assert wires == get_store_slots()
        assert d["spec"] == "133-148"
        for s in d["slots"]:
            assert s["editor"] == s["number"] + start
            assert s["label"] == f"{s['editor']} (wire {s['number']})"
        seen[start] = wires
    assert seen[0] == seen[1]


@pytest.mark.parametrize("start", [0, 1])
def test_a_store_outside_the_whitelist_is_still_refused(client, start):
    """The editor number of a refused wire slot must not become allowed."""
    client.post("/api/preset-numbering", json={"start": start})
    allowed = get_store_slots()
    edge = max(allowed) + 1
    assert edge not in allowed
    from fm9.device import FM9
    dev = server._fm9
    assert isinstance(dev, FM9)
    with pytest.raises(PermissionError) as e:
        dev.store_preset(edge)
    assert p.slot_label(edge) in str(e.value)


# --- the API --------------------------------------------------------------------

def test_the_api_reports_and_sets_the_numbering(client):
    d = client.get("/api/preset-numbering").json()
    assert d == {"start": 1, "default": 1, "applies": True, "shown": 1}
    client.post("/api/preset-numbering", json={"start": 0})
    state = client.get("/api/state").json()["preset"]
    assert state["editor"] == state["number"]
    assert state["label"] == f"{state['number']} (wire {state['number']})"
    client.post("/api/preset-numbering", json={"start": 1})
    state = client.get("/api/state").json()["preset"]
    assert state["editor"] == state["number"] + 1


@pytest.mark.parametrize("bad", [2, "1", None, True])
def test_the_api_refuses_anything_but_zero_or_one(client, bad):
    r = client.post("/api/preset-numbering", json={"start": bad})
    assert r.status_code == 400
    assert numbering.get_numbering_start() == 1
    assert p.editor_offset() == 1


def test_the_cached_preset_list_is_relabelled(client, monkeypatch):
    monkeypatch.setitem(server._preset_cache, "slots", [
        {"number": 3, "editor": 4, "label": "4 (wire 3)", "name": "BT Majesty",
         "empty": False}])
    client.post("/api/preset-numbering", json={"start": 0})
    s = server._preset_cache["slots"][0]
    assert (s["editor"], s["label"]) == (3, "3 (wire 3)")


def test_an_fm3_session_is_not_renumbered_by_the_fm9_setting(client):
    SimFM3()
    with server.use_device("fm3", None, server.FM9_REGISTRY):
        d = client.post("/api/preset-numbering", json={"start": 1}).json()
    assert d["applies"] is False
    assert p.editor_offset() == 0
    assert numbering.get_numbering_start() == 1


# --- a person's number in a sentence --------------------------------------------

@pytest.mark.parametrize("start", [0, 1])
def test_copy_from_preset_n_reads_the_number_as_fm9_edit_shows_it(client, monkeypatch, start):
    client.post("/api/preset-numbering", json={"start": start})
    got = {}

    def fake_copy(body):
        got["source"] = body.source
        return {"ok": True}
    monkeypatch.setattr(server, "api_copy_effects", fake_copy)
    client.post("/api/copy-effects/nl", json={"text": "pull the chorus from preset 6"})
    assert got["source"] == str(6 - start)


def test_copy_from_a_preset_number_the_unit_does_not_have_is_refused(client, monkeypatch):
    monkeypatch.setattr(server, "api_copy_effects",
                        lambda body: pytest.fail("reached the copy"))
    r = client.post("/api/copy-effects/nl", json={"text": "copy the delay from preset 0"})
    assert r.status_code == 400


# --- the page -------------------------------------------------------------------

def test_the_install_plan_converts_through_the_offset_not_a_fixed_one():
    plan = UI.split("function renderAcquirePlan")[1].split("\nfunction ")[0]
    assert "editor - 1" not in plan
    assert "wireFromEditor(" in plan
    assert 'min="1" max="512"' not in plan


def test_settings_show_the_numbering_with_a_plain_explanation():
    assert 'id="numstart"' in UI and 'id="numstartsave"' in UI
    assert "Match how FM9-Edit numbers your presets." in UI
    assert "/api/preset-numbering" in UI
