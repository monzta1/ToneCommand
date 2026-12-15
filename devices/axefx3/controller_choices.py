"""Pure per-target user intent, not modifier allocation or MIDI permission.

This extracts the choice-preservation rule from the experimental FX3 UI.
It deliberately knows no block addresses, curve words, CC numbers or firmware
write flags. A caller must separately qualify any actual controller writer.
"""
from dataclasses import dataclass


TARGETS = frozenset({'wah', 'volume', 'pitch'})
SOURCES = frozenset({'External 1', 'External 2'})


@dataclass(frozen=True)
class Choice:
    target: str
    source: str
    auto_engage: str = 'Off'

    def __post_init__(self):
        if type(self.target) is not str or self.target not in TARGETS:
            raise ValueError('Choose an explicit Wah, Volume or Pitch target')
        if type(self.source) is not str or self.source not in SOURCES:
            raise ValueError('Choose External 1 or External 2 explicitly')
        modes = {'Off', 'Fast Pos'} if self.target == 'wah' else {'Off'}
        if type(self.auto_engage) is not str or self.auto_engage not in modes:
            raise ValueError('Choose a supported Auto Engage mode for this target')


def _by_target(items):
    if type(items) not in (tuple, list) or len(items) > len(TARGETS):
        raise ValueError('A bounded list of per-target controller choices is required')
    result = {}
    for item in items:
        if type(item) is not Choice or item.target in result:
            raise ValueError('Controller targets must be explicit and unique')
        result[item.target] = item
    return result


def validate(proposed, *, chosen=(), existing=()):
    """Accept only exact user choices or unchanged existing assignments.

    User-text interpretation belongs outside this boundary: the caller must
    resolve clarification answers into explicit choices, not copy an AI
    suggestion or another effect's source. No return value authorizes a SET.
    """
    wanted, selected, before = map(_by_target, (proposed, chosen, existing))
    for target, choice in selected.items():
        if wanted.get(target) != choice:
            raise ValueError('Respect the explicit '+target+' controller choice or ask a clarification')
    for target, choice in wanted.items():
        if target not in selected and before.get(target) != choice:
            raise ValueError('Ask which controller and Auto Engage mode to use for '+target)
    return tuple(wanted[target] for target in sorted(wanted))
