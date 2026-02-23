"""
Kingdom of Games: Cards & Coins
Training Loop com Tracker Completo

Demonstra como rodar um treino capturando TODOS os dados:
- Resultado de cada partida
- Cada ação tomada
- Evolução da IA ao longo do tempo
- Cartas mais usadas e eficazes
- Estratégias emergentes

Gera automaticamente:
    training_runs/<run_name>/
        config.json          ← configuração do run
        episodes.csv         ← resultado de cada partida
        actions.csv          ← cada ação de cada turno
        agent_snapshots.csv  ← evolução do agente
        card_usage.csv       ← estatísticas por carta
        final_report.json    ← relatório completo
"""

import sys
import os
import json
sys.path.insert(0, os.path.dirname(__file__))

from ai_env import KOGEnvironment, RandomAgent, GreedyAgent
from sample_cards import build_merchant_deck, build_demon_deck
from tracker import TrainingTracker, TrackedKOGEnvironment


# ─────────────────────────────────────────────
# Training Loop
# ─────────────────────────────────────────────

def train(
    n_episodes: int = 500,
    run_name: str = "demo_run",
    snapshot_every: int = 50,
    verbose: bool = False,
):
    """
    Loop de treinamento principal.
    Aqui você substituiria os agentes por redes neurais reais.
    """

    # Inicializa tracker
    tracker = TrainingTracker(run_name=run_name, output_dir="./training_runs")

    # Inicializa ambiente com tracker integrado
    env = TrackedKOGEnvironment(
        tracker=tracker,
        deck0_fn=build_merchant_deck,
        deck1_fn=build_demon_deck,
    )

    # Agentes (substitua por PPO/DQN aqui)
    agent0 = RandomAgent(seed=42)   # P0 → Merchant (Random)
    agent1 = GreedyAgent()          # P1 → Demon (Greedy)

    total_steps = 0
    total_wins_p0 = 0

    print(f"\n{'='*60}")
    print(f"  Iniciando treino: {n_episodes} episódios")
    print(f"  P0: RandomAgent (Merchant deck)")
    print(f"  P1: GreedyAgent (Demon deck)")
    print(f"{'='*60}\n")

    for episode in range(1, n_episodes + 1):
        obs, info = env.reset(episode=episode)
        done = False
        ep_steps = 0

        while not done:
            acting_pi = env.game.active_player_index
            agent = agent0 if acting_pi == 0 else agent1

            # Seleciona ação
            if isinstance(agent, GreedyAgent):
                action_idx = agent.select_action(
                    obs, env.legal_actions, env.game, acting_pi
                )
            else:
                action_idx = agent.select_action(obs, env.legal_actions)

            obs, reward, terminated, truncated, info = env.step(action_idx)
            done = terminated or truncated
            ep_steps += 1
            total_steps += 1

        # Contabiliza vitória
        if info["winner"] == 0:
            total_wins_p0 += 1

        # Snapshot do agente a cada N episódios
        if episode % snapshot_every == 0:
            tracker.snapshot_agent(
                episode=episode,
                total_steps=total_steps,
                # Aqui você passaria métricas reais do PPO/DQN:
                exploration_rate=max(0.05, 1.0 - episode / n_episodes),
                policy_entropy=0.5 * (1 - episode / n_episodes),  # simulado
                value_loss=0.1 / (1 + episode / 100),              # simulado
                policy_loss=0.05 / (1 + episode / 200),            # simulado
            )

        if verbose and episode % 10 == 0:
            wr = total_wins_p0 / episode
            print(f"  Ep {episode:>5} | WinRate P0: {wr:.1%} | Steps: {total_steps}")

    # Fecha e salva tudo
    tracker.close()
    return tracker


# ─────────────────────────────────────────────
# Report Viewer
# ─────────────────────────────────────────────

def print_report(report: dict):
    """Imprime um sumário do relatório final."""
    print(f"\n{'='*60}")
    print(f"  RELATÓRIO FINAL — {report['run_name']}")
    print(f"{'='*60}")
    print(f"  Total de partidas : {report['total_episodes']}")
    print(f"  Vitórias P0       : {report['wins_p0']} ({report['win_rate_p0']:.1%})")
    print(f"  Vitórias P1       : {report['wins_p1']}")
    print(f"  Duração média     : {report['avg_turns']:.1f} turnos / {report['avg_steps']:.0f} ações")

    print(f"\n  📊 Estratégias P0:")
    for strat, count in sorted(report['strategies_distribution'].items(), key=lambda x: -x[1]):
        print(f"    {strat:<15} {count:>5} episódios")

    print(f"\n  🃏 Top 5 cartas por win rate:")
    for item in report['top_cards_by_win_rate'][:5]:
        print(f"    {item['card']:<25} {item['win_rate']:.1%}")

    print(f"\n  🃏 Top 5 cartas mais jogadas:")
    for item in report['top_cards_by_usage'][:5]:
        print(f"    {item['card']:<25} {item['times_played']:>5}x  "
              f"(win rate: {item['win_rate']:.1%})")

    print(f"\n  📈 Evolução da win rate:")
    for snap in report['agent_evolution']:
        bar_len = int(snap['win_rate'] * 30)
        bar = "█" * bar_len + "░" * (30 - bar_len)
        print(f"    Ep {snap['episode']:>5} | {bar} {snap['win_rate']:.1%}")


# ─────────────────────────────────────────────
# Análise dos Arquivos Gerados
# ─────────────────────────────────────────────

def show_file_structure(run_dir: str):
    """Mostra os arquivos gerados e tamanhos."""
    print(f"\n  📁 Arquivos gerados em: {run_dir}")
    for fname in os.listdir(run_dir):
        path = os.path.join(run_dir, fname)
        size = os.path.getsize(path)
        # Conta linhas em CSVs
        if fname.endswith(".csv"):
            with open(path) as f:
                lines = sum(1 for _ in f) - 1  # -1 para header
            print(f"    {fname:<30} {size:>8} bytes  ({lines:>6} registros)")
        else:
            print(f"    {fname:<30} {size:>8} bytes")


# ─────────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    # Roda 300 episódios de treino
    tracker = train(
        n_episodes=300,
        run_name="random_vs_greedy",
        snapshot_every=50,
        verbose=True,
    )

    # Lê e imprime o relatório final
    run_dir = tracker.run_dir
    report_path = os.path.join(run_dir, "final_report.json")
    with open(report_path) as f:
        report = json.load(f)

    print_report(report)
    show_file_structure(run_dir)

    print(f"\n  💡 Para analisar com pandas:")
    print(f"     import pandas as pd")
    print(f"     episodes = pd.read_csv('{run_dir}/episodes.csv')")
    print(f"     actions  = pd.read_csv('{run_dir}/actions.csv')")
    print(f"     cards    = pd.read_csv('{run_dir}/card_usage.csv')")
    print(f"     snaps    = pd.read_csv('{run_dir}/agent_snapshots.csv')")
