
from cards import ALL_CARDS
from enums import CardSubtype, TriggerType

birds = [c for c in ALL_CARDS if c.subtype == CardSubtype.BIRD and not c.is_unique]
print(f"Non-unique BIRDS: {len(birds)}")
for b in birds:
    print(f"  - {b.name}")

attack_cards = [c for c in ALL_CARDS if any(e.trigger == TriggerType.ATTACK for e in c.effects)]
print(f"Cards with ATTACK effects: {len(attack_cards)}")
for c in attack_cards[:5]:
    print(f"  - {c.name}")
