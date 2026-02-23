
import random
import inspect
from typing import List, Dict, Optional, Tuple
import json
from dataclasses import dataclass

import re
from cards import CardTemplate
from enums import CardType
import cards as cards_module

class CardLibrary:
    _cards: List[CardTemplate] = []
    _by_name: Dict[str, CardTemplate] = {}

    @classmethod
    def load(cls):
        if cls._cards:
            return
        md_names = set()
        try:
            pats = [
                re.compile(r"^\s*###\s+(.+?)\s*$"),
                re.compile(r"^\s*-\s*(.+?)\s*$"),
                re.compile(r"`([^`]+)`"),
                re.compile(r"^\|\s*([^|]+?)\s*\|"),
            ]
            with open("cards.md", "r", encoding="utf-8") as f:
                for line in f:
                    for pat in pats:
                        for m in pat.finditer(line):
                            nm = m.group(1).strip()
                            nm = re.sub(r"\s*\(\d+\)\s*$", "", nm)
                            if 1 < len(nm) <= 64:
                                md_names.add(nm)
        except FileNotFoundError:
            md_names = None
        apply_filter = False # md_names is not None # Disabled filter to use CARTAS.csv source
        if apply_filter:
            any_match = False
            for t in getattr(cards_module, "CARD_TEMPLATES", []):
                if getattr(t, "is_token", False):
                    continue
                if t.name in md_names:
                    any_match = True
                    break
            if not any_match:
                apply_filter = False
        seen = set()
        for t in getattr(cards_module, "CARD_TEMPLATES", []):
            if getattr(t, "is_token", False):
                continue
            if apply_filter and t.name not in md_names:
                continue
            if t.name in seen:
                continue
            seen.add(t.name)
            cls._cards.append(t)
            cls._by_name[t.name] = t
        print(f"Loaded {len(cls._cards)} cards into library.")

    @classmethod
    def get_all_cards(cls) -> List[CardTemplate]:
        if not cls._cards:
            cls.load()
        return cls._cards

    @classmethod
    def get_card(cls, name: str) -> Optional[CardTemplate]:
        if not cls._cards:
            cls.load()
        return cls._by_name.get(name)

    @classmethod
    def get_random_card(cls) -> CardTemplate:
        if not cls._cards:
            cls.load()
        return random.choice(cls._cards)

class DeckBuilder:
    def __init__(self, deck_size=30, reserve_size=10):
        self.deck_size = deck_size
        self.reserve_size = reserve_size
        CardLibrary.load()

    def create_random_deck(self) -> List[CardTemplate]:
        deck = []
        while len(deck) < self.deck_size:
            card = CardLibrary.get_random_card()
            
            # Determine how many copies to try adding (1, 2, or 3)
            # This allows the AI to "understand" it can add up to 3 copies
            count_to_add = 1
            if not getattr(card, 'is_unique', False):
                    # Strong preference for playsets (3 copies)
                    # 95% chance for 3 copies, 5% for 2 (if space allows)
                    r = random.random()
                    if r < 0.95: count_to_add = 3
                    else: count_to_add = 2
                
                # Try to add the batch
            for _ in range(count_to_add):
                if len(deck) >= self.deck_size:
                    break
                if self._can_add(deck, card):
                    deck.append(card)
                else:
                    break # Stop if we hit the limit for this card
                    
        return deck

    def create_random_reserve(self, deck: List[CardTemplate]) -> List[CardTemplate]:
        reserve = []
        
        while len(reserve) < self.reserve_size:
            card_to_add = None
            count_to_add = 1
            
            # 50% chance: Try to complete a playset for a card already in the deck
            # This supports the "2 in deck, 1 in reserve" strategy
            if deck and random.random() < 0.5:
                # Find cards in deck that aren't maxed out (total < 3)
                candidates = []
                # We need to check uniqueness and max copies constraint
                # _can_add checks if we can add *one more*, so we use it to filter
                current_total_list = deck + reserve
                
                # Get unique cards present in deck to avoid checking same card multiple times
                deck_unique_cards = list({c.name: c for c in deck}.values())
                
                for c in deck_unique_cards:
                    if self._can_add(current_total_list, c):
                        candidates.append(c)
                
                if candidates:
                    card_to_add = random.choice(candidates)
                    # For completing playsets, we usually add 1 at a time here
                    count_to_add = 1 
            
            # If no deck-completion card selected, pick a new random card
            if not card_to_add:
                card_to_add = CardLibrary.get_random_card()
                
                # For new reserve cards, also allow batch adding (sideboard tech)
                if not getattr(card_to_add, 'is_unique', False):
                    # Strong preference for one-ofs (toolbox)
                    r = random.random()
                    if r < 0.90: count_to_add = 1
                    elif r < 0.98: count_to_add = 2
                    else: count_to_add = 3
            
            # Add the card(s)
            for _ in range(count_to_add):
                if len(reserve) >= self.reserve_size:
                    break
                
                current_total_list = deck + reserve
                if self._can_add(current_total_list, card_to_add):
                    reserve.append(card_to_add)
                else:
                    break
                    
        return reserve

    def _can_add(self, current_list: List[CardTemplate], card: CardTemplate) -> bool:
        # Constraint: Max 3 copies total (Deck + Reserve usually, but here we check list context)
        # Actually rules say Max 3 copies in Deck + Reserve COMBINED.
        # So when building deck, we just check deck. When building reserve, we check both.
        
        count = sum(1 for c in current_list if c.name == card.name)
        if count >= 3:
            return False
        
        if getattr(card, 'is_unique', False):
            if count >= 1:
                return False
        
        return True

    def mutate_deck(self, deck: List[CardTemplate], reserve: List[CardTemplate]) -> Tuple[List[CardTemplate], List[CardTemplate]]:
        """
        Returns a mutated copy of the deck and reserve.
        Mutation types:
        1. Swap card in deck with card from library.
        2. Swap card in reserve with card from library.
        3. Swap card between deck and reserve.
        """
        new_deck = list(deck)
        new_reserve = list(reserve)
        
        mutation_type = random.choice([1, 2, 3])
        
        if mutation_type == 1: # Deck Swap
            idx = random.randrange(len(new_deck))
            old_card = new_deck[idx]
            # Try to find a replacement that fits constraints
            for _ in range(10):
                new_card = CardLibrary.get_random_card()
                # Check constraints excluding the card we are removing
                temp_list = new_deck[:idx] + new_deck[idx+1:] + new_reserve
                if self._can_add(temp_list, new_card):
                    new_deck[idx] = new_card
                    break
                    
        elif mutation_type == 2: # Reserve Swap
            idx = random.randrange(len(new_reserve))
            for _ in range(10):
                new_card = CardLibrary.get_random_card()
                temp_list = new_deck + new_reserve[:idx] + new_reserve[idx+1:]
                if self._can_add(temp_list, new_card):
                    new_reserve[idx] = new_card
                    break
                    
        elif mutation_type == 3: # Swap Deck <-> Reserve
            d_idx = random.randrange(len(new_deck))
            r_idx = random.randrange(len(new_reserve))
            # Just swap, constraints (max 3 copies) are preserved because total counts don't change
            new_deck[d_idx], new_reserve[r_idx] = new_reserve[r_idx], new_deck[d_idx]
            
        return new_deck, new_reserve

    def save_deck(self, deck: List[CardTemplate], reserve: List[CardTemplate], filename: str):
        data = {
            "deck": [c.name for c in deck],
            "reserve": [c.name for c in reserve]
        }
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)

    def load_deck(self, filename: str) -> Tuple[List[CardTemplate], List[CardTemplate]]:
        with open(filename, 'r') as f:
            data = json.load(f)
        
        deck = [CardLibrary.get_card(name) for name in data["deck"] if CardLibrary.get_card(name)]
        reserve = [CardLibrary.get_card(name) for name in data["reserve"] if CardLibrary.get_card(name)]
        
        # Fill if missing (e.g. name changed)
        while len(deck) < self.deck_size:
            deck.append(CardLibrary.get_random_card())
        while len(reserve) < self.reserve_size:
            reserve.append(CardLibrary.get_random_card())
            
        return deck, reserve

