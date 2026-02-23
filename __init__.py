"""
Kingdom of Games: Cards & Coins
Python Game Engine — for AI Training

Package Structure:
    enums.py        - All enumerations (CardType, Phase, TriggerType, ...)
    cards.py        - CardTemplate, CardInstance, Effect
    actions.py      - All action types (PlayCardAction, UnitAttackAction, ...)
    game.py         - Player, Game — core rules engine
    deck_builder.py - Card library loader and random deck builders
    ai_env.py       - KOGEnvironment (gym-like), RandomAgent, GreedyAgent
"""

from enums import (
    CardType, CardSubtype, Rarity, Phase,
    StatusEffect, TriggerType, PassiveEffect, ActionType, Zone
)
from cards import CardTemplate, CardInstance, Effect
from actions import (
    Action, PlayCardAction, UnitAttackAction, UnitDefendAction,
    UnitAbilityAction, AttachRelicAction, EndPhaseAction,
    ChooseTargetAction, ChooseCardAction, ChooseYesNoAction
)
from game import Game, Player, GameEvent, PendingChoice
from deck_builder import DeckBuilder, DeckList, build_random_deck
from ai_env import (
    KOGEnvironment, RandomAgent, GreedyAgent,
    encode_observation, observation_size,
    run_game, run_tournament
)

__version__ = "1.0.0"
__all__ = [
    # Enums
    "CardType", "CardSubtype", "Rarity", "Phase",
    "StatusEffect", "TriggerType", "PassiveEffect", "ActionType", "Zone",
    # Cards
    "CardTemplate", "CardInstance", "Effect",
    # Actions
    "Action", "PlayCardAction", "UnitAttackAction", "UnitDefendAction",
    "UnitAbilityAction", "AttachRelicAction", "EndPhaseAction",
    "ChooseTargetAction", "ChooseCardAction", "ChooseYesNoAction",
    # Game
    "Game", "Player", "GameEvent", "PendingChoice",
    # Decks
    "DeckBuilder", "DeckList", "build_random_deck",
    # AI
    "KOGEnvironment", "RandomAgent", "GreedyAgent",
    "encode_observation", "observation_size",
    "run_game", "run_tournament",
]
