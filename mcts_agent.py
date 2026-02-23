"""
Kingdom of Games: Cards & Coins
MCTS Agent — Small but Powerful

Monte Carlo Tree Search with:
  - UCB1 selection (exploration vs exploitation)
  - Heuristic-guided rollouts (not pure random)
  - Fast state evaluation function
  - Configurable simulation budget
  - AlphaGo-style Neural Network integration (Optional)

Usage:
    from KoG - AI.mcts_agent import MCTSAgent, AlphaMCTSAgent
    from KoG - AI.ai_env import KOGEnvironment

    # Classic MCTS
    agent = MCTSAgent(simulations=200, rollout_depth=15)
    
    # AlphaGo MCTS
    agent = AlphaMCTSAgent(model_path="model.pth", simulations=200)

    env = KOGEnvironment(...)
    obs, info = env.reset()

    while not done:
        pi = env.game.active_player_index
        action_idx = agent.select_action(obs, env.legal_actions, env.game, pi)
        obs, reward, terminated, truncated, info = env.step(action_idx)
"""

from __future__ import annotations

import copy
import logging
import math
import random
import time
from typing import List, Optional, Dict, Tuple

from enums import Phase, CardType, CardSubtype, PassiveEffect, StatusEffect, TriggerType
from cards import CardInstance
from game import Game, Player
from actions import (
    Action, PlayCardAction, UnitAttackAction, UnitDefendAction,
    UnitAbilityAction, EndPhaseAction, ChooseTargetAction,
    ChooseCardAction, ChooseYesNoAction, AttachRelicAction,
)

# Optional Torch Import
try:
    import torch
    import torch.nn.functional as F
    from alphago_net import AlphaKoGNet, GameEncoder, ACTION_SPACE_SIZE
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False
    ACTION_SPACE_SIZE = 100

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# State Evaluation Heuristic
# ─────────────────────────────────────────────────────────────

def evaluate_state(game: Game, player_index: int) -> float:
    """
    Fast heuristic evaluation of a game state from the perspective
    of player_index. Returns a value in [-1, 1].

    Components:
      - Life point advantage (most important)
      - Board presence (total attack/defense on field)
      - Hand size advantage (future options)
      - Coin advantage (development power)
      - Defender presence (survival)
    """
    if game.is_over():
        if game.winner == player_index:
            return 1.0
        elif game.winner == (1 - player_index):
            return -1.0
        else:
            return 0.0

    p  = game.players[player_index]
    op = game.players[1 - player_index]

    # Life points (range 0-60, normalized)
    lp_score = (p.life_points - op.life_points) / 60.0

    # Board power: sum of effective attack + defense
    def board_power(player: Player) -> float:
        return sum(u.attack + u.defense for u in player.field_units)

    bp_self = board_power(p)
    bp_opp  = board_power(op)
    board_score = (bp_self - bp_opp) / max(bp_self + bp_opp + 1, 10)

    # Hand size advantage (future options)
    hand_score = (len(p.hand) - len(op.hand)) / 10.0

    # Coin advantage
    coin_score = (p.coins - op.coins) / 10.0

    # Status disadvantage on own units
    status_penalty = sum(
        len(u.status_effects) + u.weak_tokens * 0.5
        for u in p.field_units
    ) / 10.0
    status_opp = sum(
        len(u.status_effects) + u.weak_tokens * 0.5
        for u in op.field_units
    ) / 10.0

    # Weighted combination
    # Adjusted weights to encourage playing cards (board presence) over hoarding (hand/coins)
    score = (
        lp_score    * 0.50 +
        board_score * 0.40 +
        hand_score  * 0.05 +
        coin_score  * 0.01 +
        (status_opp - status_penalty) * 0.04
    )

    return max(-1.0, min(1.0, score))


# ─────────────────────────────────────────────────────────────
# Rollout Policy (smart random)
# ─────────────────────────────────────────────────────────────

