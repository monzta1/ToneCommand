"""Metadata does not create device capabilities or enable any model write."""
import json
from pathlib import Path
import pytest
from devices.axefx3 import effect_catalog as catalog


def test_complete_read_only_model_counts_and_fresh_mappings():
    assert {family:len(catalog.roster(catalog.FIRMWARE,family)) for family in catalog.FAMILIES} == {'FUZZ':87,'COMP':19,'GEQ':18}
    assert catalog.roster(catalog.FIRMWARE,'FUZZ')[8] == 'T808 Mod'
    values = catalog.roster(catalog.FIRMWARE,'FUZZ')
    values[8] = 'not a model'
    assert catalog.roster(catalog.FIRMWARE,'FUZZ')[8] == 'T808 Mod'
    assert catalog.report(catalog.FIRMWARE)['generic_setter_enabled'] is False
    assert catalog.report(catalog.FIRMWARE)['hardware_verified_in_this_slice'] is False


@pytest.mark.parametrize('firmware', ['33.02','97.00',None,33])
def test_unrecognized_source_profile_never_inherits_a_catalog(firmware):
    assert catalog.roster(firmware,'FUZZ') == {}


@pytest.mark.parametrize('change', ['ordinal','selector','firmware','duplicate'])
def test_altered_catalog_fails_closed(tmp_path, monkeypatch, change):
    source = Path(__file__).resolve().parents[1] / 'devices/axefx3/data/fw33_effect_models.json'
    value = json.loads(source.read_text(encoding='utf-8'))
    if change == 'ordinal':
        value['families']['FUZZ']['models']['8'] = 'Different name'
    elif change == 'selector':
        value['families']['FUZZ']['selector_pid'] = 1
    elif change == 'firmware':
        value['firmware'] = '33.02'
    folder = tmp_path / 'data'
    folder.mkdir()
    (folder/'fw33_effect_models.json').write_text(
        '{"families":{},"families":{}}' if change=='duplicate' else json.dumps(value), encoding='utf-8')
    monkeypatch.setattr(catalog,'files',lambda package:tmp_path)
    with pytest.raises(ValueError):
        catalog.roster(catalog.FIRMWARE,'FUZZ')
