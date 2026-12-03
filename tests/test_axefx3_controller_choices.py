"""Choice policy is independent of AI, firmware, ports and physical pedals."""
import pytest
from devices.axefx3.controller_choices import Choice, validate


def test_selected_source_is_binding_for_each_effect():
    wah = Choice('wah', 'External 2', 'Fast Pos')
    volume = Choice('volume', 'External 1')
    assert validate([wah, volume], chosen=[volume, wah]) == (volume, wah)
    with pytest.raises(ValueError, match='explicit wah'):
        validate([Choice('wah', 'External 1'), volume], chosen=[wah, volume])


def test_wah_choice_is_not_permission_for_volume_or_pitch():
    wah = Choice('wah', 'External 2')
    for target in ('volume', 'pitch'):
        with pytest.raises(ValueError, match='Ask which controller'):
            validate([wah, Choice(target, 'External 2')], chosen=[wah])


def test_preserve_existing_binding_without_guessing_a_new_one():
    old = Choice('wah', 'External 1', 'Fast Pos')
    assert validate([old], existing=[old]) == (old,)
    for changed in (Choice('wah', 'External 2', 'Fast Pos'), Choice('wah', 'External 1')):
        with pytest.raises(ValueError, match='Auto Engage'):
            validate([changed], existing=[old])


def test_selected_assignment_cannot_be_omitted():
    with pytest.raises(ValueError, match='explicit wah'):
        validate([], chosen=[Choice('wah', 'External 1')])


@pytest.mark.parametrize('args', [('amp', 'External 1'), ('wah', 'CC#6'),
    ('wah', 'Pedal 1'), ('wah', True), ('Wah', 'External 1'),
    ('volume', 'External 1', 'Fast Pos'), ('pitch', 'External 2', 'Fast Pos'),
    ('wah', 'External 1', 'guess')])
def test_unknown_targets_sources_and_modes_require_separate_support(args):
    with pytest.raises(ValueError):
        Choice(*args)


@pytest.mark.parametrize('field', ['proposed', 'chosen', 'existing'])
def test_duplicate_target_refused_even_when_same_choice(field):
    item = Choice('wah', 'External 1')
    arguments = dict(proposed=[], chosen=[], existing=[])
    arguments[field] = [item, item]
    with pytest.raises(ValueError, match='unique'):
        validate(**arguments)


def test_no_mutation_and_no_implicit_controller_assignment():
    assert validate([]) == ()
    original = [Choice('pitch', 'External 1')]
    result = validate(original, chosen=original)
    assert original == list(result)
    assert result is not original


def test_arbitrary_dictionary_is_not_a_validated_choice():
    with pytest.raises(ValueError):
        validate([dict(target='wah', source='External 1')])