def rollout_score_action(action: Action, game: Game, player_index: int) -> float:
    """
    Score an action for the rollout policy.
    Higher = more likely to be chosen.
    This guides rollouts toward reasonable play without full search.
    """
    p  = game.players[player_index]
    op = game.players[1 - player_index]

    if isinstance(action, UnitAttackAction):
        attacker_info = p.find_card(action.attacker_id)
        if not attacker_info:
            return 1.0
        attacker = attacker_info[0]

        # Direct kill = massive bonus
        if action.target_id == "opponent":
            if attacker.attack >= op.life_points:
                return 1000.0
            return 3.0 + attacker.attack * 0.5

        # Killing a unit = good
        target_info = op.find_card(action.target_id)
        if target_info:
            target = target_info[0]
            kills = attacker.attack >= target.defense
            no_loss = target.attack < attacker.defense
            score = 2.0
            if kills: score += 4.0
            if no_loss: score += 2.0
            if kills and no_loss: score += 3.0  # favorable trade
            if attacker.has_passive(PassiveEffect.OVERRUN) and kills:
                score += 1.0
            return score
        return 1.0

    elif isinstance(action, PlayCardAction):
        card_info = p.find_card(action.card_id)
        if not card_info:
            return 1.0
        card = card_info[0]
        # Prefer higher-cost cards (more impactful)
        base = 1.5 + card.cost * 0.3
        # Bonus for units (board presence)
        if card.card_type == CardType.UNIT:
            base += 1.0
        return base

    elif isinstance(action, UnitDefendAction):
        unit_info = p.find_card(action.unit_id)
        if unit_info:
            unit = unit_info[0]
            # Defend more when life is low or unit is big
            if p.life_points <= 12:
                return 3.0 + unit.defense * 0.3
            return 1.0 + unit.defense * 0.2
        return 1.0

    elif isinstance(action, UnitAbilityAction):
        return 2.0

    elif isinstance(action, EndPhaseAction):
        # Strongly prefer not ending early if we have options
        if game.phase == Phase.DEVELOP:
            # In Develop phase, almost always better to play cards if possible
            return 0.01
        elif game.phase == Phase.ACTIVATE:
            # In Activate phase, almost always better to attack/use abilities
            return 0.01
        return 0.3

    elif isinstance(action, (ChooseTargetAction, ChooseCardAction, ChooseYesNoAction)):
        return 1.0

    return 1.0


def rollout_pick(actions: List[Action], game: Game, player_index: int,
                 temperature: float = 1.0) -> int:
    """
    Sample an action index using softmax-weighted scores.
    temperature=0 → greedy, temperature=1 → proportional sampling.
    """
    scores = [rollout_score_action(a, game, player_index) for a in actions]

    if temperature == 0:
        return scores.index(max(scores))

    # Softmax-like weighted sampling
    total = sum(scores)
    if total <= 0:
        return random.randrange(len(actions))
    probs = [s / total for s in scores]
    return random.choices(range(len(actions)), weights=probs)[0]


# ─────────────────────────────────────────────────────────────
# MCTS Node
# ─────────────────────────────────────────────────────────────

