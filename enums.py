"""
Kingdom of Games: Cards & Coins
Enumerations — v2
"""

from enum import Enum, auto


class CardType(Enum):
    UNIT = "unit"
    SUPPORT = "support"
    RELIC = "relic"


class CardSubtype(Enum):
    BIRD = "bird"
    BEAST = "beast"
    MERCHANT = "merchant"
    SOLDIER = "soldier"
    DEMON = "demon"
    RAT = "rat"
    NOBLE = "noble"
    MAGE = "mage"
    ANGEL = "angel"
    WURM = "wurm"
    PLANT = "plant"
    ROGUE = "rogue"
    GOLEM = "golem"
    BUG = "bug"
    BERSERKER = "berserker"
    SPIRIT = "spirit"
    ZOMBIE = "zombie"
    TOKEN = "token"
    EQUIP = "equip"
    NULL = "null"


class Rarity(Enum):
    COMMON = "common"
    RARE = "rare"
    EPIC = "epic"
    UNIQUE = "unique"


class Phase(Enum):
    START = "start"
    COLLECT = "collect"
    DEVELOP = "develop"
    ACTIVATE = "activate"
    END = "end"
    GAME_OVER = "game_over"


class StatusEffect(Enum):
    PARALYZED = "paralyzed"
    POISONED = "poisoned"
    BURNED = "burned"


class TriggerType(Enum):
    ATTACK = "attack"
    DEFEND = "defend"
    ABILITY = "ability"
    GRUDGE = "grudge"
    RUSH = "rush"
    SURVIVOR = "survivor"
    LOOT = "loot"
    ENTER = "enter"
    DEATH = "death"
    HARVEST = "harvest"
    CLOSURE = "closure"
    START_TURN = "start_turn"
    RELIC = "relic"
    NONE = "none"


class PassiveEffect(Enum):
    FLY = "fly"
    OVERRUN = "overrun"
    TENACITY = "tenacity"
    DASH = "dash"
    TRADE = "trade"  # Merchant ability keyword
    HIRE = "hire"
    MULTI_ATTACK = "multi_attack"
    TAUNT = "taunt"
    DEFENDER = "defender"
    CANNOT_DEFEND = "cannot_defend"  # Cannot be declared as defender
    HEXPROOF = "hexproof"  # Cannot be affected by opponent's effects
    STATUS_IMMUNITY = "status_immunity"  # Cannot be poisoned/burned/weakened



class ActionType(Enum):
    PLAY_CARD = "play_card"
    UNIT_ATTACK = "unit_attack"
    UNIT_DEFEND = "unit_defend"
    UNIT_ABILITY = "unit_ability"
    ATTACH_RELIC = "attach_relic"
    END_PHASE = "end_phase"
    CHOOSE_TARGET = "choose_target"
    CHOOSE_CARD = "choose_card"
    CHOOSE_YES_NO = "choose_yes_no"
    CHOOSE_OPTION = "choose_option"
    HIRE_CARD = "hire_card"


class Zone(Enum):
    DECK = "deck"
    HAND = "hand"
    FIELD_UNITS = "field_units"
    FIELD_RELICS = "field_relics"
    GRAVEYARD = "graveyard"
    RESERVE = "reserve"
    OBLIVION = "oblivion"
