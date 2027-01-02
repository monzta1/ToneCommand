"""Measured current-sound planning, consumed by the ordinary plan endpoint.

Each explicit caller admits one proposal per review. The separate transition
opt-in admits measured bypass/existing scene recall; the model opt-in also
admits the two qualified shared Amp A resets. No channel assignments,
multi-action builds, unmeasured model choices or Store are enabled.
"""
from copy import deepcopy
from dataclasses import dataclass, replace
import json

from fm9.device import ReadOnly
from fm9.registry import Registry
from . import settings_map as measured
from .settings_writer import SettingEdit, SettingsWriter
from .current_writer import CurrentSoundWriter, TransitionEdit, BYPASS_FAMILIES
from .model_writer import ModelCurrentWriter,ModelEdit,MODELS
from .staged_model_writer import StagedModelWriter,SOURCES
from .batch_settings import BatchSettingsWriter
from .settings_schema import SCALAR_SCHEMA
from .batch_profiles import BATCH_WRITER_TYPES,SCOPES,scope_for
from . import dynacab_planning as dynacab

WRITER_TYPES = (SettingsWriter,CurrentSoundWriter,ModelCurrentWriter,StagedModelWriter,*BATCH_WRITER_TYPES)
CONSUMER_BATCH_LIMIT = 2
CONSUMER_BATCH_TARGETS = frozenset({('REVERB',11),('REVERB',0)})


SYSTEM = ('Translate the player\'s tone request into a measured current-sound '
    'adjustment on the Axe-Fx III. Use only the settings in DEVICE LIMITS. '
    'This initial caller accepts one scalar adjustment per proposal, not a new '
    'preset or multiple steps. Never invent state, models or controls. If the '
    'request cannot be met within this scope, ask a clear question or explain '
    'the limitation instead of claiming a full build. Do not claim listening '
    'to audio, a measured loudness limit or exact artist reproduction. '
    'Interpret familiar player block names through the host vocabulary below. '
    'Do not ask the player to use internal family identifiers merely because '
    'Amp or Drive has a different registry name. The vocabulary adds no rights.')
SCHEMA = deepcopy(SCALAR_SCHEMA)
BATCH_SCHEMA = deepcopy(SCALAR_SCHEMA)
BATCH_SCHEMA['properties']['actions']['maxItems'] = CONSUMER_BATCH_LIMIT
SHAPE = json.dumps(SCHEMA)
TRANSITION_SYSTEM = SYSTEM.replace('one scalar adjustment','one measured setting, effect bypass or existing scene recall')
TRANSITION_SCHEMA = deepcopy(SCHEMA)
_item = TRANSITION_SCHEMA['properties']['actions']['items']
_item['properties']['kind']['enum'] = ['set_param','set_bypass','set_scene']
_item['properties']['block']['type'] = ['string','null']
_item['properties']['param']['type'] = ['string','null']
_item['properties']['value']['type'] = ['number','null']
_item['properties']['bypassed'] = {'type':['boolean','null']}
_item['required'].append('bypassed')
MODEL_SCHEMA = deepcopy(TRANSITION_SCHEMA)
_model_item = MODEL_SCHEMA['properties']['actions']['items']
_model_item['properties']['kind']['enum'].append('set_type')
_model_item['properties']['type_name']={'type':['string','null']}
_model_item['required'].append('type_name')
FIELDS = dict(kind=None, block=None, instance=1, param=None, value=None,
    bypassed=None, type_name=None, position=None, ref=None, bank=None, pedal=None, reason='')


def batch_proposal(actions,preset,scene,scope='reverb'):
    """The consuming pilot is narrower than the unregistered eight-row core."""
    if scope == 'dynacab':
        return dynacab.proposal(actions,preset,scene)
    if type(scope) is not str or scope not in SCOPES:
        raise ValueError('Unknown measured batch scope')
    profile=SCOPES[scope]
    if type(actions) is not list or not 1<=len(actions)<=profile.limit:
        raise ValueError(f'Use {profile.description} per reviewed batch')
    admitted,edits,seen=[],[],set()
    for raw in actions:
        action,edit=proposal([raw],preset,scene)
        if type(edit) is not SettingEdit or (edit.family,edit.param_id) not in profile.targets:
            raise ValueError(f'Only {profile.description} in this batch profile')
        key=(edit.family,edit.param_id)
        if key in seen:raise ValueError('No repeated settings in a reviewed batch')
        seen.add(key);admitted.append(action);edits.append(edit)
    return admitted,tuple(edits)


