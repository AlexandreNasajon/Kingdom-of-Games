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
    deck: List[CardTemplate] = field(default_factory=list)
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
            "ELDER HAROUN: I have sat beneath this desert sky for fifty years, young one.",
            "In all that time, one truth has never changed: patience is the mightiest weapon.",
            "Build your deck slowly. Learn each card as you would learn a face.",
            "A deck of twenty known cards beats a deck of sixty strangers every time.",
            "The desert does not hurry. Neither should you.",
            "Visit the Card Shop to build your collection. Then challenge the House of Glory.",
            "Return to me whenever you wish. I am not going anywhere.",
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
            "ALDRIC: The desert road brought me far, and filled my satchel with wonders.",
            "Every card I carry has crossed three kingdoms to reach this camp.",
            "Offer me something from your collection and we shall speak the language of trade.",
        ],
    },
    "merchant_2": {
        "name": "Zara",
        "npc_type": "merchant",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "ZARA: These cards came all the way from the eastern kingdoms.",
            "The eastern sages say: never hold a card you do not understand.",
            "Fancy a trade, traveler? Knowledge changes hands here.",
        ],
    },
    "guard": {
        "name": "Kaelen",
        "npc_type": "guard",
        "sprite_name": "npc_guard",
        "dialogue": [
            "KAELEN: The capital is off limits to the unnamed.",
            "Only those with fame and fortune may pass through these gates.",
            "Prove yourself in the tournaments, earn a name, and then we shall speak.",
        ],
    },
    "traveler": {
        "name": "Mira",
        "npc_type": "traveler",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "MIRA: I found this card half-buried in the dunes at dawn.",
            "The desert leaves gifts for those who rise early.",
            "Take it — it chose you, not me.",
        ],
    },
    "influencer": {
        "name": "Lord Vex",
        "npc_type": "influencer",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "LORD VEX: Value is nothing but collective belief made solid.",
            "I know which cards the crowd will covet next season — before they do.",
            "Whisper the right name in the right ear, and markets move like dunes in wind.",
            "Want me to spread word about a card? People listen to me... for a price.",
        ],
    },
    "collector": {
        "name": "Old Samir",
        "npc_type": "collector",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "OLD SAMIR: Rarity is beauty. I have spent fifty years hunting cards no coin can buy.",
            "Each one I hold carries the echo of the artist who imagined it.",
            "Do not mistake a card's price for its worth. They are seldom the same thing.",
            "The desert teaches patience. The collector who waits always finds the rarer piece.",
            "I am growing old. Trade with me, young one — keep these treasures moving.",
        ],
    },
    "shop_vendor": {
        "name": "Bazaar Keeper",
        "npc_type": "shop_vendor",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "BAZAAR KEEPER: Welcome to the Card Shop! Every great deck begins here.",
            "I carry packs, singles, and the occasional hidden gem.",
            "Browse at your leisure. The sands of opportunity wait for no one.",
        ],
    },
    "tournament_keeper": {
        "name": "Arena Master Gorath",
        "npc_type": "tournament_keeper",
        "sprite_name": "npc_guard",
        "dialogue": [
            "ARENA MASTER: The House of Glory remembers every battle fought within its walls.",
            "Glory is earned, never given. A champion who was handed their crown is no champion.",
            "Enter a tournament, defeat your opponents, and carve your name into these sands.",
            "Begin in Bronze and climb — Silver, Gold, Platinum, Diamond... and the Kingdom Crown.",
            "Win and you shall be rewarded with coins and the right to face greater opponents.",
            "The arena is open. Step inside when you are ready.",
        ],
    },
    "pack_giver": {
        "name": "Dune Merchant",
        "npc_type": "pack_giver",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "DUNE MERCHANT: In the desert, what you give returns tenfold.",
            "I have traveled these sands longer than memory serves, giving cards to those who need them.",
            "Take these three packs, newcomer. The sands brought them to me; they are yours now.",
            "May fortune favour your draws. Every great collection begins with a single card.",
        ],
        "dialogue_registered": [
            "DUNE MERCHANT: I have already given you your welcome to the desert.",
            "The sands are generous — but wisdom knows when enough is enough.",
            "Build your deck, challenge others, and let the cards speak for themselves.",
        ],
    },
    "sergeant_drava": {
        "name": "Sergeant Drava",
        "npc_type": "fighter",
        "sprite_name": "npc_guard",
        "dialogue": [
            "SERGEANT DRAVA: Discipline is survival. A soldier without a plan is already defeated.",
            "I have held this post through three sandstorms and twice as many challengers.",
            "My deck is built on military principle: organized, layered, relentless.",
            "Attack cards win battles. Defense cards win wars. Know the difference.",
            "Challenge me if you believe your deck has the discipline mine does.",
        ],
    },
    "yael_swift": {
        "name": "Yael the Swift",
        "npc_type": "fighter",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "YAEL: Speed wins before the enemy knows the game has started.",
            "Strike first, think second — that is my creed and my victory.",
            "A slow deck is a dead deck. Fill yours with low-cost, high-damage cards.",
            "By the time your opponent sets up their strategy, I am already done.",
            "Keep up with me if you can. Most cannot.",
        ],
    },
    "leila": {
        "name": "Leila",
        "npc_type": "rare_merchant",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "LEILA: Knowledge is the true rare. I do not sell cards. I sell understanding.",
            "Every card I carry, I have studied. I know its history, its synergies, its weaknesses.",
            "Quality over quantity — always. Ten cards you understand are worth sixty you do not.",
            "Come, show me your collection. I will tell you what is truly precious among it.",
        ],
    },
    "rashid": {
        "name": "Rashid the Merchant",
        "npc_type": "merchant",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "RASHID: Trade is the lifeblood of civilization, and cards are its finest currency.",
            "Every card has a story — and every story has a price that changes with the wind.",
            "I have traded in twenty cities. The desert market is the most honest of all.",
            "No walls, no secrets, only supply and demand under an open sky.",
            "What is yours worth, traveler? Let us find out together.",
        ],
    },
    "the_oracle": {
        "name": "The Oracle",
        "npc_type": "mage",
        "sprite_name": "npc_merchant",
        "dialogue": [
            "THE ORACLE: I have seen your victory. I have also seen your defeat.",
            "Both paths exist. The one you walk depends entirely on the deck you build.",
            "Fate favors the prepared. Control the draw, control the battle.",
            "My deck is built not on strength but on inevitability. Every card I play is a prophecy.",
            "Dare to test your foresight against mine.",
        ],
    },
    "mirabel": {
        "name": "Mirabel",
        "npc_type": "mage",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "MIRABEL: Life is the most powerful force in this game — guard it jealously.",
            "Every life point you lose is a door closing. Every one you heal is a door reopened.",
            "Do not mistake kindness for weakness. My healing cards have outlasted armies.",
            "A deck that sustains itself can wait out any storm. Even the desert has an oasis.",
            "Challenge me, and discover what patience truly looks like.",
        ],
    },
    "cass": {
        "name": "Cass",
        "npc_type": "fighter",
        "sprite_name": "npc_traveler",
        "dialogue": [
            "CASS: The wild is honest. Beasts do not bluff. Neither do I.",
            "I speak the language of creatures that have never known a cage.",
            "A wurm cares nothing for your strategy. It simply devours everything in its path.",
            "My deck does not trick you. It overwhelms you with raw, honest force.",
            "Face my horde when you are ready. Or when you think you are.",
        ],
    },
    "lord_vexar": {
        "name": "Lord Vexar",
        "npc_type": "boss",
        "sprite_name": "npc_guard",
        "dialogue": [
            "LORD VEXAR: Power demands respect, and I have earned every grain of both.",
            "I have broken thirty challengers without losing a single life point.",
            "You carry the look of someone who believes effort is enough.",
            "It is not. Genius paired with power — that is what stands before you.",
            "Defeat me, and I will reward you with more than gold. I will give you respect.",
            "Fail... and you will at least have learned something worth knowing.",
        ],
    },
}


