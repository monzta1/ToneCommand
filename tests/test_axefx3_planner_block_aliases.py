"""Player vocabulary is context, not another action or transport permission."""
import json
import pytest
from devices.axefx3 import settings_planning as planning
from tests.test_axefx3_settings_planning import context,ACTION


def test_only_currently_available_human_names_are_described(context):
    note=planning.plan_note(context)
    assert 'Amp 1 / Amp1/A means DISTORT instance 1/channel A' in note
    assert 'Drive 1 / Drive1/A means FUZZ instance 1/channel A' in note
    assert 'Chorus1/A' not in note and 'Compressor1/A' not in note
    assert 'Amp Gain means the available DISTORT_DRIVE, not the Drive pedal' in note
    assert 'No add_block' in note and 'DISTORT_DRIVE' in note and '4..6' in note


@pytest.mark.parametrize('block',['amp','DISTORT'])
def test_plain_amp_and_internal_family_share_the_same_strict_admission(context,block):
    raw=dict(summary='A little more amp gain',clarification=None,actions=[dict(ACTION,block=block)])
    result=planning.validate(raw,context)
    assert result['actions'][0]['block']=='DISTORT' and result['actions'][0]['param']=='DISTORT_DRIVE'
    assert result['actions'][0]['value']==5.5


@pytest.mark.parametrize('change',[dict(instance=2),dict(kind='add_block'),
    dict(param='DISTORT_LEVEL'),dict(value=7),dict(param='FUZZ_DRIVE')])
def test_familiar_names_do_not_promote_any_unmeasured_context(context,change):
    with pytest.raises((ValueError,TypeError)):
        planning.validate(dict(summary='Unsupported',clarification=None,actions=[dict(ACTION,**change)]),context)


def test_model_only_context_describes_amp_without_offering_scalars():
    c=planning.Context(json.dumps(dict(preset=[329,'Frozen reference'],scene=1,scenes=[])),
        (),models=('Brit 800 2204 High',))
    assert 'Amp1/A means DISTORT' in planning.plan_note(c)
    assert 'DISTORT_DRIVE' not in planning.plan_note(c)
    with pytest.raises(ValueError):
        planning.validate(dict(summary='No scalar context',clarification=None,actions=[ACTION]),c)
    assert 'internal family identifiers' in planning.system_for(c)


def test_drive_only_context_never_implies_an_available_amp_control(context):
    c=planning.Context(context.baseline,tuple(e for e in context.entries if e[0]=='FUZZ'))
    note=planning.plan_note(c)
    assert 'Drive1/A means FUZZ' in note
    assert 'Amp1/A' not in note and 'DISTORT_DRIVE' not in note
