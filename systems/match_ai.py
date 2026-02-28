import random
from enums import Phase, TriggerType, PassiveEffect
from systems.ai_trainer import TrainedMatchAI, _load_weights, evaluate_state, mcts_search, _execute_action


class MatchAI:
    def __init__(self, engine, player_idx, difficulty="normal"):
        self.engine = engine
        self.idx = player_idx
        self.difficulty = difficulty
        self._trained = None

    def _get_trained(self):
        if self._trained is None:
            self._trained = TrainedMatchAI(self.engine, self.idx, self.difficulty)
        return self._trained

    def take_turn(self):
        e = self.engine
        if e.game_over:
            return

        trained = self._get_trained()

        if e.phase == Phase.DEVELOP:
            trained._play_develop()
            if not e.game_over and e.phase == Phase.DEVELOP:
                e.end_develop()

        if e.game_over:
            return

        if e.phase == Phase.ACTIVATE:
            trained._play_activate()
            if not e.game_over and e.phase == Phase.ACTIVATE:
                e.end_activate()

    def take_one_action(self):
        """Execute exactly one AI decision.

        Returns True when the AI's entire turn is finished (control passes to
        the opponent).  Returns False when the AI still has more actions to
        take this turn.
        """
        e = self.engine
        if e.game_over or e.active_player_idx != self.idx:
            return True

        trained = self._get_trained()

        if e.phase == Phase.DEVELOP:
            actions = e.get_legal_actions(self.idx)
            play_actions = [a for a in actions if a[0] == "play"]
            if not play_actions:
                if e.phase == Phase.DEVELOP:
                    e.end_develop()
                # Turn continues into ACTIVATE (or is over if game ended)
                return e.game_over or e.active_player_idx != self.idx

            if random.random() < trained.randomness:
                action = random.choice(play_actions)
            else:
                action = mcts_search(
                    e, self.idx, trained.weights,
                    iterations=trained.mcts_iterations,
                    time_limit_ms=trained.mcts_time_ms,
                )
                if action is None or action[0] != "play":
                    if e.phase == Phase.DEVELOP:
                        e.end_develop()
                    return e.game_over or e.active_player_idx != self.idx

            e.play_card(action[1])
            return e.game_over

        if e.phase == Phase.ACTIVATE:
            actions = e.get_legal_actions(self.idx)
            non_end = [a for a in actions if a[0] != "end_activate"]
            if not non_end:
                if e.phase == Phase.ACTIVATE:
                    e.end_activate()
                return True   # turn is over

            if random.random() < trained.randomness:
                action = random.choice(non_end)
            else:
                action = mcts_search(
                    e, self.idx, trained.weights,
                    iterations=trained.mcts_iterations // 2,
                    time_limit_ms=trained.mcts_time_ms // 2,
                )
                if action is None or action[0] == "end_activate":
                    if e.phase == Phase.ACTIVATE:
                        e.end_activate()
                    return True   # turn is over

            _execute_action(e, action)
            return e.game_over

        return True  # unexpected phase — consider turn done
