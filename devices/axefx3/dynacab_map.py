"""Captured Dyna-Cab1/A/IR1 vocabulary and codecs, not app write authority.

MK2 FW33.02.20261113, Axe-Edit1.15.09, 1 January2027. UI choices and native
complete-block observations are distinct from component-native acceptance.
Editor display numbers are NOT native ordinals. Keep both mappings explicit.
"""
from dataclasses import dataclass
import math
from types import MappingProxyType

from fm9 import protocol as shared
from . import protocol
from .settings_map import FIRMWARE, IDENTITY_SHA256, Fixture
from .dynacab_intent import CabinetEntry, CatalogContext, DynaCabCatalog


CACHE_SHA256 = '98af8a096c0a1ce5376e515d64f42688aff88b7902102c44ff6680fec3e6989b'
CABINETS = (
    '1x8 5F1 TWEED', '1x8 PRINCETONE', '1x10 BF PRINCETONE', '1x10 METRO BLUES',
    '1x10 SF PRINCETONE', '1x12 AC20', '1x12 BLACK MAGICK', '1x12 CAR AMBLER',
    '1x12 DELUXE TWEED', '1x12 DELUXE VERB', '1x12 DIV13 CJ11', '1x12 G12T-100',
    '1x12 HOT KITTY', '1x12 JR BLUES', '1x12 NUCLEAR TONE', '1x12 SCHOLZ',
    '1x12 TWEED 20112', '1x12 VIBRATO LUX', '1x15 HEART KEY', '1x15 PORTABASS',
    '1x15 VIBROVERB', '2x10 HEART KEY', '2x10 SUPER 6G4', '2x12 5153 STEALTH',
    '2x12 65 BASSGUY', '2x12 CHIEFMAN', '2x12 CLASS-A 30W', '2x12 DOUBLE VERB',
    '2x12 LEAD 80', '2x12 TEXAS STAR', '4x10 BASSGUY RI', '4x12 1960TV',
    '4x12 5153', '4x12 5153 STEALTH', '4x12 CITRUS', '4x12 FRIEDMAN GB',
    '4x12 FRIEDMAN V30', '4x12 LERXST', '4x12 RECTO SLANT', '4x12 RECTO STRAIGHT',
    '4x12 RUMBLE EV12L', '4x12 RUMBLE EV12S', '4x12 SOLO 100', '4x12 USA MC90',
    '8x10 SV BASS', '1x12 BLANKENSHIP', '1x12 BRIT JM T652 PRE-ROLA', '1x12 CITRUS',
    '1x12 CLASS-A 15W', '1x12 SUHR ACE50', '2x12 CITRUS JR CV30',
    '2x12 CLASS-A 30W PRE-ROLA', '2x12 MATCHBOX D-30 25W', '2x12 MATCHBOX D-30 30W',
    '4x12 1960B CREAMBACK', '4x12 1960B T1221 PRE-ROLA', '4x12 1960B T75', '4x12 CITRUS 1970s',
)
DISPLAY_NUMBERS = (
    1,2,3,4,5,6,7,10,13,14,15,16,17,18,19,20,22,23,24,25,26,27,28,30,29,31,
    33,35,36,39,40,44,45,46,47,49,50,51,52,53,54,55,56,57,58,8,9,11,12,21,
    32,34,37,38,41,43,42,48,
)
MICROPHONES = ('Condenser', 'Ribbon', 'Dynamic 1', 'Dynamic 2')


def measured_catalog():
    """Return the recorded inventory as metadata, never native write approval."""
    return DynaCabCatalog(
        CatalogContext('axe-fx-iii', 'mk2', FIRMWARE),
        'docs/AFX3-DYNACAB-NATIVE.md; Axe-Edit1.15.09; ' + CACHE_SHA256,
        tuple(CabinetEntry(name, MICROPHONES) for name in CABINETS),
    )


def cabinet_ordinal(name):
    """Match one complete name; never a display number, prefix or Factory IR."""
    if type(name) is not str:
        raise ValueError('An exact Dyna-Cab name is required')
    found = [i for i, label in enumerate(CABINETS) if label.casefold() == name.casefold()]
    if len(found) != 1:
        raise ValueError('Unknown Dyna-Cab name; no static IR fallback')
    return found[0]


@dataclass(frozen=True)
class Control:
    word: int
    label: str
    maximum: float
    divisor: float
    labels: tuple[str, ...] = ()
    max_delta: None = None
    verify_tolerance: float = .011

    @property
    def bulk_min(self):
        return 0

    @property
    def bulk_max(self):
        return self.maximum

    @property
    def tolerance(self):
        return 0 if self.labels else .011

    def check(self, value):
        if (type(value) not in (int, float) or not math.isfinite(value)
                or not 0 <= value <= self.maximum
                or (self.labels and type(value) is not int)
                or (not self.labels and abs(value*100-round(value*100)) > 1e-8)):
            raise ValueError('Use an exact enumerated choice or physical value in 0.01 steps')
        return value

    def from_word(self, word):
        limit = len(self.labels)-1 if self.labels else 65534
        if type(word) is not int or not 0 <= word <= limit:
            raise ValueError('Invalid Dyna-Cab setting word')
        return word if self.labels else word/65534*self.maximum

    def expected_word(self, value):
        self.check(value)
        return value if self.labels else round(value/self.maximum*65534)

    def describe(self, value):
        self.check(value)
        if self.labels:
            return self.labels[value]
        return f'{value:g}' + (' cm' if self.word == 97 else '')


CONTROLS = MappingProxyType({
    'mode': Control(31, 'Cab mode', 1, 1, ('Legacy', 'Dyna-Cab')),
    'cabinet': Control(85, 'Dyna-Cab cabinet', 57, 1, CABINETS),
    'microphone': Control(89, 'Microphone', 3, 1, MICROPHONES),
    'position': Control(93, 'Mic position', 10, 10),
    'distance': Control(97, 'Mic distance', 24, 24),
})


@dataclass(frozen=True)
class DynaCabEdit:
    preset: int
    control: str
    value: int | float

    def __post_init__(self):
        if type(self.preset) is not int or not 0 <= self.preset < 1024:
            raise ValueError('Pin the current MK2 wire preset0..1023')
        if type(self.control) is not str or self.control not in CONTROLS:
            raise ValueError('One explicit Dyna-Cab control required')
        self.row.check(self.value)

    @property
    def row(self):
        return CONTROLS[self.control]

    @property
    def fixture(self):
        return Fixture(62,424,'Dyna-Cab',() if self.control=='mode' else ((31,1),),
            'docs/AFX3-DYNACAB-NATIVE.md',bypassed=None,
            protected_modifiers=(31,85,89,93,97))

    def frame(self):
        # Unlike other scalar families, all five captured controls use09 even
        # for zero. No generic zero-setter or guessed82 substitution.
        return protocol.envelope(1,[9,0,*shared.encode14(62),*shared.encode14(self.row.word),
            *shared.encode_f32_septets(self.value/self.row.divisor),0,0,0,0])


def display_query(eid, word):
    if (type(eid) is not int or eid != 62 or type(word) is not int
            or word not in {row.word for row in CONTROLS.values()}):
        raise ValueError('Only the five Cab1/A/IR1 display reads are admitted')
    return protocol.envelope(1,[16,0,*shared.encode14(eid),*shared.encode14(word)])