class MCTSNode:
    """A node in the MCTS tree representing a game state."""

    __slots__ = ['parent', 'action', 'player_index', 'children',
                 'untried_actions', 'wins', 'visits', '_terminal', 'prior']

    def __init__(self, parent: Optional[MCTSNode], action: Optional[Action],
                 player_index: int, legal_actions: List[Action], prior: float = 0.0):
        self.parent = parent
        self.action = action            # action that led to this node
        self.player_index = player_index
        self.children: List[MCTSNode] = []
        self.untried_actions: List[Action] = list(legal_actions)
        self.wins: float = 0.0
        self.visits: int = 0
        self._terminal: bool = len(legal_actions) == 0
        self.prior: float = prior       # Prior probability P(s,a) from policy network

    def is_terminal(self) -> bool:
        return self._terminal
    
    def is_leaf(self) -> bool:
        return len(self.children) == 0

    def is_fully_expanded(self) -> bool:
        return len(self.untried_actions) == 0

    def ucb1(self, c: float = 1.414) -> float:
        """Standard UCB1 score for classic MCTS."""
        if self.visits == 0:
            return float('inf')
        exploit = self.wins / self.visits
        explore = c * math.sqrt(math.log(self.parent.visits) / self.visits)
        return exploit + explore
    
    def puct(self, c: float = 1.0) -> float:
        """PUCT score for AlphaGo MCTS."""
        # Q value (exploitation)
        if self.visits == 0:
            q_value = 0.0
        else:
            # Normalize wins to [-1, 1] for Q
            # wins stores accumulated value.
            q_value = self.wins / self.visits
            
        # U value (exploration)
        # P(s,a) * sqrt(N(s)) / (1 + N(s,a))
        # Note: self.parent.visits is N(s) (visits to parent state)
        u_value = c * self.prior * math.sqrt(self.parent.visits) / (1 + self.visits)
        
        return q_value + u_value

    def best_child(self, c: float = 1.414, use_puct: bool = False) -> MCTSNode:
        if use_puct:
            return max(self.children, key=lambda ch: ch.puct(c))
        return max(self.children, key=lambda ch: ch.ucb1(c))

    def most_visited_child(self) -> MCTSNode:
        if not self.children:
            return None
        return max(self.children, key=lambda ch: ch.visits)


# ─────────────────────────────────────────────────────────────
# MCTS Agent
# ─────────────────────────────────────────────────────────────

