"""Synthetic names only, no creator weights, addresses, ports or memory writes."""
import pytest
from devices.axefx3.nam_inventory import Slot, preview, choose


def rows(capacity=256, occupied=()):
    return [Slot(i, 'Synthetic capture' if i in occupied else '<EMPTY>', i in occupied)
            for i in range(1, capacity + 1)]


@pytest.mark.parametrize('capacity', [128, 256])
def test_suggest_first_empty_but_never_select_reserve_or_authorize(capacity):
    result = preview(rows(capacity, {1, 2, capacity}), capacity=capacity)
    assert result['first_available'] == 3
    assert result['readonly'] and result['complete']
    assert not result['reserved'] and not result['installation_authorized']
    assert len(result['slots']) == capacity


def test_full_inventory_has_no_free_slot_and_last_slot_is_not_omitted():
    assert preview(rows(256, range(1, 257)), capacity=256)['first_available'] is None
    result = preview(rows(256, range(1, 256)), capacity=256)
    assert result['first_available'] == 256
    assert choose(rows(), 256, capacity=256).number == 256


@pytest.mark.parametrize('change', ['missing', 'duplicate', 'reordered', 'unknown'])
def test_partial_or_malformed_inventory_cannot_be_treated_as_free(change):
    source = rows()
    if change == 'missing': source.pop()
    if change == 'duplicate': source[-1] = source[0]
    if change == 'reordered': source.reverse()
    if change == 'unknown': source[-1] = None
    with pytest.raises(ValueError, match='inventory'):
        preview(source, capacity=256)
    with pytest.raises(ValueError):
        choose(source, 1, capacity=256)


@pytest.mark.parametrize('slot', [None, True, 0, 257, 1.0, '1'])
def test_destination_must_be_explicit_and_integer(slot):
    with pytest.raises(ValueError):
        choose(rows(), slot, capacity=256)


def test_selected_occupied_slot_is_never_silently_replaced_by_first_empty():
    source = rows(256, {1})
    assert preview(source, capacity=256)['first_available'] == 2
    with pytest.raises(ValueError, match='occupied'):
        choose(source, 1, capacity=256)
    assert choose(source, 1, capacity=256, overwrite_confirmed=True) == source[0]
    for ack in (1, 'true', None):
        with pytest.raises(ValueError):
            choose(source, 1, capacity=256, overwrite_confirmed=ack)


def test_capacity_does_not_infer_a_chassis_or_enable_bank_reuse():
    for capacity in (None, True, 0, 512, '256'):
        with pytest.raises(ValueError):
            preview(rows(), capacity=capacity)
    with pytest.raises(ValueError):
        choose(rows(128), 129, capacity=128)


@pytest.mark.parametrize('name,occupied', [('', False), (' ', False), ('EMPTY', False),
    ('<EMPTY>', True), ('Actual capture', False), ('bad\nname', True), ('\u00e9', True),
    ('x' * 28, True), ('Synthetic', 1)])
def test_unknown_name_or_occupancy_is_not_interpreted_as_empty(name, occupied):
    with pytest.raises(ValueError):
        Slot(1, name, occupied)


def test_returned_view_does_not_mutate_source_inventory():
    source = rows()
    view = preview(source, capacity=256)
    view['slots'][0]['name'] = 'Changed UI'
    assert source[0].name == '<EMPTY>'
    assert preview(source, capacity=256)['slots'][0]['name'] == '<EMPTY>'
