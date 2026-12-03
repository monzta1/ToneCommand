"""Historical Drive/Compressor/GEQ model names, not selection authority."""
import hashlib
from importlib.resources import files
import json

FIRMWARE = '33.00-beta.20261006'
CACHE_SHA256 = 'fb5b87c1ec635b8ccfcf3ed9f78aaec570598f3ba8573b5d61a32d4a24a1e56d'
MODELS_SHA256 = 'f687db61d37a977d36c839c282abdf15705165e9b8ad6358bea328ff680f9a04'
FAMILIES = {'FUZZ': (118, 44, 0, 87), 'COMP': (46, 37, 12, 19), 'GEQ': (50, 20, 15, 18)}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate effect catalog key')
        result[key] = value
    return result


def _load():
    source = files('devices.axefx3').joinpath('data', 'fw33_effect_models.json').read_bytes()
    if len(source) > 65536:
        raise ValueError('Effect catalog exceeds its bounded size')
    raw = json.loads(source, object_pairs_hook=_unique)
    if (type(raw) is not dict or set(raw) != {'firmware','model_byte','cache_sha256','source','families'}
            or raw['firmware'] != FIRMWARE or type(raw['model_byte']) is not int or raw['model_byte'] != 16
            or raw['cache_sha256'] != CACHE_SHA256 or type(raw['source']) is not str
            or not 1 <= len(raw['source']) <= 300 or type(raw['families']) is not dict
            or set(raw['families']) != set(FAMILIES)):
        raise ValueError('Effect catalog provenance differs')
    for family, (eid, stride, pid, count) in FAMILIES.items():
        record = raw['families'][family]
        if (type(record) is not dict or set(record) != {'effect_id','stride','selector_pid','models'}
                or any(type(record[k]) is not int for k in ('effect_id','stride','selector_pid'))
                or (record['effect_id'],record['stride'],record['selector_pid']) != (eid,stride,pid)
                or type(record['models']) is not dict or set(record['models']) != {str(i) for i in range(count)}
                or any(type(name) is not str or not 1 <= len(name) <= 120 or name.strip() != name
                    or any(not 32 <= ord(char) <= 126 for char in name) for name in record['models'].values())):
            raise ValueError('Effect catalog family shape differs')
    digest = hashlib.sha256(json.dumps(raw['families'], sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()
    if digest != MODELS_SHA256:
        raise ValueError('Effect model names or ordinals changed; new evidence required')
    return raw['families']


def roster(firmware, family):
    if type(firmware) is not str or firmware != FIRMWARE:
        return {}
    if type(family) is not str or family not in FAMILIES:
        raise ValueError('Unknown effect family')
    return {int(i): name for i, name in _load()[family]['models'].items()}


def report(firmware):
    return dict(source_firmware=FIRMWARE, requested_profile=firmware,
        families={family:len(roster(firmware,family)) for family in FAMILIES},
        generic_setter_enabled=False, live_list_fetched=False,
        hardware_verified_in_this_slice=False,
        note='Metadata only. Model names do not authorize any parameter or model write.')
