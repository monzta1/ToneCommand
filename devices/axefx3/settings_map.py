"""Measured MK2 settings, keyed by the shared FM9 registry vocabulary.

Data and conversions only, not hardware permission. Every row retains the
exact fixture used for the 33.02 component measurements. In particular a
display scale is NOT the normalized bulk scale or the signed-zero setter.
See docs/AFX3-SETTINGS-MAP.md for the component evidence and its limits.
"""
from dataclasses import dataclass, replace
import math
from types import MappingProxyType


FIRMWARE = '33.02.20261113'
IDENTITY_SHA256 = '7f6b964ac95cdab2512926d6f735a32328e133d76475b1aea7e443cd637ee0e5'


@dataclass(frozen=True)
class Setting:
    word: int
    label: str
    dmin: float
    dmax: float
    set_divisor: float
    bulk_min: float
    bulk_max: float
    zero_scalar: float | None = None
    step: float = .1
    tolerance: float = .051
    verify_tolerance: float = .011
    display: str = 'number'
    max_delta: float | None = None

    def check(self, value):
        if (type(value) not in (int, float) or not math.isfinite(value)
                or not self.dmin <= value <= self.dmax
                or abs(value / self.step - round(value / self.step)) > 1e-8):
            raise ValueError(f'{self.label}: use {self.dmin:g}..{self.dmax:g} in steps of {self.step:g}; no clamp')
        return value

    def from_word(self, word):
        if type(word) is not int or not 0 <= word <= 65534:
            raise ValueError('Not a measured uint16 setting word')
        return self.bulk_min + word / 65534 * (self.bulk_max - self.bulk_min)

    def expected_word(self, value):
        self.check(value)
        return round((value - self.bulk_min) / (self.bulk_max - self.bulk_min) * 65534)


@dataclass(frozen=True)
class Fixture:
    effect_id: int
    words: int
    model: str
    required_words: tuple[tuple[int, int], ...]
    evidence: str
    bypassed: bool | None = True
    protected_modifiers: tuple[int, ...] = ()
    display_checks: tuple[tuple[int, str], ...] = ()
    instance: int = 1
    channel: int = 0
    chassis: str = 'mk2'
    firmware: str = FIRMWARE
    identity_sha256: str = IDENTITY_SHA256


_FORK = 'https://github.com/Axelman8/ToneCommand/pull/'
FIXTURES = MappingProxyType({
    'DISTORT': Fixture(58, 568, '59 Bassguy Bright', ((0, 0),),
        'https://github.com/monzta1/ToneCommand/pull/344', bypassed=None),
    'FUZZ': Fixture(118, 176, 'T808 Mod', ((0, 8),), _FORK+'8', bypassed=None),
    'CHORUS': Fixture(78, 128, 'Analog Stereo', ((0, 3),), _FORK+'12', bypassed=None),
    'PHASER': Fixture(90, 144, 'Digital Mono', ((0, 0),), _FORK+'5', bypassed=None),
    'DELAY': Fixture(70, 356, 'Digital Mono', ((0, 0), (1, 0), (9, 0)),
        _FORK+'14', bypassed=None, protected_modifiers=(9,), display_checks=((9, 'NONE'),)),
    'REVERB': Fixture(66, 284, 'Room: Small Room', ((0, 0),), _FORK+'17', bypassed=None),
    'COMP': Fixture(46, 148, 'Modern VCA Compressor', ((12, 0), (6, 0), (16, 0)),
        _FORK+'19', protected_modifiers=(6, 16)),
    'GEQ': Fixture(50, 80, '10 Band Variable Q', ((15, 4),), _FORK+'21'),
})

# Scalar-only qualification. Do not change the default fixture used by model
# resets or bypass transitions. This observed Double Verb fixture is active,
# channel A, at exactly the retained -12 dB Level word; other contexts refuse.
DOUBLE_VERB = replace(FIXTURES['DISTORT'], model='Double Verb Vibrato',
    required_words=((0, 4), (21, 44563)), bypassed=False,
    protected_modifiers=(0, 21), evidence='https://github.com/Axelman8/ToneCommand/'
    'blob/pr/axefx3-doubleverb-settings-20261210/docs/AFX3-DOUBLEVERB-SETTINGS.md')