def create_npc_from_template(template_key, x, y):
    template = NPC_TEMPLATES.get(template_key)
    if not template:
        return None

    inv = []
    deck = []
    npc_type = template["npc_type"]

    # ── Inventory (trade cards) ────────────────────────────────────────────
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
    elif npc_type == "mentor":
        for _ in range(8):
            rarity = Rarity.RARE if random.random() < 0.6 else Rarity.EPIC
            inv.append(get_random_card(rarity))
    elif npc_type == "duelist":
        for _ in range(6):
            inv.append(get_random_card(Rarity.COMMON))
    elif npc_type == "guard":
        for _ in range(5):
            rarity = Rarity.COMMON if random.random() < 0.6 else Rarity.RARE
            inv.append(get_random_card(rarity))
    elif npc_type == "clerk":
        for _ in range(4):
            rarity = Rarity.COMMON if random.random() < 0.7 else Rarity.RARE
            inv.append(get_random_card(rarity))
    elif npc_type == "influencer":
        for _ in range(5):
            rarity = Rarity.RARE if random.random() < 0.6 else Rarity.EPIC
            inv.append(get_random_card(rarity))
    elif npc_type == "tournament_keeper":
        for _ in range(5):
            inv.append(get_random_card(Rarity.RARE))
    elif npc_type == "fighter":
        for _ in range(4):
            rarity = Rarity.COMMON if random.random() < 0.7 else Rarity.RARE
            inv.append(get_random_card(rarity))
    elif npc_type == "mage":
        for _ in range(5):
            rarity = Rarity.RARE if random.random() < 0.5 else Rarity.COMMON
            inv.append(get_random_card(rarity))
    elif npc_type == "rare_merchant":
        for _ in range(8):
            rarity = Rarity.RARE if random.random() < 0.7 else Rarity.EPIC
            inv.append(get_random_card(rarity))
    elif npc_type == "boss":
        for _ in range(6):
            rarity = Rarity.RARE if random.random() < 0.5 else Rarity.EPIC
            inv.append(get_random_card(rarity))

    # ── Specialty deck builders ────────────────────────────────────────────
    def _build_keyword_deck(keywords, size=20, common_ratio=0.6, rare_ratio=0.35):
        """Build a deck weighted toward cards matching any of the given keywords."""
        from cards import ALL_CARDS
        matched = [c for c in ALL_CARDS
                   if any(kw.lower() in c.name.lower() for kw in keywords)]
        rest_common = [c for c in ALL_CARDS if c.rarity == Rarity.COMMON and c not in matched]
        rest_rare   = [c for c in ALL_CARDS if c.rarity == Rarity.RARE   and c not in matched]
        result = []
        for _ in range(size):
            roll = random.random()
            if matched and roll < 0.55:
                result.append(random.choice(matched))
            elif roll < 0.55 + common_ratio * 0.45 and rest_common:
                result.append(random.choice(rest_common))
            elif rest_rare:
                result.append(random.choice(rest_rare))
            elif matched:
                result.append(random.choice(matched))
            else:
                result.append(get_random_card(Rarity.COMMON))
        return result

    # ── Duel deck (20 cards for NPCs that can be challenged) ──────────────
    if npc_type == "mentor":
        for _ in range(20):
            r2 = random.random()
            deck.append(get_random_card(Rarity.COMMON if r2 < 0.4 else (Rarity.RARE if r2 < 0.85 else Rarity.EPIC)))
    elif npc_type == "duelist":
        for _ in range(20):
            deck.append(get_random_card(Rarity.COMMON if random.random() < 0.8 else Rarity.RARE))
    elif npc_type == "guard":
        for _ in range(20):
            deck.append(get_random_card(Rarity.COMMON))
    elif npc_type == "merchant":
        for _ in range(20):
            r2 = random.random()
            deck.append(get_random_card(Rarity.COMMON if r2 < 0.5 else (Rarity.RARE if r2 < 0.9 else Rarity.EPIC)))
    elif npc_type == "traveler":
        for _ in range(20):
            deck.append(get_random_card(Rarity.COMMON if random.random() < 0.7 else Rarity.RARE))
    elif npc_type == "influencer":
        for _ in range(20):
            r2 = random.random()
            deck.append(get_random_card(Rarity.COMMON if r2 < 0.3 else (Rarity.RARE if r2 < 0.8 else Rarity.EPIC)))
    elif npc_type == "fighter":
        # Military/combat themed deck
        deck = _build_keyword_deck(
            ["Soldier", "Guard", "Knight", "Captain", "Sergeant", "Recruit",
             "Squire", "Battle", "Blade", "Sword", "Commander", "Infantry"],
            size=20)
    elif npc_type == "mage":
        # Spell/control/ability themed deck
        deck = _build_keyword_deck(
            ["Arcane", "Oracle", "Wisdom", "Knowledge", "Mind", "Pact",
             "Divination", "Inspiration", "Library", "Scroll", "Magic",
             "Heal", "Angel", "Blessing", "Reviv", "Resurrect", "Spirit"],
            size=20)
    elif npc_type in ("rare_merchant", "boss"):
        # Strong mixed deck with rares/epics
        for _ in range(20):
            r2 = random.random()
            deck.append(get_random_card(Rarity.COMMON if r2 < 0.2 else (Rarity.RARE if r2 < 0.7 else Rarity.EPIC)))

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
        deck=deck,
        dialogue=list(template["dialogue"]),
        dialogue_registered=list(template.get("dialogue_registered", [])),
        influence_targets=influence,
    )
