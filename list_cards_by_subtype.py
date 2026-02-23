
import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

from cards import ALL_CARDS
from enums import CardSubtype, Rarity

def list_cards():
    cards_by_subtype = {}
    
    for card in ALL_CARDS:
        st = card.subtype.name
        if st not in cards_by_subtype:
            cards_by_subtype[st] = []
        cards_by_subtype[st].append(card)
        
    for st, cards in cards_by_subtype.items():
        print(f"\n--- {st} ({len(cards)}) ---")
        for c in cards:
            print(f"{c.name} ({c.rarity.name}, Cost: {c.cost}, Atk: {c.base_attack}, Def: {c.base_defense}){' [UNIQUE]' if c.is_unique else ''}")

if __name__ == "__main__":
    list_cards()
