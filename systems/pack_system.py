import random
from cards import ALL_CARDS, Rarity
from enums import CardType


CARDS_BY_RARITY = {
    Rarity.COMMON: [c for c in ALL_CARDS if c.rarity == Rarity.COMMON],
    Rarity.RARE: [c for c in ALL_CARDS if c.rarity == Rarity.RARE],
    Rarity.EPIC: [c for c in ALL_CARDS if c.rarity == Rarity.EPIC],
}


def get_random_card(rarity):
    pool = CARDS_BY_RARITY.get(rarity)
    if not pool:
        return random.choice(ALL_CARDS)
    return random.choice(pool)


def generate_pack(pack_type="regular"):
    pack = []
    if pack_type == "regular":
        # Slots 1-9: Common 95%, Rare 4%, Epic 1%
        for _ in range(9):
            r = random.random()
            if r < 0.95:
                rarity = Rarity.COMMON
            elif r < 0.99:
                rarity = Rarity.RARE
            else:
                rarity = Rarity.EPIC
            pack.append(get_random_card(rarity))
        # Slot 10: Rare 95%, Epic 5%
        r = random.random()
        rarity = Rarity.RARE if r < 0.95 else Rarity.EPIC
        pack.append(get_random_card(rarity))
    elif pack_type == "premium":
        # Slots 1-10: Rare 90%, Epic 10%
        for _ in range(10):
            r = random.random()
            rarity = Rarity.RARE if r < 0.90 else Rarity.EPIC
            pack.append(get_random_card(rarity))
        # Slots 11-14: Rare 60%, Epic 40%
        for _ in range(4):
            r = random.random()
            rarity = Rarity.RARE if r < 0.60 else Rarity.EPIC
            pack.append(get_random_card(rarity))
        # Slot 15: Epic 100%
        pack.append(get_random_card(Rarity.EPIC))
    return pack


# Curated 30-card starter deck: card name → how many copies.
# Only common units and supports — beginner-friendly curve (1-3 cost).
_STARTER_DECK_LIST = {
    # Units (22 copies)
    "Ambitious Recruit":   3,   # 1-cost, 2/1 — fast early pressure
    "Loyal Squire":        3,   # 1-cost, 1/1 — cheap board filler
    "Sergeant at Arms":    2,   # 1-cost, 1/2 — early blocker
    "Soldier of the Guard": 3,  # 2-cost, 2/2 — reliable mid-range
    "Helpful Soldier":     3,   # 2-cost, 2/2 — solid body
    "Defender Soldier":    3,   # 2-cost, 3/3 — great stats
    "Supporter Soldier":   2,   # 2-cost, 2/3 — tanky
    "Sword for Hire":      2,   # 3-cost, 3/3 — late curve
    "Primal Healer":       1,   # 3-cost, 3/3 — healing utility
    # Supports (8 copies)
    "Blessing of Might":   2,   # 1-cost — ATK buff
    "Iron Will":           2,   # 1-cost — protection
    "Curious Insight":     2,   # 1-cost — card draw
    "Crushing Charge":     2,   # 1-cost — attack boost
}

_CARD_LOOKUP = {c.name: c for c in ALL_CARDS}


def generate_starter_deck():
    """Return a list of 30 CardTemplate objects forming the starter deck.

    If a named card isn't found (e.g. different game config), the slot is
    filled with a random common unit or support instead so the count is
    always exactly 30.
    """
    deck = []
    fallback_pool = [c for c in ALL_CARDS
                     if c.rarity == Rarity.COMMON
                     and c.card_type in (CardType.UNIT, CardType.SUPPORT)]

    for name, count in _STARTER_DECK_LIST.items():
        template = _CARD_LOOKUP.get(name)
        for _ in range(count):
            if template:
                deck.append(template)
            elif fallback_pool:
                deck.append(random.choice(fallback_pool))

    # Safety: pad or trim to exactly 30
    while len(deck) < 30 and fallback_pool:
        deck.append(random.choice(fallback_pool))
    return deck[:30]
