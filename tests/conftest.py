import os
import pytest
import sys
from pathlib import Path

# CI runs `pytest tests/ -q`, and the bare pytest entry point does NOT put the
# working directory on sys.path the way `python -m pytest` does. tools/ is not
# an installed package (pyproject ships fm9 and server only), so importing a
# tool in a test fails at collection without this. Doing it in conftest also
# removes an accidental dependency on collection order: a module-scope import
# of tools used to work only if some earlier test module had already inserted
# the root as a side effect.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_3302_writer_flag(monkeypatch):
    """The developer's opt-in must never silently select a writer in tests."""
    monkeypatch.delenv('TONECOMMAND_AXEFX3_REVIEWED_AMP_3302', raising=False)


# Tests run with a configured store range (the empty-default behavior has
# its own dedicated tests in test_store_config.py).
os.environ.setdefault("TONECOMMAND_STORE_SLOTS", "133-148")




@pytest.fixture(autouse=True)
def fm9_editor_offset():
    """#308: an FM3 handle sets the module-wide preset numbering to 0-based.
    Put the FM9's back after every test so one FM3 test cannot renumber the
    presets every later test reads."""
    from fm9 import protocol
    yield
    protocol.set_editor_offset(protocol.FM9_EDITOR_OFFSET)


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """Never read the developer's real .env, in ANY test module.

    _env falls back to that file when a variable is ABSENT, so a real line
    still reaches a test that has not deleted the variable. This lived in one
    test module first, where an autouse fixture covers only that module: the
    openai and grok suites stayed exposed, and with a realistic .env present
    they read PLANNER_BASE_URL out of it and opened a connection - at a live
    CLIProxyAPI on 8317, that means POSTing the test prompt at the real
    router. Belongs here, where it covers every module.

    Every variable the planner reads has to be in the list below. The two
    Claude model variables were added by this PR and left out of it, so a
    developer with CLAUDE_CLI_MODEL exported got a false failure from the
    test asserting the built-in default - the same ambient-env leak, one PR
    later.
    """
    from fm9 import planner, share
    monkeypatch.setattr(planner, "_env_path", lambda: tmp_path / ".env")
    # Third time, same lesson. share.endpoint() gained a .env fallback the day
    # the service was deployed, because reading only os.environ meant the
    # documented setup left sharing silently dark. Within a minute a test
    # asserting "no service, work is queued locally" was reading the
    # developer's live endpoint out of the real file. Any module that falls
    # back to .env belongs in this fixture the moment it gains the fallback.
    monkeypatch.setattr(share, "_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("TONECOMMAND_SHARE_URL", raising=False)
    # The same lesson, one file later. store_slots.json is the boundary that
    # decides which of the owner's 512 presets may be overwritten, and tests
    # that exercise the endpoint were isolating it one by one. A test that
    # forgot wrote to the real file, and the suite twice widened Moncy's live
    # whitelist to every slot on the unit, paid content included. Relying on
    # each test to remember is the wrong shape for a safety boundary, so it
    # is pinned here for every module whether the test asks or not.
    monkeypatch.setenv("TONECOMMAND_STORE_SLOTS_FILE",
                       str(tmp_path / "store_slots.json"))
    # #349: the owner's preset numbering choice relabels every slot, so a
    # test that sets it must never write the developer's real file.
    monkeypatch.setenv("TONECOMMAND_PRESET_NUMBERING_FILE",
                       str(tmp_path / "preset_numbering.json"))
    # Fourth time, same lesson, and this one hangs rather than corrupts. Tests
    # reach get_fm9(), which opens the real MIDI port when one is there. With
    # the app running and holding that port, the whole suite blocks: it ran
    # for ten minutes and was killed, with nothing to say which test was
    # stuck. A test suite must not need the developer to quit their own
    # program first, and it must never write to the rig it happens to find.
    # The simulator is a real implementation, so nothing is lost by pinning
    # it here for every module whether the test asks or not.
    monkeypatch.setenv("TONECOMMAND_SIM", "1")
    # Fifth time, same lesson, and this one downloads. /api/acquire routes a
    # catalogued artist through fm9.gallery's verified fetch (#157), and a
    # test that faked acquire._download only found "Periphery" in the real
    # catalog and pulled the real zip from fractalaudio.com. The gallery's
    # downloader refuses here unless a test replaces it, and its cache
    # lands in tmp_path, never in the developer's ~/.tonecommand.
    from fm9 import gallery
    import server
    # #293: pending downloaded bytes must not survive into another test.
    # Replace the dictionary for this test; do not clear a retained object.
    monkeypatch.setattr(server, "_install_cache", {})

    def _no_network(url):
        raise AssertionError(f"a test reached the network for {url}; "
                             "replace fm9.gallery._download with a fake")
    monkeypatch.setattr(gallery, "_download", _no_network)
    monkeypatch.setenv("TONECOMMAND_CACHE_DIR", str(tmp_path / "cache"))
    # #350: every store now backs the slot up first. Those copies land in
    # tmp_path, never in the developer's ~/.tonecommand/backups.
    monkeypatch.setenv("TONECOMMAND_BACKUP_DIR", str(tmp_path / "backups"))
    for name in ("PLANNER_BACKEND", "PLANNER_BASE_URL", "PLANNER_MODEL",
                 "PLANNER_API_KEY", "PLANNER_TIMEOUT", "PLANNER_MAX_TOKENS",
                 "GROK_CLI_MODEL", "ANTHROPIC_API_KEY",
                 "CLAUDE_CLI_MODEL", "CLAUDE_API_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path / ".env"


@pytest.fixture
def axefx3_observation_clock(monkeypatch):
    """An immediate fake port models packet time, not host scheduling delays.

    Only explicitly requesting injected-port fixtures use this clock. Real
    writer/review clocks and all production request deadlines stay unchanged.
    Deadline-negative reader tests can still supply their own clock.
    """
    from types import SimpleNamespace
    from devices.axefx3 import live_observation
    ticks=[0]
    def now():
        ticks[0]+=1
        return ticks[0]/1000
    clock=SimpleNamespace(monotonic=now,sleep=lambda _:None)
    monkeypatch.setattr(live_observation,'time',clock)
    return clock


@pytest.fixture
def signed():
    """Build an /api/apply body that names its reviewed revision.

    A multi-action plan must say which revision it was reviewed as, or the
    server refuses it. That check used to be skippable by simply omitting the
    field, which made every protection built on it optional; closing that hole
    means test callers now have to do what the real UI does.

    The actions are parsed into `Action` first, because that is what the
    server digests, and the model fills defaults (`instance=1`, `reason=""`)
    that change the fingerprint.
    """
    import server

    def build(actions, **extra):
        parsed = [server.Action(**a) for a in actions]
        body = {"actions": actions,
                "plan_digest": server.register_revision(parsed, "test")}
        body.update(extra)
        return body
    return build


@pytest.fixture(autouse=True)
def _keys_in_tmp(tmp_path, monkeypatch):
    """#340: the access key and the connector password are real secrets in
    the install folder; a test makes its own, never touches those."""
    monkeypatch.setenv("TONECOMMAND_ACCESS_KEY_FILE", str(tmp_path / "access_key.txt"))
    monkeypatch.setenv("TONECOMMAND_CLIPROXY_KEY_FILE", str(tmp_path / "cliproxy_key.txt"))
    from fm9 import access
    monkeypatch.setattr(access, "user_dir", lambda: tmp_path / "home-tonecommand")


@pytest.fixture(autouse=True)
def _no_hardware_in_device_discovery(monkeypatch):
    """The device list must not depend on what is plugged into the machine.

    `server.available_devices()` probes the MIDI bus for a BOSS IR-2, because
    a player who plugs a pedal in should not also have to set an environment
    variable. That probe makes discovery environment-dependent, which would
    pass in CI (no pedal) and fail on the maintainer's desk (pedal), or the
    reverse once someone else contributes. Every test therefore runs with the
    probe off, and the two tests that care about it patch it back on
    explicitly. A test opting in is visible; a test accidentally depending on
    hardware is not.
    """
    import server
    # #291: Starlette's TestClient sends "Host: testserver"; the real server
    # answers only to this machine's names.
    monkeypatch.setattr(server, "_TRUSTED_HOSTS", server._TRUSTED_HOSTS | {"testserver"})
    # #340: the access key is tested on its own in tests/test_security_review.py.
    monkeypatch.setattr(server, "_REQUIRE_ACCESS_KEY", False)
    monkeypatch.setenv("TONECOMMAND_NO_BROWSER", "1")
    monkeypatch.setattr(server, "_ir2_port_present", lambda: False)
    # #209: the detected list reads the same bus, so it is off for the same
    # reason; tests/test_device_catalog.py turns the real one back on.
    monkeypatch.setattr(server, "detected_devices", lambda: [])
    # #258: discovery also reads USB identity; an instrument on the desk's
    # USB must not leak into tests, and learned profiles on this machine
    # must not either. Tests that need them pass their own.
    from devices import catalog, usb
    monkeypatch.setattr(usb, "list_usb", lambda *a, **k: [])
    monkeypatch.setattr(catalog, "PROFILE_DIRS", (catalog.DEVICES_DIR / "profiles",))
    # #212: Report a problem lists the MIDI ports; with the real bus behind
    # it every report-building test depended on the machine (and aborted in
    # a sandbox with no MIDI service). tests/test_report_bus.py puts it back.
    from types import SimpleNamespace
    from fm9 import diagnostics
    monkeypatch.setattr(diagnostics, "_midi", lambda: SimpleNamespace(
        port_names=lambda *a, **k: [], output_names=lambda *a, **k: []))


# --- #196: one CI shard of the suite ------------------------------------------
# `--shard I/N` keeps the files tests/shard.py deals to shard I and deselects
# the rest. The deal depends only on the collected node ids, so every xdist
# worker computes the same one. CI's account job proves the shards together
# executed exactly the collection.

def pytest_addoption(parser):
    parser.addoption("--shard", default=None, metavar="I/N",
                     help="run shard I (0-based) of N: whole files, count-balanced (#196)")


def _shard_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "tonecommand_test_shard", Path(__file__).with_name("shard.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pytest_collection_modifyitems(config, items):
    spec = config.getoption("--shard")
    if not spec:
        return
    shard = _shard_module()
    index, total = shard.parse(spec)
    counts = shard.counts_of(i.nodeid for i in items)
    mine = set(shard.deal(counts, total, shard.load_weights())[index])
    keep = [i for i in items if shard.file_of(i.nodeid) in mine]
    dropped = [i for i in items if shard.file_of(i.nodeid) not in mine]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = keep
