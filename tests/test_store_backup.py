"""Back up the destination slot before every store, with restore (#350).

A store used to overwrite a slot with no way back. Now the device layer reads
the slot's complete dump (fn 0x03) first, writes it under the backup folder,
parses it back from disk, and only then stores; a backup that fails refuses
the store with nothing sent, unless the slot reads <EMPTY>.

Simulator only: the sim answers fn 0x03 with the slot's dump, and its fault
hook makes the read go silent, garbled, truncated or misaddressed.
"""
import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import server
from fm9 import presetfile, slot_backup
from fm9 import protocol as p
from fm9.device import FM9, get_store_slots, store_slots_path
from fm9.sim import SimFM9
from test_install import make_file


def _recording(dev):
    """Log every sysex frame the handle puts on the wire as (fn, sub)."""
    sent = []
    real = dev.outp.send

    def send(msg):
        if msg.type == "sysex":
            d = list(msg.data)
            sent.append((d[4], d[5] if len(d) > 5 else None))
        return real(msg)
    dev.outp.send = send
    return sent


def _stores(sent):
    return [x for x in sent if x == (0x01, 0x26)]


def _dumps(sent):
    return [x for x in sent if x[0] in presetfile.PRESET_DUMP_FNS]


def _fast(dev):
    """Failure paths wait out timeouts; the sim needs none of it."""
    dev.dump_read_timeout = 0.05
    dev.settle_scale = 0
    dev.sim_core.settle_window = 0.0
    return dev


@pytest.fixture
def dev():
    return _fast(SimFM9())


def _files(tmp_path):
    return sorted((tmp_path / "backups").rglob("*.syx"))


# --- the backup comes first, and is a real dump -----------------------------

def test_store_reads_and_saves_the_slot_before_storing(dev, tmp_path):
    sent = _recording(dev)
    dev.rename_preset("New Thing")
    dev.store_preset(140)
    reads = [i for i, x in enumerate(sent) if x[0] == p.FN_STORED_PRESET_READ]
    assert reads and reads[0] < sent.index((0x01, 0x26)), \
        "the dump read must precede the store"
    b = dev.last_store_backup
    assert b.slot == 140 and b.replaced == "Sim Preset 140" and not b.empty
    path = Path(b.path)
    assert path.parent.parent.name == "sim"            # never mixed with a real unit
    assert path.name == "140-Sim_Preset_140.syx"
    pf = presetfile.parse(path.read_bytes())
    assert pf.name == "Sim Preset 140" and pf.source_slot == 140
    assert "Sim Preset 140" in b.line and str(path) in b.line


def test_a_second_backup_never_overwrites_the_first(dev):
    dev.store_preset(140)
    first = Path(dev.last_store_backup.path)
    dev.store_preset(140)
    second = Path(dev.last_store_backup.path)
    assert first != second and first.exists() and second.exists()


@pytest.mark.parametrize("fault", ["silent", "garbage", "truncated", "wrong_slot"])
def test_a_failed_backup_refuses_the_store_and_sends_nothing(dev, tmp_path, fault):
    dev.sim_core.dump_fault = fault
    sent = _recording(dev)
    with pytest.raises(slot_backup.BackupFailed, match="Nothing was sent"):
        dev.store_preset(140)
    assert _stores(sent) == [] and _dumps(sent) == []
    assert _files(tmp_path) == []
    assert dev.slot_name(140).name == "Sim Preset 140"


def test_a_failed_backup_refuses_an_install_before_the_buffer_is_touched(dev, tmp_path):
    dev.sim_core.dump_fault = "silent"
    sent = _recording(dev)
    with pytest.raises(PermissionError):
        dev.install_preset(make_file(name="Incoming"), 140)
    assert _stores(sent) == [] and _dumps(sent) == []
    assert (0x01, 0x27) not in sent, "not even the install's prepare frame"
    assert dev.slot_name(140).name == "Sim Preset 140"


