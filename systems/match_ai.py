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