# Separately qualified scalar contexts retain their observed bypass state.
# This is not permission to engage an amp, choose models or write Level.
BRIT_800 = replace(FIXTURES['DISTORT'], model='Brit 800 2204 High',
    required_words=((0, 14), (21, 44563)), bypassed=None,
    protected_modifiers=(0, 21), evidence='https://github.com/Axelman8/ToneCommand/'
    'blob/pr/axefx3-brit800-active-settings-20261211/docs/AFX3-BRIT800-ACTIVE-SETTINGS.md')

# The already-active clean voice is a separate observed scalar context, not
# authority to reset/engage this model or edit any other instance/channel.
DOUBLE_VERB_NORMAL = replace(FIXTURES['DISTORT'], model='Double Verb Normal',
    required_words=((0, 225), (21, 44563)), bypassed=False,
    protected_modifiers=(0, 21), evidence='https://github.com/Axelman8/ToneCommand/'
    'blob/pr/axefx3-doubleverb-normal-settings-20261211/docs/AFX3-DOUBLEVERB-NORMAL-SETTINGS.md')


def scalar_fixture(family, words):
    """Select qualified scalar metadata, never model or bypass permission."""
    if (family == 'DISTORT' and type(words) is list and len(words) == 568
            and words[0] in (4, 14, 225)):
        return {4:DOUBLE_VERB,14:BRIT_800,225:DOUBLE_VERB_NORMAL}[words[0]]
    return FIXTURES[family]

# Keys are FM9 parameter IDs. Values are measured FX3 words, not inferred IDs.
PARAMS = MappingProxyType({
    ('DISTORT', 11): Setting(1, 'Gain', .1, 8, 10, 0, 10, tolerance=.011, max_delta=1),
    ('DISTORT', 13): Setting(3, 'Mid', .1, 8, 10, 0, 10, tolerance=.011, max_delta=1),
    ('FUZZ', 1): Setting(1, 'Drive', 0, 10, 10, 0, 10, zero_scalar=0),
    ('FUZZ', 2): Setting(2, 'Tone', 0, 10, 10, 0, 10, zero_scalar=0),
    ('FUZZ', 4): Setting(4, 'Mix', 0, 100, 100, 0, 100, zero_scalar=0, display='percent'),
    ('CHORUS', 4): Setting(4, 'Depth', 0, 100, 100, 0, 100, zero_scalar=0, display='percent'),
    ('CHORUS', 10): Setting(10, 'Mix', 0, 50, 100, 0, 100, zero_scalar=0, display='percent'),
    ('PHASER', 5): Setting(5, 'Depth', .1, 9.9, 10, 0, 10),
    ('PHASER', 11): Setting(11, 'Mix', 1, 99, 100, 0, 100, display='percent'),
    ('DELAY', 12): Setting(2, 'Time', 1, 2000, 1000, 1, 16000, step=1, tolerance=.51, verify_tolerance=.51, display='milliseconds'),
    ('DELAY', 14): Setting(4, 'Feedback', 0, 35, 100, -100, 100, zero_scalar=.5, tolerance=.11, verify_tolerance=.11, display='percent'),
    ('DELAY', 0): Setting(17, 'Mix', 0, 50, 100, 0, 100, zero_scalar=0, verify_tolerance=.051, display='percent'),
    ('REVERB', 11): Setting(1, 'Time', .1, 10, 1, .1, 100, tolerance=.011, display='seconds'),
    ('REVERB', 0): Setting(13, 'Mix', 0, 50, 100, 0, 100, zero_scalar=0, verify_tolerance=.051, display='percent'),
    ('COMP', 0): Setting(0, 'Threshold', -60, 0, 1, -60, 20, zero_scalar=.75, verify_tolerance=.051, display='decibels'),
    ('COMP', 11): Setting(11, 'Mix', 0, 100, 100, 0, 100, zero_scalar=0, verify_tolerance=.051, display='percent'),
    **{('GEQ', i): Setting(i, f'Band {i+1}', -12, 12, 1, -12, 12,
        zero_scalar=.5, tolerance=.026, verify_tolerance=.026, display='signed_number') for i in range(10)},
})


def lookup(family, param_id, instance=1):
    """Return a measured mapping, not permission for the current hardware."""
    if type(family) is not str or type(param_id) is not int or type(instance) is not int or instance != 1:
        return None
    return PARAMS.get((family, param_id))
