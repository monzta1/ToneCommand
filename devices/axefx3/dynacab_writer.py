"""Unregistered Dyna-Cab component using the existing preserving scalar engine.

No AI/GUI activation, legacy IR translation, other slot/channel, level, bypass,
routing, shared-memory install or Store. New hardware acceptance is separate.
"""
from dataclasses import dataclass
import json
import math
import re

from fm9.device import ReadOnly
from . import dynacab_map as mapping
from .dynacab_map import DynaCabEdit
from .settings_writer import SettingsWriter, _SettingsOutput


class _DynaCabOutput(_SettingsOutput):
    EDIT_TYPE = DynaCabEdit
    _display_query = staticmethod(mapping.display_query)

    @staticmethod
    def _checked_edit(edit):
        return DynaCabEdit(edit.preset,edit.control,edit.value)


@dataclass(frozen=True)
class DynaCabReview:
    edit: DynaCabEdit
    baseline: str
    expires: float

    def preview(self):
        before=json.loads(self.baseline)
        return dict(preset=self.edit.preset,scene=before['state']['scene'],family='CABINET',
            instance=1,channel='A',slot=1,control=self.edit.row.label,
            before=self.edit.row.describe(before['shown']),after=self.edit.row.describe(self.edit.value),
            source='dynacab',shared_channel=True,stored=False,
            warning='Other scenes sharing Cab channel A share this change. Mode changes alter the sound; external monitoring must be muted.')


class DynaCabWriter(SettingsWriter):
    """Exact MK2 firmware, typed once-only permit, unchanged shared transaction."""
    EDIT_TYPE = DynaCabEdit
    REVIEW_TYPE = DynaCabReview
    _display_query = staticmethod(mapping.display_query)

    @staticmethod
    def _output(port,chassis):
        return _DynaCabOutput(port,chassis)

    def _display(self,edit):
        text=self._text(62,edit.row.word)
        if edit.row.labels:
            found=[i for i,label in enumerate(edit.row.labels)
                   if type(text) is str and label.casefold()==text.casefold()]
            return found[0] if len(found)==1 else None
        if edit.control=='position' and text in ('Cap','CAP','Edge','EDGE'):
            return 0 if text.casefold()=='cap' else 10
        match=re.fullmatch(r'(\d{1,2}(?:\.\d{1,2})?)'+(' cm' if edit.control=='distance' else ''),text or '')
        return float(match[1]) if match else None

    def _setting_display(self,edit,state):
        fixture,row=edit.fixture,edit.row
        blocks=[block for block in state['status'] if block['effect_id']==62]
        words=state['bulk'].get('62')
        if (state['preset'][0]!=edit.preset or len(blocks)!=1 or blocks[0]['channel']!=0
                or blocks[0]['channels_supported']!=4 or words is None or len(words)!=424
                or words[31] not in (0,1) or (edit.control!='mode' and words[31]!=1)):
            raise ReadOnly('Existing Cab1/A and Dyna-Cab mode required; no automatic conversion')
        if any(m[8]==62 and m[9] in fixture.protected_modifiers for m in state['modifiers']):
            raise ReadOnly('Dyna-Cab setting or dependency is modifier-owned')
        shown=self._display(edit)
        if (type(shown) not in (int,float) or not math.isfinite(shown)
                or not 0<=shown<=row.maximum or abs(row.from_word(words[row.word])-shown)>row.tolerance):
            raise ReadOnly('Independent Dyna-Cab display and complete block disagree')
        return shown