def proposal(actions, preset, scene=None):
    """Strict raw admission before Action can coerce booleans or extra fields."""
    if type(actions) is not list or len(actions)!=1 or type(actions[0]) is not dict:
        raise ValueError('This initial FX3 AI caller accepts one current-sound setting per proposal')
    raw = actions[0]
    if set(raw)-set(FIELDS):
        raise ValueError('Unknown action fields are not supported')
    action = dict(FIELDS,**raw)
    if action['kind']=='set_type':
        allowed={'kind','block','instance','reason','type_name'}
        if (type(action['instance']) is not int or action['instance']!=1
                or type(action['block']) is not str or action['block'].lower() not in ('amp','distort')
                or type(action['reason']) is not str or len(action['reason'])>2048
                or any(v is not None for k,v in action.items() if k not in allowed)):
            raise ValueError('Only one exact measured Amp1/A model reset, with no irrelevant fields')
        edit=ModelEdit(preset,scene,action['type_name'])
        action['block']='DISTORT'
        return action,edit
    if action['kind'] in ('set_bypass','set_scene'):
        if (type(action['instance']) is not int or action['instance']!=1
                or type(action['kind']) is not str or type(action['reason']) is not str
                or len(action['reason'])>2048):
            raise ValueError('One explicit instance1 measured action required')
        allowed = {'kind','instance','reason','value'} if action['kind']=='set_scene' else {'kind','instance','reason','block','bypassed'}
        if any(v is not None for k,v in action.items() if k not in allowed):
            raise ValueError('Irrelevant non-null transition fields are refused')
        if action['kind']=='set_scene':
            edit = TransitionEdit(preset,scene,'scene',action['value'])
        else:
            if type(action['block']) is not str or not 1<=len(action['block'])<=64:
                raise ValueError('Explicit existing measured effect required')
            try:
                family,_ = Registry().resolve_block(action['block'],1)
            except (KeyError,ValueError) as error:
                raise ValueError('No measured bypass support for that effect') from error
            if family not in BYPASS_FAMILIES:
                raise ValueError('This effect has no measured bypass support')
            edit = TransitionEdit(preset,scene,'bypass',action['bypassed'],measured.FIXTURES[family].effect_id)
            action['block']=family
        return action,edit
    if (action['kind']!='set_param' or type(action['kind']) is not str
            or type(action['block']) is not str or type(action['param']) is not str
            or not 1<=len(action['block'])<=64 or not 1<=len(action['param'])<=100
            or type(action['instance']) is not int or action['instance']!=1
            or type(action['reason']) is not str or len(action['reason'])>2048):
        raise ValueError('Only measured current-sound actions on instance1 are supported; no Store')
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
    bypasses: tuple = ()
    transitions: bool = False
    models: tuple = ()
    staged_models: bool = False
    model_state: tuple = ()
    batch: bool = False
    batch_scope: str = 'reverb'

    @property
    def state(self):
        return json.loads(self.baseline)


def inspect(dev):
    """Fresh complete observation plus measured independent scalar displays."""
    if type(dev) is dynacab.DynaCabBatchWriter:
        return dynacab.inspect(dev)
    if type(dev) not in WRITER_TYPES:
        raise ReadOnly('The explicit measured settings writer must be selected')
    with dev._lock:
        dev._identity()
        initial = dev.capture().data()
        frozen = json.dumps(initial,sort_keys=True)
        entries = []
        reg = Registry()
        for (family,pid),row in measured.PARAMS.items():
            if type(dev) in BATCH_WRITER_TYPES and (family,pid) not in scope_for(dev).targets:
                continue
            fixture = measured.FIXTURES[family]
            blocks = [b for b in initial['status'] if b['effect_id']==fixture.effect_id]
            words = initial['bulk'].get(str(fixture.effect_id))
            fixture = measured.scalar_fixture(family, words)
            if (len(blocks)!=1 or blocks[0]['channel']!=0 or blocks[0]['channels_supported']!=4
                    or (fixture.bypassed is not None and blocks[0]['bypassed'] is not fixture.bypassed)
                    or words is None or len(words)!=fixture.words
                    or any(words[p]!=v for p,v in fixture.required_words)
                    or any(m[8]==fixture.effect_id and m[9] in (row.word,*fixture.protected_modifiers)
                        for m in initial['modifiers'])):
                continue
            edit = SettingEdit(initial['preset'][0],family,pid,row.dmin)
            shown = dev._setting_display(edit,initial)
            lo,hi = row.dmin,row.dmax
            if row.max_delta is not None:
                lo,hi = max(lo,shown-row.max_delta),min(hi,shown+row.max_delta)
            entries.append((family,pid,reg.spec(family,pid,1).name,row.label,shown,lo,hi,row.step))
        bypasses=[]
        transitions=type(dev) in (CurrentSoundWriter,ModelCurrentWriter,StagedModelWriter)
        if transitions:
            for family in BYPASS_FAMILIES:
                fixture=measured.FIXTURES[family]
                blocks=[b for b in initial['status'] if b['effect_id']==fixture.effect_id]
                if len(blocks)!=1:
                    continue
                try:
                    observed=dev._transition_context(TransitionEdit(initial['preset'][0],initial['scene'],
                        'bypass',not blocks[0]['bypassed'],fixture.effect_id))
                except ReadOnly:
                    continue
                if observed!=initial:
                    raise ReadOnly('The current sound changed during transition inspection')
                bypasses.append((family,blocks[0]['bypassed']))
        models=()
        model_state=()
        if type(dev) in (ModelCurrentWriter,StagedModelWriter):
            try:
                observed=dev._model_observe(ModelEdit(initial['preset'][0],initial['scene'],MODELS[0][1]))
            except ReadOnly:
                pass  # No model permission when the current fixture is unqualified.
            else:
                if observed['state']!=initial:
                    raise ReadOnly('The current sound changed during model inspection')
                models=tuple(name for _,name in MODELS)
                names=dict(SOURCES if type(dev) is StagedModelWriter else MODELS)
                model_state=(names[initial['bulk']['58'][0]],
                    next(b['bypassed'] for b in initial['status'] if b['effect_id']==58),observed['level'])
        if not entries and not transitions:
            raise ReadOnly('No measured settings match this sound; models, channels or dependencies differ')
        if json.dumps(dev.capture().data(),sort_keys=True)!=frozen:
            raise ReadOnly('Current sound changed during planning inspection')
        dev._identity()
        return Context(frozen,tuple(entries),tuple(bypasses),transitions,models,type(dev) is StagedModelWriter,model_state,
            type(dev) in BATCH_WRITER_TYPES,scope_for(dev).name if type(dev) in BATCH_WRITER_TYPES else 'reverb')


