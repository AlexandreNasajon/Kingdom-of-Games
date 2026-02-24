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
    influence_targets: List[str] = field(default_factory=list)
    quest_flags: Dict[str, bool] = field(default_factory=dict)


NPC_TEMPLATES = {
    "grandpa": {
        "name": "Elder Haroun",
        "npc_type": "mentor",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "ELDER HAROUN: Welcome, young traveler.",
            "In this land, power comes from cards.",
            "Cards & Coins is the game of kings.",
            "Let me teach you the basics...",
            "Each card has a cost, attack, and defense.",
            "Build a deck of 20 cards and challenge opponents.",
            "Win tournaments to earn fame and fortune!",
            "Now go talk to my grandson for a practice match.",
        ],
    },
    "kid": {
        "name": "Young Tarek",
        "npc_type": "mentor",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "YOUNG TAREK: Hey! Grandpa said you're learning?",
            "Let's have a practice match!",
            "Don't worry, I'll go easy on you.",
        ],
    },
    "clerk": {
        "name": "House Clerk",
        "npc_type": "clerk",
        "sprite_name": "npc_guard",
        "dialogue": [
            "HOUSE CLERK: Welcome to the House of Glory!",
            "I see you're a new face around here.",
            "Let me register you as a member.",
            "Here are 3 Starter Packs to get you going!",
        ],
    },
    "merchant_1": {
        "name": "Aldric",
        "npc_type": "merchant",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "ALDRIC: Looking for cards? I've got the best deals.",
            "Browse my collection!",
        ],
    },
    "merchant_2": {
        "name": "Zara",
        "npc_type": "merchant",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "ZARA: Cards! Cards! Get your rare cards here!",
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
        influence_targets=influence,
    )