class MCTSAgent:
    """
    Monte Carlo Tree Search agent.

    Args:
        simulations:   number of MCTS rollouts per move decision
        rollout_depth: max steps in each rollout simulation
        c_explore:     UCB1 exploration constant (higher = more exploration)
        time_limit:    optional wall-clock limit in seconds (overrides simulations)
        rollout_temp:  rollout policy temperature (0=greedy, 1=weighted random)
        verbose:       print search info per move
    """

    def __init__(
        self,
        simulations: int = 150,
        rollout_depth: int = 20,
        c_explore: float = 1.414,
        time_limit: Optional[float] = None,
        rollout_temp: float = 0.8,
        verbose: bool = False,
    ):
        self.simulations  = simulations
        self.rollout_depth = rollout_depth
        self.c_explore    = c_explore
        self.time_limit   = time_limit
        self.rollout_temp = rollout_temp
        self.verbose      = verbose

        # Stats
        self.total_sims   = 0
        self.total_calls  = 0

    def select_action(self, obs, legal_actions: List[Action],
                      game: Game, player_index: int) -> int:
        """Return the index of the best action in legal_actions."""
        if len(legal_actions) == 1:
            return 0

        # Use search to find the best action
        root = self.search(game, player_index, legal_actions)

        # Pick best child by visit count (most robust)
        if not root.children:
            # No simulations ran (shouldn't happen), fall back to greedy
            return self._greedy_fallback(legal_actions, game, player_index)

        best = root.most_visited_child()

        # Avoid ending the phase when proactive actions exist
        # Prefer a non-pass action if available among children
        try:
            from actions import EndPhaseAction
            proactive_exists = any(
                not isinstance(a, EndPhaseAction) for a in legal_actions
            )
            if proactive_exists and best is not None:
                if isinstance(best.action, EndPhaseAction):
                    # Pick the most visited non-EndPhase child if any
                    non_pass = [ch for ch in root.children if ch.action is not None and not isinstance(ch.action, EndPhaseAction)]
                    if non_pass:
                        best = max(non_pass, key=lambda ch: ch.visits)
        except Exception:
            # Safety: if anything goes wrong, keep original best
            pass

        if self.verbose:
            logger.info(f"[MCTS] {root.visits} sims | "
                  f"Best: {type(best.action).__name__} "
                  f"({best.visits}v, {best.wins/max(best.visits,1):.2f}wr)")

        # Find the index in legal_actions that matches best.action
        for i, a in enumerate(legal_actions):
            if _actions_equal(a, best.action):
                return i
        # As a last resort, pick the first proactive action
        try:
            from actions import EndPhaseAction
            for i, a in enumerate(legal_actions):
                if not isinstance(a, EndPhaseAction):
                    return i
        except Exception:
            pass
        return 0

    def search(self, game: Game, player_index: int, legal_actions: Optional[List[Action]] = None) -> MCTSNode:
        """Run MCTS simulations and return the root node."""
        if legal_actions is None:
            legal_actions = game.get_legal_actions()

        # Build root node
        root = MCTSNode(
            parent=None, action=None,
            player_index=player_index,
            legal_actions=legal_actions,
        )

        # Run simulations
        deadline = time.time() + self.time_limit if self.time_limit else None
        sims_done = 0

        while True:
            if deadline and time.time() >= deadline:
                break
            if not deadline and sims_done >= self.simulations:
                break

            self._run_simulation(root, game, player_index)
            sims_done += 1

        self.total_sims  += sims_done
        self.total_calls += 1

        return root

    def get_action_probs(self, game: Game, player_index: int, temp: float = 1.0) -> Tuple[int, List[float], MCTSNode]:
        """
        Run MCTS and return (selected_action_idx, probs, root_node).
        Used for AlphaZero training.
        """
        legal_actions = game.get_legal_actions()
        if not legal_actions:
            return -1, [], None

        root = self.search(game, player_index, legal_actions)

        if not root.children:
            return 0, [1.0/len(legal_actions)] * len(legal_actions), root

        visits = [child.visits for child in root.children]

        if temp == 0:
            best_idx = visits.index(max(visits))
            probs = [0.0] * len(visits)
            probs[best_idx] = 1.0
        else:
            # Softmax with temperature
            if temp == 1.0:
                total = sum(visits)
                probs = [v / total for v in visits]
            else:
                visits_pow = [v ** (1.0 / temp) for v in visits]
                total = sum(visits_pow)
                probs = [v / total for v in visits_pow]

        # Map back to legal_actions indices
        final_probs = [0.0] * len(legal_actions)
        matched_count = 0
        for i, child in enumerate(root.children):
            found = False
            for j, action in enumerate(legal_actions):
                if _actions_equal(child.action, action):
                    final_probs[j] = probs[i]
                    found = True
                    matched_count += 1
                    break
            if not found:
                logger.warning(f"Action mismatch! Child action: {child.action} not found in legal_actions: {legal_actions}")

        if matched_count == 0 and root.children:
             logger.error(f"No actions matched! Root children: {len(root.children)}, Legal: {len(legal_actions)}")
             # Fallback to uniform
             return 0, [1.0/len(legal_actions)] * len(legal_actions), root
        
        # Normalize final_probs if sum > 0
        total_final = sum(final_probs)
        if total_final > 0:
            final_probs = [p / total_final for p in final_probs]
        else:
            # Should be covered by matched_count check, but just in case
            logger.warning("All matched actions have 0 probability (e.g. temperature=0 but best action not matched). Fallback to uniform.")
            return 0, [1.0/len(legal_actions)] * len(legal_actions), root

        # Select action based on probs
        selected_idx = random.choices(range(len(legal_actions)), weights=final_probs)[0]

        return selected_idx, final_probs, root
    
    def _run_simulation(self, root: MCTSNode, game: Game, player_index: int):
        """
        Execute one MCTS simulation: Selection -> Expansion -> Rollout -> Backprop
        """
        # Clone the game state for this simulation
        sim_game = copy.deepcopy(game)

        # Selection + Expansion
        node, sim_game = self._select_expand(root, sim_game)

        # Rollout
        value = self._rollout(sim_game, player_index)

        # Backpropagation
        self._backprop(node, value, player_index)

    # ── Tree Operations ─────────────────────────────────────

    def _select_expand(self, node: MCTSNode, game: Game) -> Tuple[MCTSNode, Game]:
        """Walk the tree using UCB1, then expand one new node."""
        while not game.is_over():
            if not node.is_fully_expanded():
                return self._expand(node, game)

            if not node.children:
                # Leaf node that can't expand further
                break

            # Select best child and apply its action
            node = node.best_child(self.c_explore, use_puct=False)
            game = self._apply_action_safe(game, node.action)

        return node, game

    def _expand(self, node: MCTSNode, game: Game) -> Tuple[MCTSNode, Game]:
        """Expand one untried action, return the new child and resulting game."""
        action = node.untried_actions.pop(random.randrange(len(node.untried_actions)))
        child_game = self._apply_action_safe(game, action)

        legal = child_game.get_legal_actions() if not child_game.is_over() else []
        child = MCTSNode(
            parent=node,
            action=action,
            player_index=child_game.active_player_index,
            legal_actions=legal,
        )
        node.children.append(child)
        return child, child_game

    def _rollout(self, game: Game, perspective: int) -> float:
        """
        Simulate from current state to terminal or max depth.
        Uses the heuristic policy for action selection.
        """
        depth = 0
        while not game.is_over() and depth < self.rollout_depth:
            legal = game.get_legal_actions()
            if not legal:
                break
            pi = game.active_player_index
            idx = rollout_pick(legal, game, pi, self.rollout_temp)
            game = self._apply_action_safe(game, legal[idx])
            depth += 1

        return evaluate_state(game, perspective)

    def _backprop(self, node: MCTSNode, value: float, perspective: int):
        """Propagate result back up the tree."""
        while node is not None:
            node.visits += 1
            # Win from the perspective of node's parent's player
            # (i.e., if this node was created by player X, value benefits X)
            if node.parent is not None:
                node.wins += value if node.parent.player_index == perspective else -value
            else:
                node.wins += value
            node = node.parent

    # ── Helpers ─────────────────────────────────────────────

    @staticmethod
    def _apply_action_safe(game: Game, action: Action) -> Game:
        """Apply an action, silently ignore if invalid."""
        try:
            game.apply_action(action)
        except Exception:
            # In MCTS expansion/rollout, we might pick invalid actions.
            # We catch and ignore to keep the search robust, but log debug just in case.
            logger.debug(f"MCTS tried invalid action: {action}", exc_info=True)
            pass
        return game

    @staticmethod
    def _greedy_fallback(legal_actions: List[Action], game: Game, pi: int) -> int:
        """Simple greedy selection as emergency fallback."""
        scores = [rollout_score_action(a, game, pi) for a in legal_actions]
        return scores.index(max(scores))

    def stats(self) -> dict:
        return {
            "total_calls": self.total_calls,
            "total_sims": self.total_sims,
            "avg_sims_per_move": (
                self.total_sims / self.total_calls if self.total_calls else 0
            ),
        }


