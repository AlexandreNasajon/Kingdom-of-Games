"""
Kingdom of Games: Cards & Coins
AI Training Environment

Provides a gym-like interface for training AI agents.

Observation space:
    Dictionary of numerical features representing the game state.

Action space:
    Flat integer index into list of legal actions for the current state.
    Varies per step (legal action masking).

Usage:
    env = KOGEnvironment(deck0_fn, deck1_fn)
    obs, info = env.reset()
    done = False
    while not done:
        legal_actions = env.legal_actions  # list of Action objects
        action_idx = agent.select(obs, legal_actions)  # agent picks index
        obs, reward, terminated, truncated, info = env.step(action_idx)
        done = terminated or truncated
"""

from __future__ import annotations

import numpy as np
from typing import Callable, List, Optional, Tuple, Dict, Any

from enums import CardType, CardSubtype, Phase, StatusEffect, PassiveEffect, TriggerType
from cards import CardInstance, CardTemplate
from game import Game, Player
from actions import Action
from deck_builder import DeckBuilder


# ─────────────────────────────────────────────
# Observation Encoding
# ─────────────────────────────────────────────

# We encode the game state as a fixed-size float32 vector.
# Categorical features are one-hot encoded. Continuous values are normalized.

# Feature layout (approximate sizes):
#   Player scalars: LP, coins, deck_size, hand_size, graveyard_size = 5 * 2 = 10
#   Field units (max 8 per player, 2 players = 16 slots * 8 features each) = 128
#   Hand cards (max 7 per player visible to self * 8 features) = 56
#   Phase one-hot (4 phases) = 4
#   Turn number (normalized) = 1

MAX_FIELD_UNITS = 8
MAX_HAND_CARDS = 10
MAX_RELICS = 4
UNIT_FEATURES = 10   # atk, def, pow_tok, wk_tok, paralyzed, poisoned, burned, defending, activated, fly
CARD_FEATURES = 6    # cost, type_unit, type_support, type_relic, atk, def


def _encode_unit(unit: Optional[CardInstance]) -> np.ndarray:
    """Encode a unit into a fixed-size vector."""
    if unit is None:
        return np.zeros(UNIT_FEATURES, dtype=np.float32)
    return np.array([
        unit.attack / 10.0,
        unit.defense / 10.0,
        unit.power_tokens / 5.0,
        unit.weak_tokens / 5.0,
        float(StatusEffect.PARALYZED in unit.status_effects),
        float(StatusEffect.POISONED in unit.status_effects),
        float(StatusEffect.BURNED in unit.status_effects),
        float(unit.is_defending),
        float(unit.activated_this_turn),
        float(PassiveEffect.FLY in unit.passives),
    ], dtype=np.float32)


def _encode_card(card: Optional[CardInstance]) -> np.ndarray:
    """Encode a hand card into a fixed-size vector."""
    if card is None:
        return np.zeros(CARD_FEATURES, dtype=np.float32)
    return np.array([
        card.cost / 10.0,
        float(card.card_type == CardType.UNIT),
        float(card.card_type == CardType.SUPPORT if card else 0),
        float(card.card_type == CardType.RELIC if card else 0),
        card.base_attack / 10.0,
        card.base_defense / 10.0,
    ], dtype=np.float32)


def encode_observation(game: Game, observer_index: int) -> np.ndarray:
    """
    Encode the full game state into a flat numpy array.
    observer_index: which player's perspective (0 or 1).
    """
    obs = []
    observer = game.players[observer_index]
    opponent = game.players[1 - observer_index]

    # ── Scalar features for each player ────────
    for player in [observer, opponent]:
        obs.extend([
            player.life_points / 30.0,
            player.coins / 20.0,
            len(player.deck) / 60.0,
            len(player.hand) / 10.0,
            len(player.graveyard) / 60.0,
        ])

    # ── Observer's hand ─────────────────────────
    for i in range(MAX_HAND_CARDS):
        card = observer.hand[i] if i < len(observer.hand) else None
        obs.extend(_encode_card(card))

    # ── Observer's field units ──────────────────
    for i in range(MAX_FIELD_UNITS):
        unit = observer.field_units[i] if i < len(observer.field_units) else None
        obs.extend(_encode_unit(unit))

    # ── Opponent's field units ──────────────────
    for i in range(MAX_FIELD_UNITS):
        unit = opponent.field_units[i] if i < len(opponent.field_units) else None
        obs.extend(_encode_unit(unit))

    # ── Phase one-hot ───────────────────────────
    phases = [Phase.COLLECT, Phase.DEVELOP, Phase.ACTIVATE, Phase.END]
    for p in phases:
        obs.append(float(game.phase == p))

    # ── Turn info ───────────────────────────────
    obs.append(game.turn_number / 50.0)
    obs.append(float(game.active_player_index == observer_index))

    return np.array(obs, dtype=np.float32)


