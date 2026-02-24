import random
from cards import ALL_CARDS, Rarity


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
        for _ in range(9):
            r = random.random()
            if r < 0.95:
                rarity = Rarity.COMMON
            elif r < 0.99:
                rarity = Rarity.RARE
            else:
                rarity = Rarity.EPIC
            pack.append(get_random_card(rarity))
        r = random.random()
        rarity = Rarity.RARE if r < 0.95 else Rarity.EPIC
        pack.append(get_random_card(rarity))
    elif pack_type == "premium":
        for _ in range(4):
            r = random.random()
            rarity = Rarity.RARE if r < 0.90 else Rarity.EPIC
            pack.append(get_random_card(rarity))
        pack.append(get_random_card(Rarity.EPIC))
    return pack
