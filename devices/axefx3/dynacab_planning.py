"""Bounded native Dyna-Cab requests through the shared current-sound workflow.

No legacy IR fallback, hidden mode conversion, new transport or preset Store.
The recorded catalog is planner data, never native execution authority.
"""
from copy import deepcopy
from dataclasses import dataclass
import json
import math

from fm9.device import ReadOnly
from .batch_settings import BatchSettingsWriter
from .dynacab_writer import DynaCabWriter
from .dynacab_map import DynaCabEdit, CONTROLS, measured_catalog
from .settings_schema import SCALAR_SCHEMA

PARAMETERS = {key:'DYNACAB_'+key.upper() for key in CONTROLS}
SOURCE_CHOICES = (
    dict(value='factory_ir', label='Factory IR', available=False),
    dict(value='user_ir', label='User IR', available=False),
    dict(value='dynacab', label='Dyna-Cab', available=True),
)
SYSTEM = ('Translate the player request into a native Dyna-Cab adjustment on '
    'existing Cab1/A/IR1. Use only the independently observed controls below. '
    'At most four unique cabinet/microphone/position/distance edits, or ONE '
    'explicit mode edit by itself. Never silently convert Legacy to Dyna-Cab, '
    'substitute a Factory/User IR, add blocks, or promise a full preset. '
    'Ask a concise clarification if the request exceeds this scope. '
    'Describe cabinet and microphone names and physical units, not ordinals. '
    'Do not claim listening, an exact tone match or a physical volume limiter.')
SCHEMA = deepcopy(SCALAR_SCHEMA)
SCHEMA['properties']['actions']['maxItems'] = 4
_item = SCHEMA['properties']['actions']['items']
_item['properties']['block'] = dict(type='string', enum=['CABINET'])
_item['properties']['param']['enum'] = list(PARAMETERS.values())
_item['properties']['type_name'] = dict(type='string', enum=['dynacab'])
_item['required'].append('type_name')


class DynaCabBatchWriter(BatchSettingsWriter, DynaCabWriter):
    """Closed four-edit caller on the existing batch and native SET engines."""
    LIMIT = 4

    def review_settings(self, edits):
        with self._lock:
            self._batch_review, self._review = None, None
            if type(edits) is not tuple:
                raise ValueError('An immutable tuple of Dyna-Cab edits is required')
            if any(type(e) is DynaCabEdit and e.control == 'mode' for e in edits) and len(edits) != 1:
                raise ValueError('Cab mode conversion must be a separate explicit review')
            return super().review_settings(edits)


def proposal(actions, preset, scene=None):
    from .settings_planning import FIELDS
    if type(actions) is not list or not 1 <= len(actions) <= 4:
        raise ValueError('One to four unique native Dyna-Cab edits required')
    admitted, edits, seen = [], [], set()
    for raw in actions:
        if type(raw) is not dict or set(raw)-set(FIELDS):
            raise ValueError('Unknown Dyna-Cab action fields')
        action = dict(FIELDS, **raw)
        allowed = {'kind','block','instance','param','value','type_name','reason'}
        if (action['kind'] != 'set_param' or type(action['block']) is not str
                or action['block'].casefold() not in ('cab','cabinet')
                or type(action['instance']) is not int or action['instance'] != 1
                or action['type_name'] != 'dynacab'
                or type(action['reason']) is not str or len(action['reason']) > 2048
                or any(v is not None for k,v in action.items() if k not in allowed)):
            raise ValueError('Explicit native Dyna-Cab source and existing Cab1/A/IR1 only')
        keys = [key for key,param in PARAMETERS.items() if param == action['param']]
        if len(keys) != 1 or keys[0] in seen:
            raise ValueError('One exact, unique native Dyna-Cab control required')
        key, value = keys[0], action['value']
        if CONTROLS[key].labels:
            if type(value) not in (int,float) or not math.isfinite(value) or value != int(value):
                raise ValueError('An exact measured enum value is required')
            value = int(value)
        edit = DynaCabEdit(preset, key, value)
        seen.add(key)
        action.update(block='CABINET', value=float(edit.value))
        admitted.append(action)
        edits.append(edit)
    if 'mode' in seen and len(edits) != 1:
        raise ValueError('Mode change must be a separate explicit proposal, never a hidden conversion')
    return admitted, tuple(edits)


@dataclass(frozen=True)
class Context:
    baseline: str
    controls: tuple
    batch: bool = True
    batch_scope: str = 'dynacab'

    @property
    def state(self):
        return json.loads(self.baseline)


def inspect(dev):
    if type(dev) is not DynaCabBatchWriter:
        raise ReadOnly('Select the explicit measured Dyna-Cab caller')
    with dev._lock:
        dev._identity()
        initial = dev.capture().data()
        entries = []
        for key,row in CONTROLS.items():
            if key != 'mode' and initial['bulk'].get('62', [])[31:32] != [1]:
                continue
            edit = DynaCabEdit(initial['preset'][0], key, 0)
            shown = dev._setting_display(edit, initial)
            entries.append((key, shown))
        if dev.capture().data() != initial:
            raise ReadOnly('Dyna-Cab sound changed during planning observation')
        dev._identity()
        return Context(json.dumps(initial, sort_keys=True), tuple(entries))


def plan_note(context):
    catalog = measured_catalog()
    lines = ['DEVICE LIMITS: native Dyna-Cab only, existing Cab1/A/IR1.',
        'Use set_param, block CABINET, instance1, type_name dynacab and exact parameter below.',
        'Up to four unique non-mode controls. Mode requires ONE separate explicit action.',
        'Factory IR, User IR and Dyna-Cab are distinct. Factory/User IR writes are not enabled by this caller.',
        'No set_cab/IR fallback, add_block, other channel/slot, level, bypass, route, controller, scene or Store.',
        'Preserve all other settings. Other scenes sharing Cab A share these controls.',
        'Position0=Cap,10=Edge, step0.01; distance0..24cm, step0.01. Do not promise a spectral direction or tone match.']
    for key,shown in context.controls:
        row = CONTROLS[key]
        lines.append(f'{PARAMETERS[key]}: current {row.describe(shown)}; allowed0..{row.maximum:g}')
        if row.labels:
            lines.extend(f'{n}: {name}' for n,name in enumerate(row.labels))
    lines.append(f'Recorded catalog context: {catalog.context.chassis}/{catalog.context.firmware}; metadata is not authority.')
    return '\n'.join(lines)


def validate(raw, context):
    if type(raw) is not dict or set(raw)-{'summary','clarification','actions'}:
        raise ValueError('Malformed Dyna-Cab planner reply')
    summary, question = raw.get('summary'), raw.get('clarification')
    if (type(summary) is not str or len(summary) > 12000
            or question is not None and (type(question) is not str or len(question) > 4000)):
        raise ValueError('Bounded summary and clarification text required')
    if question and question.strip() or raw.get('actions') == []:
        return dict(summary=summary, clarification=question, actions=[])
    actions, edits = proposal(raw.get('actions'), context.state['preset'][0], context.state['scene'])
    available = dict(context.controls)
    if any(edit.control not in available for edit in edits):
        raise ValueError('This control is unavailable in the observed Cab mode; no automatic conversion')
    return dict(summary=summary, clarification=None, actions=actions)
