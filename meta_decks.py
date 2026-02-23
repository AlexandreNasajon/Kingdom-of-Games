from cards import ALL_CARDS, CardTemplate
from enums import CardType, CardSubtype, Rarity
import random

def get_card(name: str) -> CardTemplate:
    for card in ALL_CARDS:
        if card.name.lower() == name.lower():
            return card
    # Fallback for close matches or error
    raise ValueError(f"Card not found: {name}")

# --- Meta Deck Definitions ---
# Decks designed for high synergy and power level.
# Requirements: Min 30 cards main deck, 10 cards reserve.
# Focus on Rares and Epics.
# CONSTRAINT: Max 3 copies of any card across Main + Reserve (1 if unique).
# NEW REQUIREMENT: Each deck must play at least 3 cards that reveal/add from reserve.
# NEW REQUIREMENT: Reserve must be "silver bullet" cards (situational answers).

# Silver Bullets (Situational Answers)
SILVER_BULLETS = [
    "Versatile Sorcery",  # Choose 2: Damage/Discard/Destroy Relic/Erase Graveyard
    "Judgment Day",       # Destroy all units
    "Absolute Void",      # Erase all enemy units
    "Plague Cloud",       # Weak counters on enemies
    "Mental Collapse",    # Discard 2
    "Purge of Officials", # Force Sacrifice 2
    "Dominate Mind",      # Gain control
    "Triple Affliction"   # Status effects
]

# 1. Flying Aggro (Sky Terrors)
# Fetchers: Cloud-Peak Heron, High-Sky Sentinel, Bird Merchant
DECK_FLYING_AGGRO_MAIN = [
    # Fetch/Reveal from Reserve (9)
    "Cloud-Peak Heron", "Cloud-Peak Heron", "Cloud-Peak Heron",
    "High-Sky Sentinel", "High-Sky Sentinel", "High-Sky Sentinel",
    "Bird Merchant", "Bird Merchant", "Bird Merchant",
    # Units (18)
    "Bird Fly", "Bird Fly", "Bird Fly",
    "Aetherial Chimera", "Aetherial Chimera", "Aetherial Chimera",
    "Poison Mage", "Poison Mage", "Poison Mage",
    "Demon of Doom", "Demon of Doom", "Demon of Doom",
    "Demon of Knowledge", "Demon of Knowledge", "Demon of Knowledge",
    "Isfarael, Angel of Protection", "Isfarael, Angel of Protection", "Isfarael, Angel of Protection",
    # Relics/Spells (6)
    "Scepter of Mercy", "Scepter of Mercy", "Scepter of Mercy",
    "Wings of Icarus", "Wings of Icarus", "Wings of Icarus",
]
DECK_FLYING_AGGRO_RESERVE = [
    # Silver Bullets (10)
    "Versatile Sorcery", "Versatile Sorcery",
    "Judgment Day", "Judgment Day",
    "Plague Cloud", "Plague Cloud",
    "Absolute Void",
    "Mental Collapse",
    "Purge of Officials", "Purge of Officials"
]


# 2. Wurm Ramp (Behemoth Control)
# Fetchers: Angry Wurm, Wurm Call, Merchant's Investment
DECK_WURM_RAMP_MAIN = [
    # Fetch/Reveal from Reserve (9)
    "Angry Wurm", "Angry Wurm", "Angry Wurm",
    "Wurm Call", "Wurm Call", "Wurm Call",
    "Merchant's Investment", "Merchant's Investment", "Merchant's Investment",
    # Units (15)
    "Wise Wurm", "Wise Wurm", "Wise Wurm",
    "Hungry Wurm", "Hungry Wurm", "Hungry Wurm",
    "Duality Wurm", "Duality Wurm", "Duality Wurm",
    "Wurm Tyrant", "Wurm Tyrant", "Wurm Tyrant",
    "Wurm of the Desert", "Wurm of the Desert", "Wurm of the Desert",
    # Relics/Spells (9)
    "The Great Wurm Queen", "The Great Wurm Queen", "The Great Wurm Queen",
    "Sacrificial Altar", "Sacrificial Altar", "Sacrificial Altar",
    "Merchant Life", "Merchant Life", "Merchant Life"
]
DECK_WURM_RAMP_RESERVE = [
    # Silver Bullets (10)
    "Versatile Sorcery", "Versatile Sorcery",
    "Judgment Day", "Judgment Day",
    "Plague Cloud", "Plague Cloud",
    "Dominate Mind", "Dominate Mind",
    "Purge of Officials", "Purge of Officials"
]


# 3. Soldier Swarm (Elite Legion)
# Fetchers: Respected Captain, Merchant Reveal, Merchant Discard 3
DECK_SOLDIER_SWARM_MAIN = [
    # Fetch/Reveal from Reserve (9)
    "Respected Captain", "Respected Captain", "Respected Captain",
    "Merchant Reveal", "Merchant Reveal", "Merchant Reveal",
    "Merchant Discard 3", "Merchant Discard 3", "Merchant Discard 3",
    # Units (18)
    "Hodon, Champion of the Meek", "Hodon, Champion of the Meek", "Hodon, Champion of the Meek",
    "Sef, Unstoppable Swordsman", "Sef, Unstoppable Swordsman", "Sef, Unstoppable Swordsman",
    "Hiu, Honored Swordsman", "Hiu, Honored Swordsman", "Hiu, Honored Swordsman",
    "Remek, Fabled Rebel", "Remek, Fabled Rebel", "Remek, Fabled Rebel",
    "Hammer Knight", "Hammer Knight", "Hammer Knight",
    "Silver Knight", "Silver Knight", "Silver Knight",
    # Relics/Spells (6)
    "Hero's Monument", "Hero's Monument", "Hero's Monument",
    "Crown of Unity", "Crown of Unity", "Crown of Unity"
]
DECK_SOLDIER_SWARM_RESERVE = [
    # Silver Bullets (10)
    "Versatile Sorcery", "Versatile Sorcery",
    "Judgment Day", "Judgment Day",
    "Plague Cloud", "Plague Cloud",
    "Triple Affliction", "Triple Affliction",
    "Purge of Officials", "Purge of Officials"
]


