"""Dyna-Cab metadata and player intent, not a native write qualification.

Factory/User IR slots and Dyna-Cab controls are different cabinet sources.
No device, transport, environment, filesystem or planner is accessed here.
Labels are untrusted metadata. Even an exact catalog match grants no writes.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class CabSource(str, Enum):
    FACTORY_IR = "factory_ir"
    USER_IR = "user_ir"
    DYNACAB = "dynacab"


class PositionGoal(str, Enum):
    PRESERVE = "preserve"
    TOWARD_CENTER = "toward_center"
    TOWARD_EDGE = "toward_edge"


class DistanceGoal(str, Enum):
    PRESERVE = "preserve"
    CLOSER = "closer"
    FARTHER = "farther"


class CatalogStatus(str, Enum):
    MISSING = "catalog_missing"
    CONTEXT_MISMATCH = "catalog_context_mismatch"
    CABINET_MISSING = "cabinet_missing"
    MICROPHONE_MISSING = "microphone_missing"
    MATCHED = "metadata_matched"


PENDING_NATIVE_QUALIFICATION = (
    "cab_mode_and_transition_preservation",
    "native_cabinet_and_microphone_selectors",
    "position_and_distance_units_ranges_and_scales",
    "fresh_context_and_independent_readback",
    "unrelated_state_preservation_and_explicit_restoration",
    "independent_editor_comparison",
    "normal_review_confirm_send_acceptance",
)


def _label(value: str, field: str, maximum: int = 120) -> None:
    if (type(value) is not str or not value or len(value) > maximum
            or value != value.strip() or not value.isprintable()):
        raise ValueError(f"{field} must be a bounded, single-line label")


def cab_source(value: CabSource | str) -> CabSource:
    """Accept only explicit source kinds, not aliases, slot numbers or names."""
    if type(value) is CabSource:
        return value
    if type(value) is not str:
        raise ValueError("An explicit cabinet source is required")
    return CabSource(value)


def require_legacy_ir(source: CabSource | str) -> CabSource:
    """Boundary for a future selector: never lower Dyna-Cab to set_cab/IR."""
    selected = cab_source(source)
    if selected is CabSource.DYNACAB:
        raise ValueError("Dyna-Cab requires native controls, not a Factory/User IR slot")
    return selected


@dataclass(frozen=True, slots=True)
class CatalogContext:
    device: str
    chassis: str
    firmware: str

    def __post_init__(self) -> None:
        if self.device != "axe-fx-iii" or type(self.device) is not str:
            raise ValueError("An Axe-Fx III catalog context is required")
        if type(self.chassis) is not str or self.chassis not in ("mk1", "mk2"):
            raise ValueError("Declare the MK1 or MK2 chassis; this is not hardware proof")
        _label(self.firmware, "firmware", 80)


@dataclass(frozen=True, slots=True)
class DynaCabIntent:
    cabinet: str
    microphone: str | None = None
    position: PositionGoal = PositionGoal.PRESERVE
    distance: DistanceGoal = DistanceGoal.PRESERVE

    def __post_init__(self) -> None:
        _label(self.cabinet, "cabinet")
        if self.microphone is not None:
            _label(self.microphone, "microphone")
        if type(self.position) is not PositionGoal or type(self.distance) is not DistanceGoal:
            raise ValueError("Use descriptive placement goals, not unmeasured native values")


@dataclass(frozen=True, slots=True)
class CabinetEntry:
    name: str
    microphones: tuple[str, ...]

    def __post_init__(self) -> None:
        _label(self.name, "cabinet name")
        if type(self.microphones) is not tuple or not 1 <= len(self.microphones) <= 128:
            raise ValueError("Supply an immutable, bounded microphone inventory")
        for microphone in self.microphones:
            _label(microphone, "microphone name")
        if len({item.casefold() for item in self.microphones}) != len(self.microphones):
            raise ValueError("Microphone labels must be unique")


@dataclass(frozen=True, slots=True)
class DynaCabCatalog:
    context: CatalogContext
    provenance: str
    cabinets: tuple[CabinetEntry, ...]

    def __post_init__(self) -> None:
        if type(self.context) is not CatalogContext:
            raise ValueError("An exact catalog context is required")
        _label(self.provenance, "provenance record", 240)
        if type(self.cabinets) is not tuple or not 1 <= len(self.cabinets) <= 1024:
            raise ValueError("Supply an immutable, bounded cabinet inventory")
        if any(type(entry) is not CabinetEntry for entry in self.cabinets):
            raise ValueError("Cabinet inventory entries must be CabinetEntry values")
        if len({entry.name.casefold() for entry in self.cabinets}) != len(self.cabinets):
            raise ValueError("Cabinet labels must be unique")


@dataclass(frozen=True, slots=True)
class DynaCabAssessment:
    intent: DynaCabIntent
    catalog_status: CatalogStatus

    @property
    def can_execute(self) -> bool:
        """This metadata-only component never qualifies or authorizes a write."""
        return False

    @property
    def pending_qualification(self) -> tuple[str, ...]:
        return PENDING_NATIVE_QUALIFICATION


def assess_intent(
    intent: DynaCabIntent,
    expected_context: CatalogContext,
    catalog: DynaCabCatalog | None = None,
) -> DynaCabAssessment:
    """Report missing metadata without inventing selectors, units or fallbacks.

    Exact labels are deliberately not resolved through the legacy Factory IR
    roster, an FM9 table, fuzzy matching or catalog position. The descriptive
    placement goals carry no assumed tonal direction or numeric conversion.
    """
    if type(intent) is not DynaCabIntent or type(expected_context) is not CatalogContext:
        raise ValueError("Validated Dyna-Cab intent and context are required")
    if catalog is None:
        status = CatalogStatus.MISSING
    elif type(catalog) is not DynaCabCatalog:
        raise ValueError("A validated Dyna-Cab catalog is required")
    elif catalog.context != expected_context:
        status = CatalogStatus.CONTEXT_MISMATCH
    else:
        entry = next((item for item in catalog.cabinets if item.name == intent.cabinet), None)
        if entry is None:
            status = CatalogStatus.CABINET_MISSING
        elif intent.microphone is not None and intent.microphone not in entry.microphones:
            status = CatalogStatus.MICROPHONE_MISSING
        else:
            status = CatalogStatus.MATCHED
    return DynaCabAssessment(intent=intent, catalog_status=status)