# ─────────────────────────────────────────────────────────────
# AlphaGo MCTS Agent
# ─────────────────────────────────────────────────────────────

class AlphaMCTSAgent(MCTSAgent):
    """
    MCTS Agent enhanced with a Neural Network (AlphaGo style).
    Uses PUCT for selection and Network Value for evaluation (no random rollout).
    """
    def __init__(self, model_path: Optional[str] = None, device: str = 'cpu', **kwargs):
        super().__init__(**kwargs)
        if not HAS_TORCH:
            raise ImportError("Torch is not installed or alphago_net.py is missing.")
        
        self.device = device
        self.encoder = GameEncoder()
        self.net = AlphaKoGNet(self.encoder.input_dim())
        
        if model_path:
            try:
                self.net.load(model_path)
                logger.info(f"Loaded AlphaKoGNet from {model_path}")
            except Exception as e:
                logger.warning(f"Could not load model from {model_path}: {e}")
        
        self.net.to(device)
        self.net.eval()

    def save_model(self, path: str):
        """Save the neural network weights to the specified path."""
        self.net.save(path)

    def _run_simulation(self, root: MCTSNode, game: Game, player_index: int):
        """
        AlphaGo style simulation:
        1. Select until leaf (using PUCT)
        2. Expand ALL children + Evaluate state using Network
        3. Backpropagate Network Value
        """
        node = root
        sim_game = copy.deepcopy(game)
        
        # 1. Selection
        while not node.is_leaf() and not node.is_terminal():
            node = node.best_child(self.c_explore, use_puct=True)
            sim_game = self._apply_action_safe(sim_game, node.action)
            
        # 2. Expansion + Evaluation
        if not node.is_terminal():
            # This expands the node fully and returns the network value
            value = self._expand_and_evaluate(node, sim_game)
        else:
            # Terminal state value
            value = evaluate_state(sim_game, player_index)
            # Adjust value if it was computed for a specific player perspective?
            # evaluate_state returns value for player_index, which is correct.
            pass

        # 3. Backpropagation
        # If value came from network, it is usually from the perspective of the player whose turn it is (sim_game.active_player_index).
        # We need to convert it to 'player_index' (root perspective) for backprop.
        
        if not node.is_terminal():
            # Network value is for current player in sim_game
            current_player = sim_game.active_player_index
            if current_player != player_index:
                value = -value
        
        self._backprop(node, value, player_index)

    def _expand_and_evaluate(self, node: MCTSNode, game: Game) -> float:
        """
        Expands all legal actions for the node and returns the state value.
        """
        legal_actions = game.get_legal_actions()
        if not legal_actions:
            node._terminal = True
            return 0.0 # Draw/Neutral if stuck?
            
        # Prepare input
        current_player = game.active_player_index
        state_tensor = self.encoder.encode_state(game, current_player).unsqueeze(0).to(self.device)
        
        # Network Inference
        with torch.no_grad():
            policy_logits, value = self.net(state_tensor)
            
        value = value.item() # Scalar value [-1, 1]
        policy_probs = F.softmax(policy_logits, dim=1).squeeze(0).cpu().numpy()
        
        # Map actions to probabilities
        # We only care about legal actions
        node.untried_actions = [] # We will expand all immediately
        
        for action in legal_actions:
            action_idx = self.encoder.encode_action(action, game, current_player)
            
            prior = 0.0
            if 0 <= action_idx < len(policy_probs):
                prior = float(policy_probs[action_idx])
            else:
                # Fallback for unmapped actions (should be rare/improved)
                prior = 1.0 / len(legal_actions) 
                
            child = MCTSNode(
                parent=node,
                action=action,
                player_index=current_player, # Player who makes this move
                legal_actions=[], # We don't know child's legal actions yet, but it's a leaf
                prior=prior
            )
            # Mark child as having untried actions? 
            # In standard MCTSNode, untried_actions are init from legal_actions.
            # But here, we create the child node without expanding it yet.
            # When we visit this child later, we will check if it has children. 
            # If not, we will expand it then.
            # So we need to make sure is_leaf() is True.
            # In our logic, is_leaf check is len(children) == 0.
            # But we just added children to 'node'. So 'node' is no longer leaf.
            # 'child' is leaf.
            # However, MCTSNode expects 'legal_actions' to init 'untried_actions'.
            # We don't want to compute legal actions for all children now (expensive).
            # So we pass empty list. But then child might look terminal?
            # MCTSNode.__init__ sets _terminal = len(legal_actions) == 0.
            # This is a problem. We shouldn't set _terminal=True just because we didn't compute actions.
            
            child._terminal = False # Assume not terminal until visited
            node.children.append(child)
            
        return value

