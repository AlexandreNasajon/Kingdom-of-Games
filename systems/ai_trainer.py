import os
import json
import math
import copy
import random
import time
from collections import defaultdict
from typing import List, Dict, Optional, Tuple
from enums import Phase, TriggerType, PassiveEffect, CardType
from cards import CardTemplate, ALL_CARDS
from systems.match_engine import MatchEngine, PlayerState


WEIGHTS_PATH = os.path.join(os.path.dirname(__file__), "ai_weights.json")

DEFAULT_WEIGHTS = {
    "life_value": 1.0,
    "coin_value": 0.3,
    "hand_value": 0.4,
    "field_unit_value": 2.0,
    "field_atk_value": 0.6,
    "field_def_value": 0.4,
    "relic_value": 1.5,
    "deck_value": 0.05,
    "graveyard_penalty": -0.1,
    "defend_bonus": 0.3,
    "direct_threat_weight": 1.2,
    "removal_value": 0.8,
    "tempo_value": 0.5,
}


def _load_weights():
    if os.path.exists(WEIGHTS_PATH):
        try:
            with open(WEIGHTS_PATH, "r") as f:
                data = json.load(f)
            w = dict(DEFAULT_WEIGHTS)
            w.update(data.get("weights", {}))
            return w, data.get("games_played", 0), data.get("win_rate", 0.5)
        except Exception:
            pass
    return dict(DEFAULT_WEIGHTS), 0, 0.5


