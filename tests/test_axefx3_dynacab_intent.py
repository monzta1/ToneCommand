"""Synthetic labels only. No catalog, firmware or hardware qualification."""
import ast
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest

from devices.axefx3 import dynacab_intent as dyna


@pytest.fixture
def context():
    return dyna.CatalogContext("axe-fx-iii", "mk2", "synthetic-fw")


@pytest.fixture
def catalog(context):
    return dyna.DynaCabCatalog(
        context, "synthetic test fixture, not a measured unit",
        (dyna.CabinetEntry("Test Cabinet", ("Test Dynamic", "Test Ribbon")),),
    )


@pytest.mark.parametrize("source", list(dyna.CabSource))
def test_sources_remain_distinct(source):
    assert dyna.cab_source(source) is source
    assert dyna.cab_source(source.value) is source
    if source is dyna.CabSource.DYNACAB:
        with pytest.raises(ValueError, match="requires native controls"):
            dyna.require_legacy_ir(source)
        with pytest.raises(ValueError, match="requires native controls"):
            dyna.require_legacy_ir(source.value)
    else:
        assert dyna.require_legacy_ir(source) is source


@pytest.mark.parametrize("value", [None, True, 0, 3, "factory", "user", "DynaCab", "dynacab ",
                                        "Test Cabinet", {"bank": 3, "value": 0}])
def test_sources_never_inferred_from_alias_label_or_ir_address(value):
    with pytest.raises(ValueError):
        dyna.cab_source(value)


def test_catalog_is_metadata_not_permission_even_with_all_goals_selected(context, catalog):
    intent = dyna.DynaCabIntent("Test Cabinet", "Test Ribbon",
                               dyna.PositionGoal.TOWARD_EDGE, dyna.DistanceGoal.FARTHER)
    result = dyna.assess_intent(intent, context, catalog)
    assert result.intent is intent
    assert result.catalog_status is dyna.CatalogStatus.MATCHED
    assert result.can_execute is False
    assert result.pending_qualification == dyna.PENDING_NATIVE_QUALIFICATION
    assert len(result.pending_qualification) == 7


@pytest.mark.parametrize("chassis", ["mk1", "mk2"])
def test_neither_chassis_is_promoted_by_a_matching_catalog(chassis, context, catalog):
    target = replace(context, chassis=chassis)
    result = dyna.assess_intent(dyna.DynaCabIntent("Test Cabinet"), target,
                                replace(catalog, context=target))
    assert result.catalog_status is dyna.CatalogStatus.MATCHED
    assert result.can_execute is False


@pytest.mark.parametrize("attribute,value", [("chassis", "mk1"), ("firmware", "other-fw")])
def test_catalog_context_must_match_exactly(attribute, value, context, catalog):
    result = dyna.assess_intent(dyna.DynaCabIntent("Test Cabinet"),
                                replace(context, **{attribute: value}), catalog)
    assert result.catalog_status is dyna.CatalogStatus.CONTEXT_MISMATCH
    assert result.can_execute is False


@pytest.mark.parametrize("field,value", [("device", "fm9"), ("device", 16),
                                        ("chassis", "unknown"), ("chassis", True),
                                        ("firmware", ""), ("firmware", "fw\n33")])
def test_no_fm9_catalog_or_undeclared_context(field, value, context):
    with pytest.raises(ValueError):
        replace(context, **{field: value})


@pytest.mark.parametrize("cabinet,microphone,status", [
    ("Test Cabinet", None, dyna.CatalogStatus.MATCHED),
    ("Test Cabinet", "Test Dynamic", dyna.CatalogStatus.MATCHED),
    ("Test Cabinet", "Unknown Mic", dyna.CatalogStatus.MICROPHONE_MISSING),
    ("test cabinet", None, dyna.CatalogStatus.CABINET_MISSING),
    ("Unknown Cabinet", "Test Ribbon", dyna.CatalogStatus.CABINET_MISSING),
])
def test_exact_inventory_or_explicit_missing_status(cabinet, microphone, status, context, catalog):
    result = dyna.assess_intent(dyna.DynaCabIntent(cabinet, microphone), context, catalog)
    assert result.catalog_status is status
    assert result.can_execute is False


