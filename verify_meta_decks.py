
import sys
import os

# Add current directory to path so we can import modules
sys.path.append(os.getcwd())

try:
    from cards import ALL_CARDS
    from meta_decks import META_DECKS
    from enums import Rarity
except ImportError as e:
    print(f"ImportError: {e}")
    sys.exit(1)

def verify_decks():
    all_card_names = {c.name: c for c in ALL_CARDS}
    
    print(f"Total cards in ALL_CARDS: {len(ALL_CARDS)}")
    
    errors = []
    
    for deck_name, (main_deck_names, reserve_deck_names) in META_DECKS.items():
        print(f"\nVerifying Deck: {deck_name}")
        
        # Check Main Deck
        main_counts = {}
        for name in main_deck_names:
            if name not in all_card_names:
                errors.append(f"Deck '{deck_name}': Card '{name}' not found in ALL_CARDS")
                continue
            
            card = all_card_names[name]
            main_counts[name] = main_counts.get(name, 0) + 1
            
        # Check Reserve Deck
        res_counts = {}
        for name in reserve_deck_names:
            if name not in all_card_names:
                errors.append(f"Deck '{deck_name}': Reserve Card '{name}' not found in ALL_CARDS")
                continue
            
            card = all_card_names[name]
            res_counts[name] = res_counts.get(name, 0) + 1
            
        # Validate Counts (Max 3 copies, 1 if unique)
        # Note: DeckBuilder/Game might allow 3 copies of unique cards if not restricted,
        # but usually unique means max 1 per deck.
        # Let's check card.is_unique
        
        combined_counts = {}
        for name, count in main_counts.items():
            combined_counts[name] = combined_counts.get(name, 0) + count
        for name, count in res_counts.items():
            combined_counts[name] = combined_counts.get(name, 0) + count
            
        for name, count in combined_counts.items():
            if name not in all_card_names: continue
            card = all_card_names[name]
            
            if card.is_unique:
                if count > 1:
                    errors.append(f"Deck '{deck_name}': Unique card '{name}' has {count} copies (max 1)")
            else:
                if count > 3:
                    errors.append(f"Deck '{deck_name}': Card '{name}' has {count} copies (max 3)")
                    
        # Validate Deck Size
        if len(main_deck_names) < 30:
            errors.append(f"Deck '{deck_name}': Main deck size {len(main_deck_names)} < 30")
        if len(reserve_deck_names) != 10:
            errors.append(f"Deck '{deck_name}': Reserve deck size {len(reserve_deck_names)} != 10")
            
    if errors:
        print("\nERRORS FOUND:")
        for err in errors:
            print(f"- {err}")
    else:
        print("\nAll decks verified successfully!")

if __name__ == "__main__":
    verify_decks()
