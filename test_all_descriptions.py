
import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

from enums import TriggerType
from sample_cards import (
    YELLOW_SUNBIRD, LUCK, METAL_WINGS, WANDERING_MERCHANT, CARAVAN_MASTER,
    TRADE_ROUTE, MARKET_BAZAAR, GOLDEN_SCALES, CARRIER_PIGEON, STORM_EAGLE,
    SCOUT_SWALLOW, PHOENIX_FEATHER, DESERT_CAMEL
)
from expanded_cards import (
    RAT_DIGGER, RAT_KING, DEMON_ALTAR, BIRD_EMISSARY, BIRD_MATRIARCH,
    SOLDIER_RECRUIT, SOLDIER_CAPTAIN, SHIELD_BEARER, WAR_BANNER,
    MERCENARY_SWORD, BOUNTY_HUNTER, TREASURE_MAP,
    FOREST_DRUID, ELVEN_ARCHER, NATURES_BOUNTY,
    NECROMANCER, SKELETON_WARRIOR, GRAVE_DIGGER,
    ROYAL_GUARD, KING_ARTHUR, CASTLE_WALLS
)

def check_card(card):
    print(f"Checking {card.name}...")
    if card.effects:
        for i, effect in enumerate(card.effects):
            desc = getattr(effect.effect_fn, 'description', None)
            trigger = effect.trigger.name
            print(f"  Effect {i+1} [{trigger}]: {desc}")
            if desc is None:
                print(f"  !! WARNING: Missing description for {card.name} effect {i+1}")
    else:
        print("  No effects.")

def main():
    print("--- Checking Sample Cards ---")
    sample_list = [
        YELLOW_SUNBIRD, LUCK, METAL_WINGS, WANDERING_MERCHANT, CARAVAN_MASTER,
        TRADE_ROUTE, MARKET_BAZAAR, GOLDEN_SCALES, CARRIER_PIGEON, STORM_EAGLE,
        SCOUT_SWALLOW, PHOENIX_FEATHER, DESERT_CAMEL
    ]
    for card in sample_list:
        check_card(card)

    print("\n--- Checking Expanded Cards ---")
    expanded_list = [
        RAT_DIGGER, RAT_KING, DEMON_ALTAR, BIRD_EMISSARY, BIRD_MATRIARCH,
        SOLDIER_RECRUIT, SOLDIER_CAPTAIN, SHIELD_BEARER, WAR_BANNER,
        MERCENARY_SWORD, BOUNTY_HUNTER, TREASURE_MAP,
        FOREST_DRUID, ELVEN_ARCHER, NATURES_BOUNTY,
        NECROMANCER, SKELETON_WARRIOR, GRAVE_DIGGER,
        ROYAL_GUARD, KING_ARTHUR, CASTLE_WALLS
    ]
    for card in expanded_list:
        check_card(card)

if __name__ == "__main__":
    main()
