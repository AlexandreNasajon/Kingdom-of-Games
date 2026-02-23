"""
Kingdom of Games: Cards & Coins
Training Data Tracker

Captura TUDO durante o treinamento:
- Resultado de cada partida
- Cada ação tomada por turno
- Cartas jogadas, estratégias usadas
- Evolução do agente ao longo do tempo
- Métricas de combate e economia

Salva em JSON (legível) + CSV (para análise com pandas/Excel).
"""

from __future__ import annotations

import json
import csv
import os
import time
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any
from collections import defaultdict

from enums import CardType, CardSubtype, Phase, ActionType
from actions import (
    PlayCardAction, UnitAttackAction, UnitDefendAction,
    UnitAbilityAction, EndPhaseAction
)


# ─────────────────────────────────────────────
# Data Structures
# ─────────────────────────────────────────────

@dataclass
class TurnSnapshot:
    """Estado completo de um turno."""
    turn_number: int
    active_player: int
    phase: str
    lp_p0: int
    lp_p1: int
    coins_p0: int
    coins_p1: int
    hand_size_p0: int
    hand_size_p1: int
    deck_size_p0: int
    deck_size_p1: int
    units_p0: int
    units_p1: int
    graveyard_p0: int
    graveyard_p1: int


@dataclass
class ActionRecord:
    """Registro de uma ação tomada."""
    game_id: str
    episode: int
    turn: int
    phase: str
    player: int
    action_type: str
    card_name: Optional[str] = None
    card_type: Optional[str] = None
    card_subtype: Optional[str] = None
    card_cost: Optional[int] = None
    target: Optional[str] = None
    coins_before: int = 0
    lp_before_self: int = 0
    lp_before_opp: int = 0
    reward: float = 0.0


@dataclass
class CardUsageRecord:
    """Frequência e contexto de uso de cada carta."""
    card_name: str
    times_played: int = 0
    times_in_winning_game: int = 0
    times_in_losing_game: int = 0
    total_coins_spent: int = 0
    times_attacked: int = 0
    times_defended: int = 0
    times_ability_used: int = 0
    times_destroyed: int = 0
    times_destroyed_enemy: int = 0
    avg_turn_played: float = 0.0
    turn_played_sum: int = 0


@dataclass
class EpisodeRecord:
    """Resultado completo de uma partida."""
    game_id: str
    episode: int
    timestamp: str
    winner: Optional[int]
    loser: Optional[int]
    reason: str  # "life_points" ou "deck_out"
    total_turns: int
    total_steps: int
    truncated: bool

    # Métricas finais
    final_lp_p0: int
    final_lp_p1: int
    lp_advantage_winner: int

    # Economia
    total_coins_p0: int
    total_coins_p1: int
    cards_played_p0: int
    cards_played_p1: int

    # Combate
    attacks_p0: int
    attacks_p1: int
    units_destroyed_p0: int
    units_destroyed_p1: int
    direct_damage_p0: int
    direct_damage_p1: int

    # Cartas mais jogadas
    top_cards_p0: List[str] = field(default_factory=list)
    top_cards_p1: List[str] = field(default_factory=list)

    # Estratégia predominante (heurística)
    strategy_p0: str = "unknown"
    strategy_p1: str = "unknown"

    # Métricas de agente (se disponível)
    agent_loss: Optional[float] = None
    agent_entropy: Optional[float] = None
    agent_value_estimate: Optional[float] = None


@dataclass
class AgentSnapshot:
    """Snapshot do agente em um ponto do treino."""
    episode: int
    timestamp: str
    win_rate_last_100: float
    avg_turns_last_100: float
    avg_reward_last_100: float
    total_games: int
    total_steps: int
    exploration_rate: float = 0.0   # epsilon para DQN
    policy_entropy: float = 0.0     # para PPO
    value_loss: float = 0.0
    policy_loss: float = 0.0


