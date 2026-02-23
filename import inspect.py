import inspect
from cards import CardTemplate
import expanded_cards
import sample_cards

def _collect(module):
    out = []
    for name, obj in inspect.getmembers(module):
        if isinstance(obj, CardTemplate):
            out.append(obj)
    return out

_cards_expanded = _collect(expanded_cards)
_cards_sample = _collect(sample_cards)

_by_name = {}
for t in _cards_expanded:
    if getattr(t, "is_token", False):
        continue
    if t.name not in _by_name:
        _by_name[t.name] = t

for t in _cards_sample:
    if getattr(t, "is_token", False):
        continue
    if t.name not in _by_name:
        _by_name[t.name] = t

CARD_TEMPLATES = list(_by_name.values())