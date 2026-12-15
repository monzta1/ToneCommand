"""The planner's vocabulary must not confuse FM9 IDs and FX3 words."""
from dataclasses import FrozenInstanceError
import math
import pytest
from devices.axefx3 import settings_map as m
from fm9.registry import Registry


def test_26_settings_resolve_to_the_shared_registry_without_enabling_it():
    reg = Registry()
    assert len(m.PARAMS) == 26 and len(m.FIXTURES) == 8
    for (family, pid), setting in m.PARAMS.items():
        spec = reg.spec(family, pid, 1)
        assert spec.family == family and spec.param_id == pid
        fixture = m.FIXTURES[family]
        assert fixture.channel == 0 and fixture.instance == 1 and fixture.chassis == 'mk2'
        assert fixture.firmware == m.FIRMWARE and fixture.identity_sha256 == m.IDENTITY_SHA256
        assert fixture.evidence.startswith('https://github.com/')
        assert 0 <= setting.word < fixture.words // 4
    assert m.lookup('DELAY', 0).word == 17
    assert m.lookup('REVERB', 0).word == 13
    assert m.lookup('DISTORT', 11).word == 1


@pytest.mark.parametrize('args', [('DELAY', 17), ('WAH', 0), ('DISTORT', 1), ('FUZZ', 1, 2), ('FUZZ', True), ('FUZZ', 1, True), (None, 1)])
def test_unknown_and_mistyped_lookups_are_not_promoted(args):
    assert m.lookup(*args) is None


def test_maps_and_rows_are_immutable():
    with pytest.raises(TypeError):
        m.PARAMS[('FUZZ', 1)] = None
    with pytest.raises(TypeError):
        m.FIXTURES['FUZZ'] = None
    with pytest.raises(FrozenInstanceError):
        m.lookup('FUZZ', 1).word = 99


@pytest.mark.parametrize('key', list(m.PARAMS))
def test_bounds_steps_bulk_scales_and_roundtrip(key):
    row = m.PARAMS[key]
    for value in (row.dmin, row.dmax):
        assert row.check(value) == value
        assert abs(row.from_word(row.expected_word(value))-value) <= (row.bulk_max-row.bulk_min)/65534
    for value in (True, None, '0', math.nan, math.inf, row.dmin-row.step, row.dmax+row.step, row.dmin+row.step/2):
        with pytest.raises(ValueError):
            row.check(value)


def test_distinct_zero_laws_and_fixture_dependencies_are_retained():
    assert m.lookup('DELAY', 14).zero_scalar == .5
    assert m.lookup('COMP', 0).zero_scalar == .75
    assert m.lookup('GEQ', 0).zero_scalar == .5
    assert m.lookup('CHORUS', 10).zero_scalar == 0
    assert m.lookup('PHASER', 5).zero_scalar is None
    assert m.lookup('DISTORT', 11).max_delta == 1
    assert m.FIXTURES['DELAY'].display_checks == ((9, 'NONE'),)
    assert m.FIXTURES['COMP'].protected_modifiers == (6, 16)
    assert m.FIXTURES['GEQ'].required_words == ((15, 4),)


@pytest.mark.parametrize('word', [-1, 65535, True, 1.0, None])
def test_malformed_bulk_words_refused(word):
    with pytest.raises(ValueError):
        m.lookup('GEQ', 0).from_word(word)