def test_missing_catalog_keeps_intent_and_all_pending_checks(context):
    intent = dyna.DynaCabIntent("Test Cabinet", "Test Dynamic")
    result = dyna.assess_intent(intent, context)
    assert result.catalog_status is dyna.CatalogStatus.MISSING
    assert result.intent == intent
    assert result.can_execute is False
    assert result.pending_qualification == dyna.PENDING_NATIVE_QUALIFICATION


@pytest.mark.parametrize("field", ["cabinet", "microphone"])
@pytest.mark.parametrize("value", ["", " leading", "trailing ", "x\ny", "x\ty", "x\x00y",
                                   "x" * 121, True, 12, ["name"]])
def test_labels_are_bounded_single_line_text(field, value):
    with pytest.raises(ValueError):
        dyna.DynaCabIntent(**{"cabinet": "Test Cabinet", field: value})


@pytest.mark.parametrize("field", ["position", "distance"])
@pytest.mark.parametrize("value", [None, True, 0, .5, 100, "preserve", {"word": 42}])
def test_no_guessed_units_native_words_or_implicit_goal_coercion(field, value):
    with pytest.raises(ValueError, match="descriptive placement goals"):
        dyna.DynaCabIntent("Test Cabinet", **{field: value})


@pytest.mark.parametrize("keyword", ["bank", "value", "slot", "word", "writable", "qualified"])
def test_ir_and_permission_fields_are_not_request_fields(keyword):
    with pytest.raises(TypeError):
        dyna.DynaCabIntent("Test Cabinet", **{keyword: 1})


def test_collections_cannot_hide_mutable_or_ambiguous_inventory(context, catalog):
    with pytest.raises(ValueError):
        replace(catalog, cabinets=list(catalog.cabinets))
    with pytest.raises(ValueError):
        replace(catalog, cabinets=())
    with pytest.raises(ValueError):
        replace(catalog, cabinets=({"name": "Test Cabinet"},))
    with pytest.raises(ValueError):
        replace(catalog, cabinets=catalog.cabinets +
                (dyna.CabinetEntry("test cabinet", ("Test Dynamic",)),))
    for microphones in ([], (), ("Same", "same"), ("Valid", 1), ("x",) * 129):
        with pytest.raises(ValueError):
            dyna.CabinetEntry("Test Cabinet", microphones)
    for provenance in ("", "x\ny", "x" * 241):
        with pytest.raises(ValueError):
            replace(catalog, provenance=provenance)


@pytest.mark.parametrize("bad_context", [None, {"device": "axe-fx-iii"}, "mk2"])
def test_catalog_context_is_validated(bad_context, catalog):
    with pytest.raises(ValueError):
        replace(catalog, context=bad_context)


def test_assessment_requires_validated_objects(context, catalog):
    with pytest.raises(ValueError):
        dyna.assess_intent({"cabinet": "Test Cabinet"}, context, catalog)
    with pytest.raises(ValueError):
        dyna.assess_intent(dyna.DynaCabIntent("Test Cabinet"), "mk2", catalog)
    with pytest.raises(ValueError):
        dyna.assess_intent(dyna.DynaCabIntent("Test Cabinet"), context, {"qualified": True})


def test_inventory_intent_and_result_are_immutable(context, catalog):
    intent = dyna.DynaCabIntent("Test Cabinet")
    result = dyna.assess_intent(intent, context, catalog)
    for instance, attribute, value in ((intent, "cabinet", "Other"),
                                        (catalog, "cabinets", ()),
                                        (result, "catalog_status", dyna.CatalogStatus.MATCHED)):
        with pytest.raises(FrozenInstanceError):
            setattr(instance, attribute, value)
    # Frozen slotted dataclasses reject non-field assignment with TypeError on
    # some Python versions, and AttributeError on others. Neither may promote it.
    with pytest.raises((AttributeError, TypeError)):
        result.can_execute = True
    assert result.can_execute is False


def test_component_has_only_pure_standard_library_dependencies():
    tree = ast.parse(Path(dyna.__file__).read_text(encoding="utf-8"))
    imports = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imports == {"__future__", "dataclasses", "enum"}
    assert not any(isinstance(node, ast.Import) for node in ast.walk(tree))
