
import expanded_cards as sample_cards
from cards import CardTemplate

print("Checking card effect descriptions...")
for name, card in sample_cards.ALL_CARDS.items():
    print(f"Checking {name}...")
    if card.effects:
        for i, effect in enumerate(card.effects):
            desc = getattr(effect.effect_fn, 'description', None)
            print(f"  Effect {i} ({effect.trigger.name}): {desc}")
            if not desc:
                print(f"  WARNING: Missing description for {name} effect {i}")
    else:
        print("  No effects.")