# ─────────────────────────────────────────────
# Main Tracker
# ─────────────────────────────────────────────

class TrainingTracker:
    """
    Captura e persiste todos os dados de treinamento.

    Uso:
        tracker = TrainingTracker(run_name="ppo_v1", output_dir="./runs")
        tracker.start_episode(episode=1)

        # durante o jogo:
        tracker.record_action(...)
        tracker.record_event(game, event)

        # ao fim da partida:
        tracker.end_episode(game, winner=0)

        # a cada N episódios:
        tracker.snapshot_agent(episode, win_rate=0.65, ...)

        tracker.close()
    """

    def __init__(self, run_name: str = "run", output_dir: str = "./training_runs"):
        self.run_name = run_name
        self.output_dir = output_dir
        self.run_dir = os.path.join(output_dir, f"{run_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        os.makedirs(self.run_dir, exist_ok=True)

        self.run_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Buffers em memória
        self.episodes: List[EpisodeRecord] = []
        self.agent_snapshots: List[AgentSnapshot] = []
        self.card_usage: Dict[str, CardUsageRecord] = {}

        # Estado do episódio atual
        self._current_episode: int = 0
        self._current_game_id: str = ""
        self._episode_actions: List[ActionRecord] = []
        self._episode_start_time: float = 0.0
        self._episode_stats: Dict[str, Any] = {}

        # Janela deslizante para win rate
        self._results_window: List[int] = []  # 1=win, 0=loss
        self._rewards_window: List[float] = []
        self._turns_window: List[int] = []
        self._window_size: int = 100

        # CSV writers
        self._init_csv_files()

        # Salva config do run
        self._save_run_config()

        print(f"[Tracker] Run iniciado: {self.run_dir}")

    # ── Inicialização ──────────────────────────

    def _init_csv_files(self):
        """Abre os arquivos CSV para escrita incremental."""
        self._episodes_csv = open(os.path.join(self.run_dir, "episodes.csv"), "w", newline="")
        self._actions_csv = open(os.path.join(self.run_dir, "actions.csv"), "w", newline="")
        self._snapshots_csv = open(os.path.join(self.run_dir, "agent_snapshots.csv"), "w", newline="")

        ep_fields = [
            "episode", "game_id", "timestamp", "winner", "loser", "reason",
            "total_turns", "total_steps", "truncated",
            "final_lp_p0", "final_lp_p1", "lp_advantage_winner",
            "total_coins_p0", "total_coins_p1",
            "cards_played_p0", "cards_played_p1",
            "attacks_p0", "attacks_p1",
            "units_destroyed_p0", "units_destroyed_p1",
            "direct_damage_p0", "direct_damage_p1",
            "strategy_p0", "strategy_p1",
            "agent_loss", "agent_entropy",
        ]
        act_fields = [
            "episode", "game_id", "turn", "phase", "player", "action_type",
            "card_name", "card_type", "card_subtype", "card_cost",
            "target", "coins_before", "lp_before_self", "lp_before_opp", "reward"
        ]
        snap_fields = [
            "episode", "timestamp", "win_rate_last_100", "avg_turns_last_100",
            "avg_reward_last_100", "total_games", "total_steps",
            "exploration_rate", "policy_entropy", "value_loss", "policy_loss"
        ]

        self._ep_writer = csv.DictWriter(self._episodes_csv, fieldnames=ep_fields)
        self._act_writer = csv.DictWriter(self._actions_csv, fieldnames=act_fields)
        self._snap_writer = csv.DictWriter(self._snapshots_csv, fieldnames=snap_fields)

        self._ep_writer.writeheader()
        self._act_writer.writeheader()
        self._snap_writer.writeheader()

    def _save_run_config(self):
        config = {
            "run_name": self.run_name,
            "run_id": self.run_id,
            "started_at": datetime.now().isoformat(),
            "output_dir": self.run_dir,
        }
        with open(os.path.join(self.run_dir, "config.json"), "w") as f:
            json.dump(config, f, indent=2)

    # ── Episode Lifecycle ──────────────────────

    def start_episode(self, episode: int):
        """Chame no início de cada partida."""
        self._current_episode = episode
        self._current_game_id = f"game_{episode:06d}"
        self._episode_actions = []
        self._episode_start_time = time.time()
        self._episode_stats = {
            "coins_p0": 0, "coins_p1": 0,
            "cards_played_p0": 0, "cards_played_p1": 0,
            "attacks_p0": 0, "attacks_p1": 0,
            "units_destroyed_p0": 0, "units_destroyed_p1": 0,
            "direct_damage_p0": 0, "direct_damage_p1": 0,
            "cards_by_player": {0: defaultdict(int), 1: defaultdict(int)},
        }

    def end_episode(self, game, winner: Optional[int],
                    total_steps: int, truncated: bool = False,
                    agent_loss: float = None, agent_entropy: float = None):
        """
        Chame ao fim de cada partida.
        game: instância de Game após o fim.
        """
        from game import Game
        assert isinstance(game, Game)

        ep = self._current_episode
        stats = self._episode_stats
        p0, p1 = game.players[0], game.players[1]

        # Determina razão da vitória
        reason = "truncated"
        for ev in reversed(game.event_log):
            if ev.event_type == "GAME_OVER":
                reason = ev.data.get("reason", "unknown")
                break

        # Top cartas jogadas
        top0 = sorted(stats["cards_by_player"][0].items(), key=lambda x: -x[1])[:5]
        top1 = sorted(stats["cards_by_player"][1].items(), key=lambda x: -x[1])[:5]

        # Detecta estratégia predominante (heurística simples)
        strategy_p0 = self._detect_strategy(stats["cards_by_player"][0])
        strategy_p1 = self._detect_strategy(stats["cards_by_player"][1])

        record = EpisodeRecord(
            game_id=self._current_game_id,
            episode=ep,
            timestamp=datetime.now().isoformat(),
            winner=winner,
            loser=1 - winner if winner is not None else None,
            reason=reason,
            total_turns=game.turn_number,
            total_steps=total_steps,
            truncated=truncated,
            final_lp_p0=p0.life_points,
            final_lp_p1=p1.life_points,
            lp_advantage_winner=(
                p0.life_points - p1.life_points if winner == 0
                else p1.life_points - p0.life_points
                if winner == 1 else 0
            ),
            total_coins_p0=stats["coins_p0"],
            total_coins_p1=stats["coins_p1"],
            cards_played_p0=stats["cards_played_p0"],
            cards_played_p1=stats["cards_played_p1"],
            attacks_p0=stats["attacks_p0"],
            attacks_p1=stats["attacks_p1"],
            units_destroyed_p0=stats["units_destroyed_p0"],
            units_destroyed_p1=stats["units_destroyed_p1"],
            direct_damage_p0=stats["direct_damage_p0"],
            direct_damage_p1=stats["direct_damage_p1"],
            top_cards_p0=[c[0] for c in top0],
            top_cards_p1=[c[0] for c in top1],
            strategy_p0=strategy_p0,
            strategy_p1=strategy_p1,
            agent_loss=agent_loss,
            agent_entropy=agent_entropy,
        )
        self.episodes.append(record)

        # Atualiza janela deslizante
        self._results_window.append(1 if winner == 0 else 0)
        self._turns_window.append(game.turn_number)
        if len(self._results_window) > self._window_size:
            self._results_window.pop(0)
            self._turns_window.pop(0)

        # Atualiza uso de cartas
        self._update_card_usage(stats["cards_by_player"], winner)

        # Escreve no CSV
        row = asdict(record)
        row["top_cards_p0"] = "|".join(record.top_cards_p0)
        row["top_cards_p1"] = "|".join(record.top_cards_p1)
        self._ep_writer.writerow({k: row.get(k) for k in self._ep_writer.fieldnames})
        self._episodes_csv.flush()

        # Escreve ações do episódio
        for act in self._episode_actions:
            self._act_writer.writerow(asdict(act))
        self._actions_csv.flush()

        return record

    # ── Action Recording ───────────────────────

    def record_action(self, action, game, reward: float = 0.0):
        """
        Registra cada ação tomada.
        action: instância de Action
        game: estado APÓS a ação
        """
        player_idx = action.player_index
        player = game.players[player_idx]
        stats = self._episode_stats

        card_name = card_type = card_subtype = card_cost = target = None

        if isinstance(action, PlayCardAction):
            # Busca a carta (já saiu da mão, está no campo ou graveyard)
            result = None
            for zone_cards in [player.field_units, player.field_relics, player.graveyard]:
                for c in zone_cards:
                    if c.id == action.card_id:
                        result = c
                        break
            if result:
                card_name = result.name
                card_type = result.card_type.value
                card_subtype = result.subtype.value
                card_cost = result.cost
                stats[f"cards_played_p{player_idx}"] += 1
                stats[f"coins_p{player_idx}"] += result.cost
                stats["cards_by_player"][player_idx][result.name] += 1

        elif isinstance(action, UnitAttackAction):
            stats[f"attacks_p{player_idx}"] += 1
            target = action.target_id
            if target == "opponent":
                # Calcula dano direto aproximado
                attacker_result = None
                for c in player.field_units:
                    if c.id == action.attacker_id:
                        attacker_result = c
                        break
                if attacker_result:
                    stats[f"direct_damage_p{player_idx}"] += attacker_result.attack

        elif isinstance(action, UnitDefendAction):
            pass

        act_record = ActionRecord(
            game_id=self._current_game_id,
            episode=self._current_episode,
            turn=game.turn_number,
            phase=game.phase.value,
            player=player_idx,
            action_type=type(action).__name__,
            card_name=card_name,
            card_type=card_type,
            card_subtype=card_subtype,
            card_cost=card_cost,
            target=str(target) if target else None,
            coins_before=player.coins,
            lp_before_self=player.life_points,
            lp_before_opp=game.players[1 - player_idx].life_points,
            reward=reward,
        )
        self._episode_actions.append(act_record)

    def record_game_event(self, event_type: str, data: dict):
        """Registra eventos do jogo (destruição, dano, etc.)."""
        stats = self._episode_stats
        if event_type == "UNIT_DESTROYED":
            player_name = data.get("player", "")
            # Inferir qual jogador perdeu a unidade
            # (simplificado — checar pelo nome)

        elif event_type == "DIRECT_ATTACK":
            pass  # Já capturado em record_action

    # ── Agent Snapshots ────────────────────────

    def snapshot_agent(self, episode: int, total_steps: int,
                        exploration_rate: float = 0.0,
                        policy_entropy: float = 0.0,
                        value_loss: float = 0.0,
                        policy_loss: float = 0.0):
        """
        Chame a cada N episódios para registrar a evolução do agente.
        """
        win_rate = (sum(self._results_window) / len(self._results_window)
                    if self._results_window else 0.0)
        avg_turns = (sum(self._turns_window) / len(self._turns_window)
                     if self._turns_window else 0.0)
        avg_reward = (sum(self._rewards_window) / len(self._rewards_window)
                      if self._rewards_window else 0.0)

        snap = AgentSnapshot(
            episode=episode,
            timestamp=datetime.now().isoformat(),
            win_rate_last_100=round(win_rate, 4),
            avg_turns_last_100=round(avg_turns, 2),
            avg_reward_last_100=round(avg_reward, 4),
            total_games=len(self.episodes),
            total_steps=total_steps,
            exploration_rate=exploration_rate,
            policy_entropy=policy_entropy,
            value_loss=value_loss,
            policy_loss=policy_loss,
        )
        self.agent_snapshots.append(snap)
        self._snap_writer.writerow(asdict(snap))
        self._snapshots_csv.flush()

        print(f"[Ep {episode:>6}] WinRate={win_rate:.1%} | "
              f"AvgTurns={avg_turns:.1f} | "
              f"VLoss={value_loss:.4f} | "
              f"Entropy={policy_entropy:.4f}")
        return snap

    # ── Card Usage ─────────────────────────────

    def _update_card_usage(self, cards_by_player: dict, winner: Optional[int]):
        for player_idx, card_counts in cards_by_player.items():
            for card_name, count in card_counts.items():
                if card_name not in self.card_usage:
                    self.card_usage[card_name] = CardUsageRecord(card_name=card_name)
                cu = self.card_usage[card_name]
                cu.times_played += count
                if winner == player_idx:
                    cu.times_in_winning_game += 1
                elif winner is not None:
                    cu.times_in_losing_game += 1

    def _detect_strategy(self, card_counts: dict) -> str:
        """Heurística para classificar a estratégia predominante."""
        if not card_counts:
            return "unknown"

        subtype_scores = defaultdict(int)
        for card_name, count in card_counts.items():
            from sample_cards import ALL_CARDS
            if card_name in ALL_CARDS:
                subtype = ALL_CARDS[card_name].subtype.value
                subtype_scores[subtype] += count

        if not subtype_scores:
            return "unknown"

        dominant = max(subtype_scores, key=subtype_scores.get)
        strategies = {
            "merchant": "economy",
            "bird": "tempo_draw",
            "beast": "aggro",
            "soldier": "control",
            "demon": "sacrifice",
        }
        return strategies.get(dominant, "hybrid")

    # ── Reports ────────────────────────────────

    def save_final_report(self):
        """Salva relatório final em JSON com todos os dados agregados."""
        if not self.episodes:
            return

        wins_p0 = sum(1 for e in self.episodes if e.winner == 0)
        wins_p1 = sum(1 for e in self.episodes if e.winner == 1)
        total = len(self.episodes)

        # Top cartas por win rate
        card_win_rates = {}
        for name, cu in self.card_usage.items():
            total_games = cu.times_in_winning_game + cu.times_in_losing_game
            if total_games > 0:
                card_win_rates[name] = cu.times_in_winning_game / total_games

        top_cards_by_winrate = sorted(
            card_win_rates.items(), key=lambda x: -x[1]
        )[:10]

        top_cards_by_usage = sorted(
            self.card_usage.items(), key=lambda x: -x[1].times_played
        )[:10]

        # Evolução da win rate ao longo do treino
        win_rate_evolution = []
        window = []
        for ep in self.episodes:
            window.append(1 if ep.winner == 0 else 0)
            if len(window) > self._window_size:
                window.pop(0)
            if ep.episode % 100 == 0:
                win_rate_evolution.append({
                    "episode": ep.episode,
                    "win_rate": sum(window) / len(window),
                })

        # Estratégias mais usadas
        strategy_counts = defaultdict(int)
        for ep in self.episodes:
            strategy_counts[ep.strategy_p0] += 1

        report = {
            "run_id": self.run_id,
            "run_name": self.run_name,
            "total_episodes": total,
            "wins_p0": wins_p0,
            "wins_p1": wins_p1,
            "win_rate_p0": wins_p0 / total if total else 0,
            "avg_turns": sum(e.total_turns for e in self.episodes) / total,
            "avg_steps": sum(e.total_steps for e in self.episodes) / total,

            "top_cards_by_win_rate": [
                {"card": name, "win_rate": round(rate, 3)}
                for name, rate in top_cards_by_winrate
            ],
            "top_cards_by_usage": [
                {
                    "card": name,
                    "times_played": cu.times_played,
                    "win_rate": round(
                        cu.times_in_winning_game /
                        max(cu.times_in_winning_game + cu.times_in_losing_game, 1), 3
                    )
                }
                for name, cu in top_cards_by_usage
            ],

            "strategies_distribution": dict(strategy_counts),
            "win_rate_evolution": win_rate_evolution,

            "agent_evolution": [
                {
                    "episode": s.episode,
                    "win_rate": s.win_rate_last_100,
                    "avg_turns": s.avg_turns_last_100,
                    "policy_entropy": s.policy_entropy,
                    "value_loss": s.value_loss,
                }
                for s in self.agent_snapshots
            ],

            "all_card_stats": {
                name: asdict(cu)
                for name, cu in self.card_usage.items()
            }
        }

        path = os.path.join(self.run_dir, "final_report.json")
        with open(path, "w") as f:
            json.dump(report, f, indent=2)

        # Salva card usage em CSV separado
        self._save_card_usage_csv()

        print(f"\n[Tracker] Relatório salvo em: {path}")
        print(f"  Total de episódios : {total}")
        print(f"  Win rate P0        : {wins_p0 / total:.1%}")
        print(f"  Duração média      : {report['avg_turns']:.1f} turnos")
        print(f"\n  Top 5 cartas por win rate:")
        for item in top_cards_by_winrate[:5]:
            print(f"    {item[0]:<25} {item[1]:.1%}")

        return report

    def _save_card_usage_csv(self):
        path = os.path.join(self.run_dir, "card_usage.csv")
        with open(path, "w", newline="") as f:
            fields = list(asdict(CardUsageRecord("x")).keys())
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for cu in sorted(self.card_usage.values(),
                             key=lambda x: -x.times_played):
                writer.writerow(asdict(cu))

    def close(self):
        """Fecha arquivos e salva relatório final."""
        self.save_final_report()
        self._episodes_csv.close()
        self._actions_csv.close()
        self._snapshots_csv.close()
        print(f"[Tracker] Arquivos fechados. Dados em: {self.run_dir}")


# ─────────────────────────────────────────────
# Tracked Environment (wrapper)
# ─────────────────────────────────────────────

class TrackedKOGEnvironment:
    """
    Wrapper do KOGEnvironment que integra o TrainingTracker automaticamente.

    Uso:
        env = TrackedKOGEnvironment(tracker=tracker)
        obs, info = env.reset(episode=1)
        obs, reward, done, truncated, info = env.step(action_idx)
    """

    def __init__(self, tracker: TrainingTracker, deck0_fn=None, deck1_fn=None,
                 observer_player: int = 0, max_turns: int = 200):
        from ai_env import KOGEnvironment
        self.env = KOGEnvironment(deck0_fn=deck0_fn, deck1_fn=deck1_fn,
                                   max_turns=max_turns)
        self.tracker = tracker
        self.observer_player = observer_player
        self._episode = 0
        self._steps = 0
        self._last_action = None

    @property
    def game(self):
        return self.env.game

    @property
    def legal_actions(self):
        return self.env.legal_actions

    def reset(self, episode: int = None, seed: int = None):
        if episode is not None:
            self._episode = episode
        else:
            self._episode += 1
        self._steps = 0
        self.tracker.start_episode(self._episode)
        obs, info = self.env.reset(seed=seed)
        return obs, info

    def step(self, action_idx: int):
        action = self.env.legal_actions[action_idx]
        obs, reward, terminated, truncated, info = self.env.step(action_idx)
        self._steps += 1

        # Registra a ação
        self.tracker.record_action(action, self.env.game, reward=reward)

        if terminated or truncated:
            self.tracker.end_episode(
                game=self.env.game,
                winner=info["winner"],
                total_steps=self._steps,
                truncated=truncated,
            )

        return obs, reward, terminated, truncated, info

    def legal_action_descriptions(self):
        return self.env.legal_action_descriptions()

    def render(self):
        return self.env.render()