# 4. Relic Control (Treasury of Power)
# Fetchers: Relic Hoarder, Merchant's Investment, Merchant Nomad
DECK_RELIC_CONTROL_MAIN = [
    # Fetch/Reveal from Reserve (9)
    "Relic Hoarder", "Relic Hoarder", "Relic Hoarder",
    "Merchant's Investment", "Merchant's Investment", "Merchant's Investment",
    "Merchant Nomad", "Merchant Nomad", "Merchant Nomad",
    # Relics (18)
    "The Ark of Victory", "The Ark of Victory", "The Ark of Victory",
    "The Spinning Sword of Fire", "The Spinning Sword of Fire", "The Spinning Sword of Fire",
    "Scepter of Judgment", "Scepter of Judgment", "Scepter of Judgment",
    "Scepter of Mercy", "Scepter of Mercy", "Scepter of Mercy",
    "Scepter of Victory", "Scepter of Victory", "Scepter of Victory",
    "White Rose Garden", "White Rose Garden", "White Rose Garden",
    # Units (6)
    "Lord of Roses", "Lord of Roses", "Lord of Roses",
    "Crown of Unity", "Crown of Unity", "Crown of Unity" # Relic actually
]
DECK_RELIC_CONTROL_RESERVE = [
    # Silver Bullets (10)
    "Versatile Sorcery", "Versatile Sorcery",
    "Judgment Day", "Judgment Day",
    "Plague Cloud", "Plague Cloud",
    "Absolute Void", "Absolute Void",
    "Purge of Officials", "Purge of Officials"
]


# 5. Sacrifice Combo (Dark Rituals)
# Fetchers: Herdos, Demon Invoker, Flesh Trader, Runic Sacrifice, Merchant's Dilemma
DECK_SACRIFICE_MAIN = [
    # Fetch/Reveal from Reserve (12)
    "Herdos, Demon Invoker", "Herdos, Demon Invoker", "Herdos, Demon Invoker",
    "Flesh Trader", "Flesh Trader", "Flesh Trader",
    "Runic Sacrifice", "Runic Sacrifice", "Runic Sacrifice",
    "Merchant's Dilemma", "Merchant's Dilemma", "Merchant's Dilemma",
    # Units (12)
    "Shemet, the Reanimator", "Shemet, the Reanimator", "Shemet, the Reanimator",
    "Demon of Doom", "Demon of Doom", "Demon of Doom",
    "Demon of Knowledge", "Demon of Knowledge", "Demon of Knowledge",
    "Protector Beast", "Protector Beast", "Protector Beast",
    # Relics/Spells (9)
    "Cursed Gateway", "Cursed Gateway", "Cursed Gateway",
    "Grimoire of Sacrifice", "Grimoire of Sacrifice", "Grimoire of Sacrifice",
    "Amulet of Transmutation", "Amulet of Transmutation", "Amulet of Transmutation"
]
DECK_SACRIFICE_RESERVE = [
    # Silver Bullets (10)
    "Versatile Sorcery", "Versatile Sorcery",
    "Judgment Day", "Judgment Day",
    "Plague Cloud", "Plague Cloud",
    "Dominate Mind", "Dominate Mind",
    "Purge of Officials", "Purge of Officials"
]

META_DECKS = {
    "Flying Aggro": (DECK_FLYING_AGGRO_MAIN, DECK_FLYING_AGGRO_RESERVE),
    "Wurm Ramp": (DECK_WURM_RAMP_MAIN, DECK_WURM_RAMP_RESERVE),
    "Soldier Swarm": (DECK_SOLDIER_SWARM_MAIN, DECK_SOLDIER_SWARM_RESERVE),
    "Relic Control": (DECK_RELIC_CONTROL_MAIN, DECK_RELIC_CONTROL_RESERVE),
    "Sacrifice Combo": (DECK_SACRIFICE_MAIN, DECK_SACRIFICE_RESERVE)
}

def get_meta_deck_and_reserve(deck_name: str = None):
    """Returns (main_deck, reserve_deck) lists of CardTemplates."""
    if deck_name is None:
        deck_name = random.choice(list(META_DECKS.keys()))
    
    if deck_name not in META_DECKS:
        raise ValueError(f"Unknown meta deck: {deck_name}")
        
    main_names, reserve_names = META_DECKS[deck_name]
    
    def names_to_cards(names):
        cards = []
        for name in names:
            try:
                cards.append(get_card(name))
            except ValueError:
                print(f"Warning: Card '{name}' not found in ALL_CARDS. Substituting random card.")
                cards.append(random.choice([c for c in ALL_CARDS if not c.is_token]))
        return cards

    main_deck = names_to_cards(main_names)
    reserve_deck = names_to_cards(reserve_names)
    
    # Enforce minimum sizes if missing cards caused issues (though substitution handles it)
    while len(main_deck) < 30:
        main_deck.append(random.choice(main_deck))
    while len(reserve_deck) < 10:
        reserve_deck.append(random.choice(reserve_deck))
        
    return main_deck, reserve_deck