def _save_weights(weights, games_played, win_rate):
    data = {
        "weights": weights,
        "games_played": games_played,
        "win_rate": round(win_rate, 4),
    }
    try:
        with open(WEIGHTS_PATH, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def evaluate_state(engine: MatchEngine, player_idx: int, weights: Dict) -> float:
    p = engine.players[player_idx]
    opp = engine.players[1 - player_idx]

    if engine.game_over:
        if engine.winner == player_idx:
            return 10000.0
        elif engine.winner == 1 - player_idx:
            return -10000.0
        return 0.0

    score = 0.0
    score += (p.life_points - opp.life_points) * weights["life_value"]
    score += (p.coins - opp.coins) * weights["coin_value"]
    score += (len(p.hand) - len(opp.hand)) * weights["hand_value"]
    score += (len(p.field_units) - len(opp.field_units)) * weights["field_unit_value"]

    my_atk = sum(u.current_attack for u in p.field_units)
    opp_atk = sum(u.current_attack for u in opp.field_units)
    score += (my_atk - opp_atk) * weights["field_atk_value"]

    my_def = sum(u.defense for u in p.field_units)
    opp_def = sum(u.defense for u in opp.field_units)
    score += (my_def - opp_def) * weights["field_def_value"]

    score += (len(p.field_relics) - len(opp.field_relics)) * weights["relic_value"]
    score += (len(p.deck) - len(opp.deck)) * weights["deck_value"]
    score += (len(p.graveyard) - len(opp.graveyard)) * weights["graveyard_penalty"]

    my_defenders = sum(1 for u in p.field_units if u.is_defending)
    opp_threat = sum(u.current_attack for u in opp.field_units if u.can_attack())
    if opp_threat > 0 and my_defenders == 0:
        score -= opp_threat * weights["direct_threat_weight"]

    for u in p.field_units:
        if u.has_passive(PassiveEffect.FLY):
            score += weights["tempo_value"]
        if u.has_passive(PassiveEffect.TENACITY):
            score += weights["tempo_value"] * 0.5
        if u.has_passive(PassiveEffect.OVERRUN):
            score += weights["tempo_value"] * 0.7

    return score


def _snapshot_engine(engine: MatchEngine):
    return copy.deepcopy(engine)


def _execute_action(engine: MatchEngine, action: Tuple):
    act_type = action[0]
    if act_type == "play":
        engine.play_card(action[1])
    elif act_type == "end_develop":
        engine.end_develop()
    elif act_type == "attack":
        engine.declare_attack(action[1], action[2])
    elif act_type == "attack_direct":
        engine.declare_attack(action[1], None)
    elif act_type == "defend":
        engine.declare_defend(action[1])
    elif act_type == "ability":
        engine.use_ability(action[1])
    elif act_type == "end_activate":
        engine.end_activate()


class MCTSNode:
    __slots__ = ("parent", "action", "children", "visits", "value",
                 "untried_actions", "player_idx")

    def __init__(self, parent=None, action=None, player_idx=0):
        self.parent = parent
        self.action = action
        self.children: List['MCTSNode'] = []
        self.visits = 0
        self.value = 0.0
        self.untried_actions: List[Tuple] = []
        self.player_idx = player_idx

    def ucb1(self, exploration=1.41):
        if self.visits == 0:
            return float("inf")
        exploit = self.value / self.visits
        explore = exploration * math.sqrt(math.log(self.parent.visits) / self.visits)
        return exploit + explore

    def best_child(self, exploration=1.41):
        return max(self.children, key=lambda c: c.ucb1(exploration))

    def best_action_child(self):
        return max(self.children, key=lambda c: c.visits)

    @property
    def is_fully_expanded(self):
        return len(self.untried_actions) == 0

    @property
    def is_leaf(self):
        return len(self.children) == 0


def mcts_search(engine: MatchEngine, player_idx: int, weights: Dict,
                iterations: int = 200, time_limit_ms: int = 500) -> Optional[Tuple]:
    root = MCTSNode(player_idx=player_idx)
    root_actions = engine.get_legal_actions(player_idx)
    if not root_actions:
        return None
    if len(root_actions) == 1:
        return root_actions[0]

    root.untried_actions = list(root_actions)
    start_time = time.time()
    limit_s = time_limit_ms / 1000.0

    for _ in range(iterations):
        if time.time() - start_time > limit_s:
            break

        sim_engine = _snapshot_engine(engine)
        node = root

        while not node.is_leaf and node.is_fully_expanded:
            node = node.best_child()
            if node.action:
                _execute_action(sim_engine, node.action)

        if sim_engine.game_over:
            reward = 1.0 if sim_engine.winner == player_idx else -1.0
        elif node.untried_actions:
            action = node.untried_actions.pop(random.randrange(len(node.untried_actions)))
            _execute_action(sim_engine, action)
            child = MCTSNode(parent=node, action=action, player_idx=player_idx)
            new_actions = sim_engine.get_legal_actions(
                sim_engine.active_player_idx if not sim_engine.game_over else player_idx
            )
            child.untried_actions = list(new_actions)
            node.children.append(child)
            node = child
            reward = _rollout(sim_engine, player_idx, weights, max_steps=30)
        else:
            reward = evaluate_state(sim_engine, player_idx, weights) / 100.0
            reward = max(-1.0, min(1.0, reward))

        while node is not None:
            node.visits += 1
            node.value += reward
            node = node.parent

    if root.children:
        return root.best_action_child().action
    return root_actions[0] if root_actions else None


def _rollout(engine: MatchEngine, player_idx: int, weights: Dict, max_steps: int = 30) -> float:
    for _ in range(max_steps):
        if engine.game_over:
            break
        current = engine.active_player_idx
        actions = engine.get_legal_actions(current)
        if not actions:
            break

        end_actions = [a for a in actions if a[0] in ("end_develop", "end_activate")]
        play_actions = [a for a in actions if a[0] not in ("end_develop", "end_activate")]

        if play_actions and random.random() < 0.7:
            action = random.choice(play_actions)
        elif end_actions:
            action = random.choice(end_actions)
        else:
            action = random.choice(actions)

        _execute_action(engine, action)

    if engine.game_over:
        return 1.0 if engine.winner == player_idx else -1.0

    score = evaluate_state(engine, player_idx, weights)
    return max(-1.0, min(1.0, score / 100.0))


class TrainedMatchAI:
    def __init__(self, engine: MatchEngine, player_idx: int,
                 difficulty: str = "normal"):
        self.engine = engine
        self.idx = player_idx
        self.weights, self.games_played, self.win_rate = _load_weights()

        if difficulty == "easy":
            self.mcts_iterations = 50
            self.mcts_time_ms = 150
            self.randomness = 0.3
        elif difficulty == "hard":
            self.mcts_iterations = 400
            self.mcts_time_ms = 1000
            self.randomness = 0.05
        else:
            self.mcts_iterations = 200
            self.mcts_time_ms = 500
            self.randomness = 0.15

    def take_turn(self):
        e = self.engine
        if e.game_over:
            return

        if e.phase == Phase.DEVELOP:
            self._play_develop()
            if not e.game_over:
                e.end_develop()

        if e.game_over:
            return

        if e.phase == Phase.ACTIVATE:
            self._play_activate()
            if not e.game_over:
                e.end_activate()

    def _play_develop(self):
        for _ in range(20):
            if self.engine.game_over or self.engine.phase != Phase.DEVELOP:
                break
            actions = self.engine.get_legal_actions(self.idx)
            play_actions = [a for a in actions if a[0] == "play"]
            if not play_actions:
                break

            if random.random() < self.randomness:
                action = random.choice(play_actions)
            else:
                action = mcts_search(
                    self.engine, self.idx, self.weights,
                    iterations=self.mcts_iterations,
                    time_limit_ms=self.mcts_time_ms
                )
                if action is None or action[0] == "end_develop":
                    break

            if action[0] == "play":
                self.engine.play_card(action[1])
            else:
                break

    def _play_activate(self):
        for _ in range(30):
            if self.engine.game_over or self.engine.phase != Phase.ACTIVATE:
                break
            actions = self.engine.get_legal_actions(self.idx)
            non_end = [a for a in actions if a[0] != "end_activate"]
            if not non_end:
                break

            if random.random() < self.randomness:
                action = random.choice(non_end)
            else:
                action = mcts_search(
                    self.engine, self.idx, self.weights,
                    iterations=self.mcts_iterations // 2,
                    time_limit_ms=self.mcts_time_ms // 2
                )
                if action is None or action[0] == "end_activate":
                    break

            _execute_action(self.engine, action)


def _build_random_deck(min_size=20, max_size=20) -> List[CardTemplate]:
    units = [c for c in ALL_CARDS if c.card_type == CardType.UNIT and not c.is_token]
    supports = [c for c in ALL_CARDS if c.card_type == CardType.SUPPORT]
    relics = [c for c in ALL_CARDS if c.card_type == CardType.RELIC]

    size = random.randint(min_size, max_size)
    deck = []
    for _ in range(size):
        r = random.random()
        if r < 0.6 and units:
            deck.append(random.choice(units))
        elif r < 0.85 and supports:
            deck.append(random.choice(supports))
        elif relics:
            deck.append(random.choice(relics))
        elif units:
            deck.append(random.choice(units))
    return deck


def _play_training_game(weights_a: Dict, weights_b: Dict) -> Tuple[int, int]:
    engine = MatchEngine()
    deck_a = _build_random_deck()
    deck_b = _build_random_deck()
    engine.setup(deck_a, deck_b, "TrainerA", "TrainerB")

    for turn in range(200):
        if engine.game_over:
            break

        current = engine.active_player_idx
        w = weights_a if current == 0 else weights_b

        if engine.phase == Phase.COLLECT:
            engine.do_collect_phase()

        if engine.game_over:
            break

        if engine.phase == Phase.DEVELOP:
            for _ in range(20):
                if engine.game_over or engine.phase != Phase.DEVELOP:
                    break
                actions = engine.get_legal_actions(current)
                plays = [a for a in actions if a[0] == "play"]
                if not plays:
                    break
                action = mcts_search(engine, current, w,
                                     iterations=60, time_limit_ms=100)
                if action and action[0] == "play":
                    _execute_action(engine, action)
                else:
                    break
            if not engine.game_over and engine.phase == Phase.DEVELOP:
                engine.end_develop()

        if engine.game_over:
            break

        if engine.phase == Phase.ACTIVATE:
            for _ in range(30):
                if engine.game_over or engine.phase != Phase.ACTIVATE:
                    break
                actions = engine.get_legal_actions(current)
                non_end = [a for a in actions if a[0] != "end_activate"]
                if not non_end:
                    break
                action = mcts_search(engine, current, w,
                                     iterations=40, time_limit_ms=80)
                if action and action[0] != "end_activate":
                    _execute_action(engine, action)
                else:
                    break
            if not engine.game_over and engine.phase == Phase.ACTIVATE:
                engine.end_activate()

    winner = engine.winner if engine.game_over else -1
    return winner, engine.turn_number


def _mutate_weights(base: Dict, mutation_rate: float = 0.1) -> Dict:
    mutated = {}
    for k, v in base.items():
        delta = random.gauss(0, abs(v) * mutation_rate + 0.01)
        mutated[k] = v + delta
    return mutated


def train(num_games: int = 20, verbose: bool = True):
    weights, total_played, best_rate = _load_weights()
    if verbose:
        print(f"Starting training. {total_played} games played previously. Win rate: {best_rate:.2%}")
        print(f"Running {num_games} training games...")

    wins_current = 0
    wins_mutant = 0
    draws = 0
    winning_mutants: List[Dict] = []

    for i in range(num_games):
        mutant = _mutate_weights(weights)
        mutant_won = False
        if random.random() < 0.5:
            winner, turns = _play_training_game(weights, mutant)
            if winner == 0:
                wins_current += 1
            elif winner == 1:
                wins_mutant += 1
                mutant_won = True
            else:
                draws += 1
        else:
            winner, turns = _play_training_game(mutant, weights)
            if winner == 0:
                wins_mutant += 1
                mutant_won = True
            elif winner == 1:
                wins_current += 1
            else:
                draws += 1

        if mutant_won:
            winning_mutants.append(mutant)

        if verbose and (i + 1) % 5 == 0:
            total = wins_current + wins_mutant + draws
            cr = wins_current / total if total else 0
            print(f"  Game {i+1}/{num_games}: current={wins_current} mutant={wins_mutant} draws={draws} ({cr:.0%} current)")

    total_g = wins_current + wins_mutant + draws
    current_rate = wins_current / total_g if total_g else 0.5

    if winning_mutants and wins_mutant > wins_current:
        avg_mutant = {}
        for k in weights:
            avg_mutant[k] = sum(m[k] for m in winning_mutants) / len(winning_mutants)
        blend = len(winning_mutants) / total_g if total_g else 0.3
        blend = min(blend, 0.4)
        for k in weights:
            weights[k] = weights[k] * (1.0 - blend) + avg_mutant[k] * blend
        if verbose:
            print(f"Blended {len(winning_mutants)} winning mutants (blend={blend:.0%}) into weights.")

    new_total = total_played + num_games
    new_rate = (best_rate * total_played + current_rate * num_games) / new_total if new_total else 0.5
    _save_weights(weights, new_total, new_rate)

    if verbose:
        print(f"Training complete. Total games: {new_total}, Overall rate: {new_rate:.2%}")
        print(f"Weights saved to {WEIGHTS_PATH}")

    return weights, new_total, new_rate


if __name__ == "__main__":
    import sys
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    train(num_games=n, verbose=True)
