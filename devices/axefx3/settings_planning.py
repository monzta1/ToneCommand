"""Measured current-sound planning, consumed by the ordinary plan endpoint.

First caller is deliberately one scalar proposal per review. Block bypass,
scene/channel transitions and multi-action execution are not silently enabled
by their separate component measurements. No full rig, model or Store claim.
"""
from copy import deepcopy
from dataclasses import dataclass
import json

from fm9.device import ReadOnly
from fm9.registry import Registry
from . import settings_map as measured
from .settings_writer import SettingEdit, SettingsWriter


SYSTEM = ('Translate the player\'s tone request into a measured current-sound '
    'adjustment on the Axe-Fx III. Use only the settings in DEVICE LIMITS. '
    'This initial caller accepts one scalar adjustment per proposal, not a new '
    'preset or multiple steps. Never invent state, models or controls. If the '
    'request cannot be met within this scope, ask a clear question or explain '
    'the limitation instead of claiming a full build. Do not claim listening '
    'to audio, a measured loudness limit or exact artist reproduction.')
SCHEMA = {'type':'object','additionalProperties':False,
    'properties':{'summary':{'type':'string'},
        'clarification':{'type':['string','null']},
        'actions':{'type':'array','maxItems':1,'items':{'type':'object',
            'additionalProperties':False,'properties':{
                'kind':{'type':'string','enum':['set_param']},
                'block':{'type':'string'},'instance':{'type':'integer','enum':[1]},
                'param':{'type':'string'},'value':{'type':'number'},'reason':{'type':'string'}},
            'required':['kind','block','instance','param','value','reason']}}},
    'required':['summary','clarification','actions']}
SHAPE = json.dumps(SCHEMA)
FIELDS = dict(kind=None, block=None, instance=1, param=None, value=None,
    bypassed=None, type_name=None, position=None, ref=None, bank=None, pedal=None, reason='')


def proposal(actions, preset):
    """Strict raw admission before Action can coerce booleans or extra fields."""
    if type(actions) is not list or len(actions)!=1 or type(actions[0]) is not dict:
        raise ValueError('This initial FX3 AI caller accepts one current-sound setting per proposal')
    raw = actions[0]
    if set(raw)-set(FIELDS):
        raise ValueError('Unknown action fields are not supported')
    action = dict(FIELDS,**raw)
    if (action['kind']!='set_param' or type(action['kind']) is not str
            or type(action['block']) is not str or type(action['param']) is not str
            or not 1<=len(action['block'])<=64 or not 1<=len(action['param'])<=100
            or type(action['instance']) is not int or action['instance']!=1
            or type(action['reason']) is not str or len(action['reason'])>2048):
        raise ValueError('Only a measured setting on instance 1 is supported; no Store or transitions')
    if any(v is not None for k,v in action.items() if k not in ('kind','block','instance','param','value','reason')):
        raise ValueError('Irrelevant non-null action fields are refused')
    reg = Registry()
    try:
        family,_ = reg.resolve_block(action['block'],1)
    except (KeyError,ValueError) as error:
        raise ValueError('That effect has no measured FX3 planning support') from error
    # Exact shared identifiers only. Empty labels or ambiguous display labels
    # must not accidentally resolve to the first setting in a family.
    spec = next((reg.spec(family,pid,1) for fam,pid in measured.PARAMS
        if fam==family and reg.spec(family,pid,1).name==action['param']),None)
    if spec is None or measured.lookup(family,spec.param_id) is None:
        raise ValueError('That parameter has no measured FX3 mapping')
    edit = SettingEdit(preset,family,spec.param_id,action['value'])
    action.update(block=family,param=spec.name,value=float(edit.value))
    return action,edit


@dataclass(frozen=True)
class Context:
    baseline: str
    entries: tuple

    @property
    def state(self):
        return json.loads(self.baseline)


def inspect(dev):
    """Fresh complete observation plus measured independent scalar displays."""
    if type(dev) is not SettingsWriter:
        raise ReadOnly('The explicit measured settings writer must be selected')
    with dev._lock:
        dev._identity()
        initial = dev.capture().data()
        entries = []
        reg = Registry()
        for (family,pid),row in measured.PARAMS.items():
            fixture = measured.FIXTURES[family]
            blocks = [b for b in initial['status'] if b['effect_id']==fixture.effect_id]
            words = initial['bulk'].get(str(fixture.effect_id))
            if (len(blocks)!=1 or blocks[0]['channel']!=0 or blocks[0]['channels_supported']!=4
                    or (fixture.bypassed is not None and blocks[0]['bypassed'] is not fixture.bypassed)
                    or words is None or len(words)!=fixture.words
                    or any(words[p]!=v for p,v in fixture.required_words)
                    or any(m[8]==fixture.effect_id and m[9] in (row.word,*fixture.protected_modifiers)
                        for m in initial['modifiers'])):
                continue
            edit = SettingEdit(initial['preset'][0],family,pid,row.dmin)
            observed = dev._observe(edit)
            if observed['state']!=initial:
                raise ReadOnly('The current sound changed during planning inspection')
            shown = observed['shown']
            lo,hi = row.dmin,row.dmax
            if row.max_delta is not None:
                lo,hi = max(lo,shown-row.max_delta),min(hi,shown+row.max_delta)
            entries.append((family,pid,reg.spec(family,pid,1).name,row.label,shown,lo,hi,row.step))
        if not entries:
            raise ReadOnly('No measured settings match this sound; models, channels or dependencies differ')
        if dev.capture().data()!=initial:
            raise ReadOnly('Current sound changed during planning inspection')
        return Context(json.dumps(initial,sort_keys=True),tuple(entries))