def observation_size() -> int:
    """Return the size of the observation vector."""
    scalars = 5 * 2
    hand = MAX_HAND_CARDS * CARD_FEATURES
    my_units = MAX_FIELD_UNITS * UNIT_FEATURES
    op_units = MAX_FIELD_UNITS * UNIT_FEATURES
    phase = 4
    turn = 2
    return scalars + hand + my_units + op_units + phase + turn


# ─────────────────────────────────────────────
# KOGEnvironment
# ─────────────────────────────────────────────

class KOGEnvironment:
    """
    Gym-like environment for Kingdom of Games: Cards & Coins.

    Supports two agents (0 and 1). On each step, the environment
    expects the current active player to take an action.

    Observation: flat float32 numpy array (from active player's perspective).
    Action: integer index into env.legal_actions list.
    Reward: +1 for win, -1 for loss, 0 otherwise (sparse).
             Optionally shaped (see reward_shaping).
    """

    def __init__(
        self,
        deck0_fn: Callable = None,
        deck1_fn: Callable = None,
        reward_shaping: bool = True,
        max_turns: int = 200,
    ):
        """
        deck0_fn / deck1_fn: callables returning (deck, reserve) template lists.
                             Defaults to built-in sample decks.
        """
        def _default_deck_fn():
            builder = DeckBuilder()
            deck = builder.create_random_deck()
            reserve = builder.create_random_reserve(deck)
            return deck, reserve

        self.deck0_fn = deck0_fn or _default_deck_fn
        self.deck1_fn = deck1_fn or _default_deck_fn
        self.reward_shaping = reward_shaping
        self.max_turns = max_turns

        self.game: Optional[Game] = None
        self.legal_actions: List[Action] = []
        self._obs_size = observation_size()

    @property
    def observation_shape(self) -> tuple:
        return (self._obs_size,)

    def reset(self, seed: Optional[int] = None) -> Tuple[np.ndarray, dict]:
        """Reset the environment and return initial observation."""
        import random
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

        deck0, res0 = self.deck0_fn()
        deck1, res1 = self.deck1_fn()

        p0 = Player("Player0", 0, deck0, res0)
        p1 = Player("Player1", 1, deck1, res1)

        self.game = Game(p0, p1)
        self.game.start()
        self.legal_actions = self.game.get_legal_actions()

        obs = encode_observation(self.game, self.game.active_player_index)
        info = self._build_info()
        return obs, info

    def step(self, action_index: int) -> Tuple[np.ndarray, float, bool, bool, dict]:
        """
        Apply an action by index into env.legal_actions.

        Returns:
            obs        : observation from the new active player's perspective
            reward     : reward for the player who just acted
            terminated : True if the game ended
            truncated  : True if max_turns exceeded
            info       : additional info dict
        """
        assert self.game is not None, "Call reset() before step()."
        assert 0 <= action_index < len(self.legal_actions), (
            f"Action index {action_index} out of range (have {len(self.legal_actions)} legal actions)."
        )

        acting_player_index = self.game.active_player_index
        action = self.legal_actions[action_index]

        prev_lp_self = self.game.players[acting_player_index].life_points
        prev_lp_opp = self.game.players[1 - acting_player_index].life_points

        self.game.apply_action(action)

        terminated = self.game.is_over()
        truncated = self.game.turn_number > self.max_turns

        reward = self._compute_reward(acting_player_index, prev_lp_self, prev_lp_opp)

        if not terminated and not truncated:
            self.legal_actions = self.game.get_legal_actions()
        else:
            self.legal_actions = []

        obs = encode_observation(self.game, self.game.active_player_index)
        info = self._build_info()
        return obs, reward, terminated, truncated, info

    def _compute_reward(
        self, player_index: int, prev_lp_self: int, prev_lp_opp: int
    ) -> float:
        game = self.game
        # Terminal reward
        if game.is_over():
            if game.winner == player_index:
                return 1.0
            else:
                return -1.0

        if not self.reward_shaping:
            return 0.0

        # Shaped reward: delta in life-point advantage (normalized)
        curr_lp_self = game.players[player_index].life_points
        curr_lp_opp = game.players[1 - player_index].life_points

        delta_self = curr_lp_self - prev_lp_self
        delta_opp = prev_lp_opp - curr_lp_opp  # Positive if we damaged opponent

        return (delta_opp - delta_self) / 30.0 * 0.1  # Small shaped signal

    def _build_info(self) -> dict:
        game = self.game
        return {
            "turn": game.turn_number,
            "phase": game.phase.value,
            "active_player": game.active_player_index,
            "lp": [p.life_points for p in game.players],
            "coins": [p.coins for p in game.players],
            "n_legal_actions": len(self.legal_actions),
            "winner": game.winner,
        }

    def render(self) -> str:
        """Return a human-readable game state string."""
        if self.game is None:
            return "Game not started."
        return str(self.game)

    def legal_action_descriptions(self) -> List[str]:
        """Return human-readable descriptions of all legal actions."""
        descriptions = []
        for action in self.legal_actions:
            descriptions.append(_describe_action(action, self.game))
        return descriptions


