import random
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from cards import CardTemplate, Rarity
from systems.pack_system import get_random_card


@dataclass
class DialogueNode:
    text: str
    choices: Optional[List[Dict]] = None
    next_node: Optional[int] = None
    quest_flag: Optional[str] = None
    give_items: Optional[List[str]] = None


@dataclass
class NPCData:
    name: str
    npc_type: str
    sprite_name: str
    x: int
    y: int
    inventory: List[CardTemplate] = field(default_factory=list)
    dialogue: List[str] = field(default_factory=list)
    dialogue_registered: List[str] = field(default_factory=list)
    influence_targets: List[str] = field(default_factory=list)
    quest_flags: Dict[str, bool] = field(default_factory=dict)


NPC_TEMPLATES = {
    "grandpa": {
        "name": "Elder Haroun",
        "npc_type": "mentor",
        "sprite_name": "npc_guard",
        "dialogue": [
            "ELDER HAROUN: Ah, another soul drawn to the cards.",
            "I have spent fifty years mastering this game.",
            "Cards & Coins is the game of kings.",
            "Each card has a cost, attack, and defense.",
            "Build a deck of 20 cards and challenge opponents.",
            "Enter the arena to prove your worth.",
            "Win tournaments to earn fame and fortune!",
            "Now go speak to Tarek. He will test you first.",
        ],
    },
    "kid": {
        "name": "Young Tarek",
        "npc_type": "duelist",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "YOUNG TAREK: Hey! Grandpa says you want to learn?",
            "I challenge you to a duel!",
            "Don't hold back — I won't.",
        ],
    },
    "clerk": {
        "name": "House Clerk",
        "npc_type": "clerk",
        "sprite_name": "npc_guard",
        "dialogue": [
            "HOUSE CLERK: Welcome to the House of Glory!",
            "I see you're a new face around here.",
            "Let me register you as a challenger.",
            "Registration complete! Step into the arena and prove yourself.",
        ],
        "dialogue_registered": [
            "HOUSE CLERK: You are registered. The arena awaits.",
            "Enter the tent to compete in tournaments.",
        ],
    },
    "merchant_1": {
        "name": "Aldric",
        "npc_type": "merchant",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "ALDRIC: I trade cards from my travels across the desert.",
            "Offer me something from your collection and we'll talk.",
        ],
    },
    "merchant_2": {
        "name": "Zara",
        "npc_type": "merchant",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "ZARA: These cards came all the way from the eastern kingdoms.",
            "Fancy a trade, traveler?",
        ],
    },
    "guard": {
        "name": "Kaelen",
        "npc_type": "guard",
        "sprite_name": "npc_guard",
        "dialogue": [
            "KAELEN: The capital is off limits.",
            "Only those with fame and fortune may enter.",
            "Prove yourself in the tournaments first.",
        ],
    },
    "traveler": {
        "name": "Mira",
        "npc_type": "traveler",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "MIRA: I found this card on the road.",
            "You can have it if you want!",
        ],
    },
    "influencer": {
        "name": "Lord Vex",
        "npc_type": "influencer",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "LORD VEX: I know what's going to be big next season.",
            "Want me to spread the word about a card?",
            "People listen to me... for a price.",
        ],
    },
    "collector": {
        "name": "Old Samir",
        "npc_type": "collector",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "OLD SAMIR: I've spent my whole life collecting cards.",
            "Let me tell you about the philosophy of the game...",
            "A card's true value isn't its price, but its story.",
            "Every card represents a moment in history.",
            "The desert teaches patience. The market rewards it.",
            "I'm getting old. Take my collection, young one.",
            "Use it wisely.",
        ],
    },
    "shop_vendor": {
        "name": "Bazaar Keeper",
        "npc_type": "shop_vendor",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "BAZAAR KEEPER: Welcome! Browse my wares.",
            "I've got packs and singles for every taste.",
        ],
    },
}


def create_npc_from_template(template_key, x, y):
    template = NPC_TEMPLATES.get(template_key)
    if not template:
        return None

    inv = []
    npc_type = template["npc_type"]
    if npc_type == "merchant":
        for _ in range(8):
            rarity = Rarity.COMMON if random.random() < 0.6 else (Rarity.RARE if random.random() < 0.85 else Rarity.EPIC)
            inv.append(get_random_card(rarity))
    elif npc_type == "shop_vendor":
        for _ in range(12):
            rarity = Rarity.COMMON if random.random() < 0.5 else (Rarity.RARE if random.random() < 0.8 else Rarity.EPIC)
            inv.append(get_random_card(rarity))
    elif npc_type == "traveler":
        inv.append(get_random_card(Rarity.COMMON))
    elif npc_type == "collector":
        for _ in range(15):
            rarity = Rarity.RARE if random.random() < 0.7 else Rarity.EPIC
            inv.append(get_random_card(rarity))

    influence = []
    if npc_type == "influencer":
        from cards import ALL_CARDS
        sample = random.sample(ALL_CARDS, min(5, len(ALL_CARDS)))
        influence = [c.name for c in sample]

    return NPCData(
        name=template["name"],
        npc_type=npc_type,
        sprite_name=template["sprite_name"],
        x=x,
        y=y,
        inventory=inv,
        dialogue=list(template["dialogue"]),
        dialogue_registered=list(template.get("dialogue_registered", [])),
        influence_targets=influence,
    )