def system_for(context):
    if type(context) is dynacab.Context:
        return dynacab.SYSTEM
    if context.batch:
        return SYSTEM.replace('one scalar adjustment per proposal, not a new preset or multiple steps',
            SCOPES[context.batch_scope].description+' in one reviewed batch, not a new preset')
    if context.models:
        return TRANSITION_SYSTEM+' One qualified Amp A model reset is also available. It replaces shared A voicing and leaves the amp bypassed. Never claim a ready voiced/engaged new tone.'+(
            ' For a changed model SEND first bypasses an active amp in the current scene; an already matching model leaves its active/bypassed state unchanged. Bypass is not audio mute.' if context.staged_models else '')
    return TRANSITION_SYSTEM if context.transitions else SYSTEM


def schema_for(context):
    if type(context) is dynacab.Context:
        return deepcopy(dynacab.SCHEMA)
    if context.batch:
        schema=deepcopy(SCALAR_SCHEMA)
        schema['properties']['actions']['maxItems']=SCOPES[context.batch_scope].limit
        return schema
    return MODEL_SCHEMA if context.models else TRANSITION_SCHEMA if context.transitions else SCHEMA


def plan_note(context):
    if type(context) is dynacab.Context:
        return dynacab.plan_note(context)
    lines = ['DEVICE LIMITS: Axe-Fx III, measured current sound only.',
        'One set_param action on an available instance 1/channel A setting below.',
        'No add_block, reorder, model/cab selection, level, channel, bypass, scene,',
        'controller, rename or Store in this initial consuming workflow.',
        'Other scenes sharing A share this setting. Existing bypass stays unchanged.',
        'Available settings (family / exact parameter / current / allowed range / step):']
    labels={'DISTORT':'Amp','FUZZ':'Drive','CHORUS':'Chorus','PHASER':'Phaser',
        'DELAY':'Delay','REVERB':'Reverb','COMP':'Compressor','GEQ':'Graphic EQ'}
    present={e[0] for e in context.entries}|{e[0] for e in context.bypasses}
    if context.models:present.add('DISTORT')
    vocabulary=[f"{labels[family]} 1 / {labels[family].replace(' ','')}1/A means {family} instance 1/channel A"
        for family in labels if family in present]
    if vocabulary:
        lines.insert(5,'Player vocabulary for AVAILABLE blocks only: '+ '; '.join(vocabulary)+'.')
        if any(e[0]=='DISTORT' and e[2]=='DISTORT_DRIVE' for e in context.entries):
            lines.insert(6,'Amp Gain means the available DISTORT_DRIVE, not the Drive pedal. Keep summaries/questions in familiar player terms.')
    for family,_,name,label,current,lo,hi,step in context.entries:
        lines.append(f'{family} / {name} ({label}) / {current:g} / {lo:g}..{hi:g} / {step:g}')
    if context.transitions:
        lines[1]='One measured set_param, set_bypass or set_scene action per proposal.'
        lines[2:4]=['No add_block, reorder, model/cab selection, level, channel assignment,',
            'controller, rename or Store. Bypass/scene SEND includes muted verification recalls.']
        lines[4]='Scalar settings are shared by channelA. Bypass edits affect only the current scene; recall preserves all assignments.'
        lines.append('set_bypass: existing qualified instance1 effects only; explicit bypassed boolean:')
        lines.extend(f'{family} / currently bypassed={bypassed}' for family,bypassed in context.bypasses)
        lines.append('set_scene: block/param/bypassed null, value integer1..8; recall an existing scene only, never build/rename one.')
        lines.extend(f"Scene{number}: {name}" for number,name in context.state['scenes'])
        lines.append('Scene assignments and all settings are preserved. No planning/Review mutations.')
    if context.models:
        lines[1]='One measured set_param, set_bypass, set_scene or Amp set_type per proposal.'
        lines[2]=lines[2].replace('model/cab selection','cab selection')
        lines.append('set_type: block amp, instance1, exact type_name below; value/param/bypassed null.')
        lines.append('This replaces all Amp A voicing shared by other scenes, not a preserving knob edit. '+(
            'For a changed model SEND first bypasses an active amp only in the current scene. Level remains; other scene assignments stay unchanged. A matching model is a no-op preserving bypass. No level writes or automatic engage.' if context.staged_models else
            'Existing bypass and Level remain; amp stays bypassed, no automatic engage or voicing.'))
        lines.append('SEND requires explicit shared-channel reset acknowledgement and muted verification recalls. Only these measured choices, not all catalog models:')
        lines.extend(context.models)
        if context.model_state:
            name,bypassed,level=context.model_state
            lines.append(f'Current verified Amp1/A: {name}; bypassed={bypassed}; Level={level:g} dB. Do not invent a different starting amp/state.')
    if context.batch:
        lines[1]=SCOPES[context.batch_scope].instruction
        lines.append('One target/mute consent covers this exact finite batch, not later requests. '
            'No scene, model, bypass, controller, level, routing or Store changes. No partial plan admission.')
    return '\n'.join(lines)