def _describe_action(action: Action, game: Game) -> str:
    from actions import (
        PlayCardAction, UnitAttackAction, UnitDefendAction,
        UnitAbilityAction, AttachRelicAction, EndPhaseAction,
        ChooseTargetAction, ChooseCardAction, ChooseYesNoAction,
        ChooseOptionAction
    )

    def get_name(card_id: str) -> str:
        if card_id == "opponent": return "Opponent"
        if not card_id: return ""
        # Search all players for the card ID
        for p in game.players:
            res = p.find_card(card_id)
            if res:
                return res[0].name
        return card_id

    if isinstance(action, EndPhaseAction):
        return f"End {game.phase.value} phase"
    elif isinstance(action, PlayCardAction):
        name = get_name(action.card_id)
        tgt = f" → {get_name(action.target_id)}" if action.target_id else ""
        return f"Play {name}{tgt}"
    elif isinstance(action, UnitAttackAction):
        return f"Attack with {get_name(action.attacker_id)} → {get_name(action.target_id)}"
    elif isinstance(action, UnitDefendAction):
        return f"Defend with {get_name(action.unit_id)}"
    elif isinstance(action, UnitAbilityAction):
        tgt = f" → {get_name(action.target_id)}" if action.target_id else ""
        return f"Ability: {get_name(action.unit_id)}{tgt}"
    elif isinstance(action, AttachRelicAction):
        return f"Attach {get_name(action.relic_id)} to {get_name(action.unit_id)}"
    elif isinstance(action, ChooseTargetAction):
        return f"Choose target: {get_name(action.target_id)}"
    elif isinstance(action, ChooseCardAction):
        return f"Choose card: {get_name(action.card_id)}"
    elif isinstance(action, ChooseYesNoAction):
        return f"Choose: {'Yes' if action.choice else 'No'}"
    elif isinstance(action, ChooseOptionAction):
        if game.pending_choice and game.pending_choice.choice_type == action.action_type:
            # Try to show the text of the option if available
            if 0 <= action.option_index < len(game.pending_choice.options):
                 return f"Choose: {game.pending_choice.options[action.option_index]}"
        return f"Choose option: {action.option_index}"
    return str(action)


# ─────────────────────────────────────────────
# Random Agent (Baseline)
# ─────────────────────────────────────────────

class RandomAgent:
    """A baseline agent that picks a random legal action."""

    def __init__(self, seed: Optional[int] = None):
        import random
        self.rng = random.Random(seed)

    def select_action(self, obs: np.ndarray, legal_actions: List[Action]) -> int:
        if not legal_actions:
            raise ValueError("No legal actions available.")
        return self.rng.randint(0, len(legal_actions) - 1)


# ─────────────────────────────────────────────
# Greedy Heuristic Agent (Stronger Baseline)
# ─────────────────────────────────────────────

