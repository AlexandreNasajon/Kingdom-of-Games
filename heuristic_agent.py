
import random
from typing import List, Optional
from game import Game, Player
from actions import (
    Action, PlayCardAction, UnitAttackAction, UnitDefendAction,
    UnitAbilityAction, EndPhaseAction, ChooseTargetAction,
    ChooseCardAction, ChooseYesNoAction, AttachRelicAction
)
from enums import Phase, CardType

class HeuristicAgent:
    def __init__(self, aggressive=True):
        self.aggressive = aggressive

    def select_action(self, game: Game, player_index: int, legal_actions: List[Action]) -> int:
        if not legal_actions:
            return -1 # Should not happen if game handles it, but just in case
        
        # Priority 1: Lethal Attack (if possible)
        # Simplified check: if attack action targets opponent and we have enough damage (hard to know without full calc)
        # So we skip complex lethal check for speed.

        # Priority 2: Play Cards (Spend Mana)
        # Prefer playing units over supports/relics generally, unless support is cheap/good.
        play_actions = [a for a in legal_actions if isinstance(a, PlayCardAction)]
        if play_actions:
            # Pick the most expensive card we can play (Mana efficiency)
            player = game.players[player_index]
            def get_cost(action):
                card = next((c for c in player.hand if c.id == action.card_id), None)
                return card.cost if card else 0

            best_play = max(play_actions, key=get_cost)
            return legal_actions.index(best_play)

        # Priority 3: Use Abilities (if free/good)
        ability_actions = [a for a in legal_actions if isinstance(a, UnitAbilityAction)]
        if ability_actions:
            # Just pick random ability for now, hard to evaluate without simulation
            return legal_actions.index(random.choice(ability_actions))

        # Priority 4: Attack
        attack_actions = [a for a in legal_actions if isinstance(a, UnitAttackAction)]
        if attack_actions:
            # Prefer attacking opponent directly if possible
            direct_attacks = [a for a in attack_actions if a.target_id == "opponent"]
            if direct_attacks:
                return legal_actions.index(direct_attacks[0])
            
            # Otherwise attack weakest unit
            # We need to find the target unit to check stats.
            # This is hard because action only has target_id.
            # Random attack is better than nothing.
            return legal_actions.index(random.choice(attack_actions))

        # Priority 5: Defend (if not aggressive)
        if not self.aggressive:
            defend_actions = [a for a in legal_actions if isinstance(a, UnitDefendAction)]
            if defend_actions:
                return legal_actions.index(random.choice(defend_actions))

        # Priority 6: End Phase (if nothing else interesting)
        end_actions = [a for a in legal_actions if isinstance(a, EndPhaseAction)]
        if end_actions:
            return legal_actions.index(end_actions[0])

        # Fallback: Random Action
        return random.randrange(len(legal_actions))