# ─────────────────────────────────────────────
# Archetype Support
# ─────────────────────────────────────────────

@dataclass
class DeckList:
    deck: List[CardTemplate]
    reserve: List[CardTemplate]

    def to_dict(self):
        return {
            "deck": [c.name for c in self.deck],
            "reserve": [c.name for c in self.reserve]
        }

    @classmethod
    def from_dict(cls, data):
        deck = [CardLibrary.get_card(name) for name in data.get("deck", [])]
        reserve = [CardLibrary.get_card(name) for name in data.get("reserve", [])]
        # Filter out Nones if card not found
        deck = [c for c in deck if c]
        reserve = [c for c in reserve if c]
        return cls(deck, reserve)

def save_deck_to_file(decklist: DeckList, filename: str):
    with open(filename, 'w') as f:
        json.dump(decklist.to_dict(), f, indent=2)

def load_deck_from_file(filename: str) -> DeckList:
    with open(filename, 'r') as f:
        data = json.load(f)
    return DeckList.from_dict(data)

def generate_deck_name(decklist: DeckList) -> str:
    from collections import Counter
    
    # Calculate deck style
    if not decklist.deck:
        return "Empty Deck"
        
    avg_cost = sum(c.cost for c in decklist.deck) / len(decklist.deck)
    style = "Midrange"
    if avg_cost < 1.5: style = "Aggro"
    elif avg_cost > 2.5: style = "Control"

    # Count card frequencies
    counts = Counter(c.name for c in decklist.deck)
    
    # Find "Central Card": Max copies (3), then highest cost/rarity
    # We pick the highest cost card among those with max copies.
    max_copies = max(counts.values()) if counts else 0
    candidates = [name for name, count in counts.items() if count == max_copies]
    
    # Get card objects to check cost
    candidate_cards = []
    for name in candidates:
        for c in decklist.deck:
            if c.name == name:
                candidate_cards.append(c)
                break
    
    # Sort by cost descending, then name (for stability)
    candidate_cards.sort(key=lambda c: (c.cost, c.name), reverse=True)
    
    central_card = candidate_cards[0].name if candidate_cards else "Unknown"
    
    return f"{central_card} {style}"

def build_random_deck():
    builder = DeckBuilder()
    deck = builder.create_random_deck()
    reserve = builder.create_random_reserve(deck)
    dl = DeckList(deck, reserve)
    return dl

# TODO: Implement real archetype logic
ARCHETYPE_BUILDERS = {
    "Random 1": build_random_deck,
    "Random 2": build_random_deck,
    "Random 3": build_random_deck,
    "Random 4": build_random_deck,
}

def get_decklist(name: str) -> DeckList:
    if name in ARCHETYPE_BUILDERS:
        return ARCHETYPE_BUILDERS[name]()
    # Try to load from file if name ends with .json
    if name.endswith(".json"):
        try:
            return load_deck_from_file(name)
        except FileNotFoundError:
            pass
    return build_random_deck()

if __name__ == "__main__":
    builder = DeckBuilder()
    d, r = builder.create_random_deck(), builder.create_random_reserve([])
    print("Random Deck Generated:")
    for c in d:
        print(f"- {c.name}")
    print("\nReserve:")
    for c in r:
        print(f"- {c.name}")