# ─────────────────────────────────────────────────────────────
# Action Equality Helper
# ─────────────────────────────────────────────────────────────

def _actions_equal(a: Action, b: Action) -> bool:
    """Compare two actions by type and fields."""
    if type(a) is not type(b):
        return False
    if isinstance(a, PlayCardAction):
        return a.card_id == b.card_id and a.target_id == b.target_id
    elif isinstance(a, UnitAttackAction):
        return a.attacker_id == b.attacker_id and a.target_id == b.target_id
    elif isinstance(a, UnitDefendAction):
        return a.unit_id == b.unit_id
    elif isinstance(a, UnitAbilityAction):
        return a.unit_id == b.unit_id
    elif isinstance(a, EndPhaseAction):
        return a.player_index == b.player_index
    elif isinstance(a, ChooseTargetAction):
        return a.target_id == b.target_id
    elif isinstance(a, ChooseCardAction):
        return a.card_id == b.card_id
    elif isinstance(a, ChooseYesNoAction):
        return a.choice == b.choice
    elif isinstance(a, AttachRelicAction):
        return a.relic_id == b.relic_id and a.unit_id == b.unit_id
    return False


# ─────────────────────────────────────────────────────────────
# Benchmark Runner
# ─────────────────────────────────────────────────────────────

def benchmark(
    n_games: int = 30,
    simulations: int = 150,
    deck0_archetype: str = "SOLDIER_SURVIVE",
    deck1_archetype: str = "BEAST_AGGRO",
    verbose: bool = False,
) -> dict:
    """
    Benchmark the MCTS agent against the GreedyAgent.

    Args:
        n_games:        number of games to play
        simulations:    MCTS simulations per move
        deck0_archetype: archetype for MCTS (Player 0)
        deck1_archetype: archetype for Greedy (Player 1)

    Returns:
        dict with win rates, avg turns, avg sims/move
    """
    from deck_builder import get_decklist
    from ai_env import KOGEnvironment, GreedyAgent

    mcts  = MCTSAgent(simulations=simulations, verbose=False)
    greedy = GreedyAgent()

    wins_mcts   = 0
    wins_greedy = 0
    total_turns = 0
    total_steps = 0

    print(f"\n{'='*60}")
    print(f"  MCTS({simulations} sims) [{deck0_archetype}]")
    print(f"  vs Greedy          [{deck1_archetype}]")
    print(f"  {n_games} games")
    print(f"{'='*60}")

    for i in range(n_games):
        dl0 = get_decklist(deck0_archetype)
        dl1 = get_decklist(deck1_archetype)

        def d0(): return get_decklist(deck0_archetype).deck, get_decklist(deck0_archetype).reserve
        def d1(): return get_decklist(deck1_archetype).deck, get_decklist(deck1_archetype).reserve

        env = KOGEnvironment(deck0_fn=d0, deck1_fn=d1, max_turns=150)
        obs, info = env.reset()
        done = False
        steps = 0

        while not done:
            pi = env.game.active_player_index
            legal = env.legal_actions

            if pi == 0:
                idx = mcts.select_action(obs, legal, env.game, pi)
            else:
                idx = greedy.select_action(obs, legal, env.game, pi)

            obs, reward, terminated, truncated, info = env.step(idx)
            done = terminated or truncated
            steps += 1

        w = info["winner"]
        if w == 0:
            wins_mcts += 1
        elif w == 1:
            wins_greedy += 1

        total_turns += env.game.turn_number
        total_steps += steps

        if verbose or (i + 1) % 5 == 0:
            print(f"  Game {i+1:>3}/{n_games} | "
                  f"MCTS {wins_mcts} - {wins_greedy} Greedy | "
                  f"turn {env.game.turn_number}")

    stats = mcts.stats()
    result = {
        "n_games":          n_games,
        "wins_mcts":        wins_mcts,
        "wins_greedy":      wins_greedy,
        "win_rate_mcts":    wins_mcts / n_games,
        "win_rate_greedy":  wins_greedy / n_games,
        "avg_turns":        total_turns / n_games,
        "avg_steps":        total_steps / n_games,
        "avg_sims_per_move": stats["avg_sims_per_move"],
        "total_sims":       stats["total_sims"],
    }

    print(f"\n{'─'*60}")
    print(f"  MCTS win rate : {result['win_rate_mcts']:.1%} ({wins_mcts}/{n_games})")
    print(f"  Greedy win rate: {result['win_rate_greedy']:.1%} ({wins_greedy}/{n_games})")
    print(f"  Avg turns     : {result['avg_turns']:.1f}")
    print(f"  Avg sims/move : {result['avg_sims_per_move']:.0f}")
    print(f"  Total sims    : {result['total_sims']:,}")

    return result


if __name__ == "__main__":
    benchmark(n_games=20, simulations=150, verbose=True)