def test_a_backup_that_cannot_be_written_refuses_the_store(dev, tmp_path, monkeypatch):
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x")
    monkeypatch.setenv("TONECOMMAND_BACKUP_DIR", str(blocker))
    sent = _recording(dev)
    with pytest.raises(slot_backup.BackupFailed):
        dev.store_preset(140)
    assert _stores(sent) == []


def test_the_read_retries_then_gives_up_with_the_reason(dev):
    dev.sim_core.dump_fault = "garbage"
    with pytest.raises(slot_backup.BackupFailed, match="checksum"):
        dev.read_preset_dump(140)


def test_an_empty_slot_is_stored_without_a_backup(dev, monkeypatch, tmp_path):
    monkeypatch.setenv("TONECOMMAND_STORE_SLOTS", "386")
    dev.sim_core.dump_fault = "silent"              # a read would fail; none is made
    sent = _recording(dev)
    dev.store_preset(386)
    assert _stores(sent) == [(0x01, 0x26)]
    assert not any(x[0] == p.FN_STORED_PRESET_READ for x in sent)
    b = dev.last_store_backup
    assert b.empty and b.path is None and "was empty" in b.line
    assert _files(tmp_path) == []


def test_a_held_backup_is_not_reused_once_the_slot_changed(dev):
    held = dev.backup_before_store(140)
    # Someone stores to 140 on the front panel in between.
    dev.sim_core.st.presets[140]["name"] = "Panel Edit"
    dev.store_preset(140)
    assert dev.last_store_backup is not held
    assert dev.last_store_backup.replaced == "Panel Edit"


def test_a_held_backup_is_used_by_the_store(dev):
    held = dev.backup_before_store(140)
    sent = _recording(dev)
    dev.store_preset(140)
    assert dev.last_store_backup is held
    assert not any(x[0] == p.FN_STORED_PRESET_READ for x in sent)


# --- the whitelist and the guards are exactly as narrow as before -------------

def test_the_whitelist_still_refuses_before_any_read(dev, tmp_path):
    sent = _recording(dev)
    for call in (lambda: dev.store_preset(509),
                 lambda: dev.backup_before_store(509),
                 lambda: dev.install_preset(make_file(), 509)):
        with pytest.raises(PermissionError, match="refused"):
            call()
    assert sent == [] and _files(tmp_path) == []
    assert get_store_slots() == set(range(133, 149))
    assert not store_slots_path().exists()


def test_the_read_request_has_its_own_guard_and_widens_nothing():
    assert FM9.SENDABLE_FNS == frozenset({0x01, 0x08, 0x0A, 0x0B, 0x0C, 0x0D,
                                          0x0E, 0x13, 0x14, 0x1F})
    assert FM9.dump_read_guard.kinds == frozenset({0x03})
    assert FM9.install_guard.kinds == frozenset({0x77, 0x78, 0x79})
    assert not FM9.guard.permits(0x03)
    frame = p.build_get_stored_preset(300)
    assert frame[5] == 0x03 and frame[6:8] == [300 >> 7, 300 & 0x7F]
    assert p.checksum(frame[1:-2]) == frame[-2]
    with pytest.raises(ValueError):
        p.build_get_stored_preset(512)


def test_the_fm3_cannot_back_up_or_read_dumps():
    from fm9.sim import SimFM3
    fm3 = SimFM3()
    with pytest.raises(Exception, match="(?i)read-only|refus|not"):
        fm3.backup_before_store(5)
    with pytest.raises(Exception, match="(?i)read-only|refus|not"):
        fm3.read_preset_dump(5)


# --- restore: the newest backup goes back byte for byte -----------------------

def test_restore_reproduces_the_slot_byte_for_byte(dev):
    dev.install_preset(make_file(name="Original Tone", chunks=4), 140)
    original = dev.read_preset_dump(140)
    dev.install_preset(make_file(name="Replacement", chunks=3), 140)
    b = dev.last_store_backup
    assert b.replaced == "Original Tone"
    assert Path(b.path).read_bytes() == original
    assert dev.read_preset_dump(140) != original
    out = slot_backup.restore(dev, 140)
    assert out["restored"] == "Original Tone" and out["from"] == b.path
    assert dev.read_preset_dump(140) == original
    # The restore backed up what it replaced, so it can be undone too.
    assert out["backup"]["replaced"] == "Replacement"