def validate(raw, context):
    if type(context) is dynacab.Context:
        return dynacab.validate(raw,context)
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
    if context.batch:
        actions,_=batch_proposal(raw.get('actions'),context.state['preset'][0],context.state['scene'],context.batch_scope)
        base=replace(context,batch=False)
        for action in actions:
            validate(dict(summary=summary,clarification=None,actions=[action]),base)
        return dict(summary=summary,clarification=None,actions=actions)
    action,edit = proposal(raw.get('actions'),context.state['preset'][0],context.state['scene'])
    if type(edit) is ModelEdit:
        if edit.name not in context.models:
            raise ValueError('No model reset available: prepare the measured quiet bypassed Amp A fixture first')
        return dict(summary=summary,clarification=None,actions=[action])
    if type(edit) is TransitionEdit:
        if not context.transitions:
            raise ValueError('This connection has no qualified transition caller')
        if edit.kind=='bypass' and action['block'] not in dict(context.bypasses):
            raise ValueError('That effect cannot be safely switched in the current measured context')
        return dict(summary=summary,clarification=None,actions=[action])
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
        if type(dev) is not dynacab.DynaCabBatchWriter and getattr(body,'cabinet_source',None) is not None:
            raise ReadOnly('This caller has no explicit cabinet-source selection; the request was not lowered to an IR')
        if type(dev) is dynacab.DynaCabBatchWriter and getattr(body,'cabinet_source',None) != 'dynacab':
            return dict(summary='Factory IR, User IR and native Dyna-Cab are distinct cabinet sources.',
                clarification='This bounded caller supports native Dyna-Cab only. Choose Dyna-Cab, or keep the current cabinet unchanged. Factory/User IR selection needs its own qualified writer.',
                actions=[])
        context = inspect(dev)
    if not host._hold_settings(cancel,on_status):
        return dict(error='stopped')
    try:
        raw = host.planner.plan(body.prompt,
            json.dumps({'preset':context.state['preset'],'scene':context.state['scene']}),
            plan_note(context),system=system_for(context),
            shape=json.dumps(schema_for(context)),
            schema=deepcopy(schema_for(context)),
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
        values={a['param']:c['before'] for a,c in zip(result['actions'],ticket['change']['changes'])}
            if context.batch else {result['actions'][0]['param']:ticket['change']['before']} if result['actions'][0]['param'] else {},
        cab_selection=None,whole_rig=False,request=body.prompt)
    return result