def plan_note(context):
    lines = ['DEVICE LIMITS: Axe-Fx III, measured current sound only.',
        'One set_param action on an available instance 1/channel A setting below.',
        'No add_block, reorder, model/cab selection, level, channel, bypass, scene,',
        'controller, rename or Store in this initial consuming workflow.',
        'Other scenes sharing A share this setting. Existing bypass stays unchanged.',
        'Available settings (family / exact parameter / current / allowed range / step):']
    for family,_,name,label,current,lo,hi,step in context.entries:
        lines.append(f'{family} / {name} ({label}) / {current:g} / {lo:g}..{hi:g} / {step:g}')
    return '\n'.join(lines)


def validate(raw, context):
    if type(raw) is not dict or set(raw)-{'summary','clarification','actions'}:
        raise ValueError('Malformed FX3 planner reply')
    summary,question = raw.get('summary'),raw.get('clarification')
    if (type(summary) is not str or len(summary)>12000
            or (question is not None and (type(question) is not str or len(question)>4000))):
        raise ValueError('Planner summary/question must be bounded text')
    if question and question.strip():
        return dict(summary=summary,clarification=question,actions=[])
    if raw.get('actions')==[]:
        return dict(summary=summary,clarification=question,actions=[])
    action,edit = proposal(raw.get('actions'),context.state['preset'][0])
    entries = [e for e in context.entries if e[:2]==(edit.family,edit.param_id)]
    if len(entries)!=1 or not entries[0][5]-1e-8<=edit.value<=entries[0][6]+1e-8:
        raise ValueError('Setting is unavailable or outside its measured current-sound bounds')
    return dict(summary=summary,clarification=None,actions=[action])


def plan_for(host, body, cancel=None, on_status=None):
    """Actual /api/plan and streaming caller, never the generic FM9 executor."""
    if body.whole_rig or body.name or body.scenes:
        return dict(error='This initial FX3 workflow adjusts the current sound, not a new preset or scenes',read_only=True)
    host._afx3_edit_workflow.discard()
    with host._lock:
        dev = host.device_context().adapter
        if host._gig_mode['on'] or host._profile['loaded'] or host._plan_revisions:
            raise ReadOnly('Finish the pending plan, disable Gig Lock and use the live current sound')
        context = inspect(dev)
    if not host._hold_settings(cancel,on_status):
        return dict(error='stopped')
    try:
        raw = host.planner.plan(body.prompt,
            json.dumps({'preset':context.state['preset'],'scene':context.state['scene']}),
            plan_note(context),system=SYSTEM,shape=SHAPE,schema=deepcopy(SCHEMA),
            validate=lambda reply:validate(reply,context))
    finally:
        host._settings_lock.release()
    if cancel is not None and cancel.is_set():
        return dict(error='stopped')
    # Validate again: no backend wrapper or injected metadata may authorize a SET.
    result = validate({k:raw.get(k) for k in ('summary','clarification','actions')},context)
    for key in ('backend','model','attempts','plan_quality'):
        if key in raw: result[key] = raw[key]
    if not result['actions']:
        return result
    with host._lock:
        if host.device_context().adapter is not dev or dev.capture().data()!=context.state:
            raise ReadOnly('Device or current sound changed while AI was planning; request a fresh proposal')
    # prepare owns the same non-reentrant host lock. It rechecks both the
    # connection object and original observation inside that lock, so the
    # gap after the above read does not authorize planning against new state.
    ticket = host._afx3_edit_workflow.prepare(result['actions'],
        expected_preset=context.state['preset'][0],expected_scene=context.state['scene'],
        whole_rig=False,expected_writer=dev,expected_observation=context.state)
    result.update(ticket,afx3_edit=True,afx3_ticket=deepcopy(ticket),
        device=dict(preset=dict(number=ticket['expected_preset'],name=context.state['preset'][1]),
            scene=dict(number=ticket['expected_scene'])),
        values={result['actions'][0]['param']:ticket['change']['before']},
        cab_selection=None,whole_rig=False,request=body.prompt)
    return result