def test_restore_refuses_a_file_that_is_not_a_backup_of_that_slot(dev, tmp_path):
    dev.store_preset(140)
    stray = tmp_path / "stray.syx"
    stray.write_bytes(make_file(slot=140))
    with pytest.raises(FileNotFoundError):
        slot_backup.restore(dev, 140, str(stray))
    with pytest.raises(FileNotFoundError):
        slot_backup.restore(dev, 141)                    # nothing on file


def test_sim_backups_never_list_as_real_ones(dev):
    dev.store_preset(140)
    assert slot_backup.list_backups(140, slot_backup.base_for(dev))
    assert slot_backup.list_backups(140) == []           # the real unit's folder


# --- the routes report it ----------------------------------------------------

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "_fm9", _fast(SimFM9(server.reg)))
    monkeypatch.setattr(server, "_gig_mode", {"on": False})
    monkeypatch.setattr(server, "_preset_cache", {"slots": None})
    return TestClient(server.app)


def _b64(raw):
    return base64.b64encode(raw).decode()


def test_install_reports_what_it_replaced(client):
    d = client.post("/api/install/parse", json={"data": _b64(make_file())}).json()
    out = client.post("/api/install", json={"hash": d["hash"], "slot": 140}).json()
    assert out["ok"] is True
    assert out["backup"]["replaced"] == "Sim Preset 140"
    assert out["backup"]["path"] in out["detail"]


def test_install_with_a_failed_backup_is_refused_by_the_route(client):
    server._fm9.sim_core.dump_fault = "silent"
    d = client.post("/api/install/parse", json={"data": _b64(make_file())}).json()
    r = client.post("/api/install", json={"hash": d["hash"], "slot": 140})
    assert r.status_code == 403 and "Nothing was sent" in r.json()["error"]


def test_a_plan_store_says_what_it_replaced():
    dev = _fast(SimFM9(server.reg))
    res = server.run_action(dev, server.Action(kind="store", value=140))
    assert res["ok"] and res["backup"]["replaced"] == "Sim Preset 140"
    assert "replaced: slot" in res["detail"]


def test_list_and_restore_routes_round_trip(client):
    dev = server._fm9
    dev.install_preset(make_file(name="Keep Me"), 141)
    before = dev.read_preset_dump(141)
    d = client.post("/api/install/parse", json={"data": _b64(make_file(name="Oops"))}).json()
    client.post("/api/install", json={"hash": d["hash"], "slot": 141})
    listed = client.get("/api/backups", params={"slot": 141}).json()["backups"]
    assert listed[0]["file"].startswith("141-Keep_Me")
    r = client.post("/api/backups/restore", json={"slot": 141}).json()
    assert r["ok"] is True and r["read_back"] == "Keep Me"
    assert dev.read_preset_dump(141) == before


def test_restore_route_keeps_the_whitelist_and_the_gig_lock(client, monkeypatch):
    server._fm9.store_preset(140)
    path = server._fm9.last_store_backup.path
    r = client.post("/api/backups/restore", json={"slot": 140, "path": path})
    assert r.status_code == 200 and r.json()["ok"] is True
    # A backup on file does not make its slot writable once it leaves the
    # whitelist.
    monkeypatch.setenv("TONECOMMAND_STORE_SLOTS", "133")
    sent = _recording(server._fm9)
    r = client.post("/api/backups/restore", json={"slot": 140})
    assert r.status_code == 403 and "refused" in r.json()["error"]
    assert _stores(sent) == [] and _dumps(sent) == []
    monkeypatch.setattr(server, "_gig_mode", {"on": True})
    assert client.post("/api/backups/restore", json={"slot": 140}).status_code == 423


def test_compose_reports_the_original_not_its_own_intermediate(client):
    r = client.post("/api/compose", json={"target": 142, "base": "5"}).json()
    assert r["backup"]["replaced"] == "Sim Preset 142"