class GreedyAgent:
    """
    A simple heuristic agent that:
    1. Prefers actions that damage the opponent.
    2. Prefers playing high-cost cards when affordable.
    3. Defends if life points are low.
    4. Otherwise picks randomly.
    """

    def select_action(self, obs: np.ndarray, legal_actions: List[Action],
                      game: Game, player_index: int) -> int:
        from actions import UnitAttackAction, UnitDefendAction, PlayCardAction, EndPhaseAction

        player = game.players[player_index]
        opp = game.players[1 - player_index]

        # Priority 1: Kill opponent if possible
        for i, action in enumerate(legal_actions):
            if isinstance(action, UnitAttackAction) and action.target_id == "opponent":
                attacker_result = player.find_card(action.attacker_id)
                if attacker_result:
                    attacker = attacker_result[0]
                    if attacker.attack >= opp.life_points:
                        return i

        # Priority 2: Destroy a defender blocking us
        for i, action in enumerate(legal_actions):
            if isinstance(action, UnitAttackAction) and action.target_id != "opponent":
                return i

        # Priority 3: Play the most expensive card we can afford
        best_cost = -1
        best_i = -1
        for i, action in enumerate(legal_actions):
            if isinstance(action, PlayCardAction):
                card_result = player.find_card(action.card_id)
                if card_result and card_result[0].cost > best_cost:
                    best_cost = card_result[0].cost
                    best_i = i
        if best_i >= 0:
            return best_i

        # Priority 4: Defend if we're low on life
        if player.life_points <= 10:
            for i, action in enumerate(legal_actions):
                if isinstance(action, UnitDefendAction):
                    return i

        # Fallback: end phase
        for i, action in enumerate(legal_actions):
            if isinstance(action, EndPhaseAction):
                return i

        import random
        return random.randrange(len(legal_actions))


# ─────────────────────────────────────────────
# Self-Play Runner
# ─────────────────────────────────────────────

def run_game(
    agent0=None,
    agent1=None,
    deck0_fn=None,
    deck1_fn=None,
    verbose: bool = False,
) -> Dict[str, Any]:
    """
    Run a single game between two agents and return results.

    Agents must implement:
        select_action(obs, legal_actions, game, player_index) -> int
    or use RandomAgent / GreedyAgent.
    """
    agent0 = agent0 or RandomAgent()
    agent1 = agent1 or RandomAgent()

    env = KOGEnvironment(deck0_fn=deck0_fn, deck1_fn=deck1_fn)
    obs, info = env.reset()

    done = False
    steps = 0

    while not done:
        acting_pi = env.game.active_player_index
        agent = agent0 if acting_pi == 0 else agent1

        # Handle both simple agents (obs, actions) and game-aware agents
        # Check if agent is GreedyAgent OR MCTSAgent (by name to avoid circular import)
        if isinstance(agent, GreedyAgent) or agent.__class__.__name__ == "MCTSAgent":
            action_idx = agent.select_action(obs, env.legal_actions,
                                              env.game, acting_pi)
        else:
            action_idx = agent.select_action(obs, env.legal_actions)

        if verbose:
            desc = env.legal_action_descriptions()
            print(f"  [{env.game.players[acting_pi].name}] "
                  f"{desc[action_idx] if action_idx < len(desc) else action_idx}")

        obs, reward, terminated, truncated, info = env.step(action_idx)
        done = terminated or truncated
        steps += 1

        if verbose:
            print(f"  {env.render()}")

    result = {
        "winner": info["winner"],
        "winner_name": env.game.players[info["winner"]].name if info["winner"] is not None else "Draw",
        "turns": info["turn"],
        "steps": steps,
        "final_lp": info["lp"],
        "truncated": env.game.turn_number > env.max_turns,
    }

    if verbose:
        print(f"\n═══ GAME OVER ═══")
        print(f"Winner: {result['winner_name']}")
        print(f"Turns: {result['turns']} | Steps: {result['steps']}")
        print(f"Life Points: P0={result['final_lp'][0]} | P1={result['final_lp'][1]}")

    return result


def run_tournament(n_games: int = 100, verbose: bool = False) -> Dict[str, Any]:
    """
    Run N games between RandomAgent and GreedyAgent and report win rates.
    Useful for verifying the game engine is working correctly.
    """
    agent0 = RandomAgent(seed=42)
    agent1 = GreedyAgent()

    wins = [0, 0]
    draws = 0
    total_turns = 0

    for i in range(n_games):
        result = run_game(agent0, agent1, verbose=False)
        if result["winner"] is None:
            draws += 1
        else:
            wins[result["winner"]] += 1
        total_turns += result["turns"]

    return {
        "n_games": n_games,
        "wins_p0_random": wins[0],
        "wins_p1_greedy": wins[1],
        "draws": draws,
        "avg_turns": total_turns / n_games,
        "win_rate_greedy": wins[1] / n_games,
    }
