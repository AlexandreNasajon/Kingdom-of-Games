"""
Kingdom of Games: Cards & Coins
Action Definitions

All legal player actions are expressed as Action dataclasses.
The game engine validates and processes them.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, Any
from enums import ActionType


@dataclass
class Action:
    """Base class for all game actions."""
    action_type: ActionType
    player_index: int  # 0 or 1

    def to_dict(self) -> dict:
        return {
            "action_type": self.action_type.value,
            "player_index": self.player_index,
        }


@dataclass
class PlayCardAction(Action):
    """Play a card from hand to field."""
    card_id: str = ""          # CardInstance.id in hand
    target_id: Optional[str] = None  # For equip relics: unit to attach to

    def __init__(self, player_index: int, card_id: str, target_id: Optional[str] = None):
        super().__init__(ActionType.PLAY_CARD, player_index)
        self.card_id = card_id
        self.target_id = target_id


@dataclass
class UnitAttackAction(Action):
    """Declare an attack with one of your units."""
    attacker_id: str = ""     # CardInstance.id (allied unit)
    target_id: str = ""       # CardInstance.id (enemy unit) OR "opponent" for direct

    def __init__(self, player_index: int, attacker_id: str, target_id: str):
        super().__init__(ActionType.UNIT_ATTACK, player_index)
        self.attacker_id = attacker_id
        self.target_id = target_id


@dataclass
class UnitDefendAction(Action):
    """Declare a unit as defending."""
    unit_id: str = ""

    def __init__(self, player_index: int, unit_id: str):
        super().__init__(ActionType.UNIT_DEFEND, player_index)
        self.unit_id = unit_id


@dataclass
class UnitAbilityAction(Action):
    """Activate a unit's ability."""
    unit_id: str = ""
    target_id: Optional[str] = None  # Optional target for the ability

    def __init__(self, player_index: int, unit_id: str, target_id: Optional[str] = None):
        super().__init__(ActionType.UNIT_ABILITY, player_index)
        self.unit_id = unit_id
        self.target_id = target_id


@dataclass
class AttachRelicAction(Action):
    """Attach a relic equip from the relic zone to a unit."""
    relic_id: str = ""
    unit_id: str = ""

    def __init__(self, player_index: int, relic_id: str, unit_id: str):
        super().__init__(ActionType.ATTACH_RELIC, player_index)
        self.relic_id = relic_id
        self.unit_id = unit_id


@dataclass
class EndPhaseAction(Action):
    """End the current phase."""
    def __init__(self, player_index: int):
        super().__init__(ActionType.END_PHASE, player_index)


@dataclass
class ChooseTargetAction(Action):
    """Respond to a pending choice (target selection)."""
    target_id: str = ""        # ID of the chosen card / "opponent" / "self"

    def __init__(self, player_index: int, target_id: str):
        super().__init__(ActionType.CHOOSE_TARGET, player_index)
        self.target_id = target_id


@dataclass
class ChooseCardAction(Action):
    """Respond to a pending choice (card selection, e.g. discard)."""
    card_id: str = ""

    def __init__(self, player_index: int, card_id: str):
        super().__init__(ActionType.CHOOSE_CARD, player_index)
        self.card_id = card_id


@dataclass
class ChooseYesNoAction(Action):
    """Respond to an optional effect trigger."""
    choice: bool = True

    def __init__(self, player_index: int, choice: bool):
        super().__init__(ActionType.CHOOSE_YES_NO, player_index)
        self.choice = choice


@dataclass
class ChooseOptionAction(Action):
    """Respond to a pending choice (select an option from a list)."""
    option_index: int = 0

    def __init__(self, player_index: int, option_index: int):
        super().__init__(ActionType.CHOOSE_OPTION, player_index)
        self.option_index = option_index


# ─────────────────────────────────────────────
# Action Encoding for AI
# ─────────────────────────────────────────────

# The AI will work with flat integer action indices.
# The environment maintains a mapping from legal action list to integers.
# See ai_env.py for the full encoding scheme.
