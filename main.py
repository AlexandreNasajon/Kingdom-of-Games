"""
Kingdom of Games: Cards & Coins
Main Demo Script

Demonstrates:
1. A verbose single game (Random vs Greedy)
2. A tournament (100 games) to validate the engine
3. How to plug in a custom neural network agent
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from ai_env import (
    KOGEnvironment, RandomAgent, GreedyAgent,
    run_game, run_tournament,
    observation_size
)
from sample_cards import ALL_CARDS, build_merchant_deck, build_demon_deck
from mcts_agent import MCTSAgent


# ─────────────────────────────────────────────
# Demo 1: Single Verbose Game
# ─────────────────────────────────────────────

def demo_single_game():
    print("=" * 60)
    print("KINGDOM OF GAMES — Single Game Demo")
    print("=" * 60)

    result = run_game(
        agent0=RandomAgent(seed=7),
        agent1=GreedyAgent(),
        verbose=True,
    )
    print()


# ─────────────────────────────────────────────
# Demo 2: Tournament
# ─────────────────────────────────────────────

def demo_tournament(n: int = 100):
    print("=" * 60)
    print(f"TOURNAMENT: Random vs Greedy ({n} games)")
    print("=" * 60)

    stats = run_tournament(n_games=n, verbose=False)
    print(f"Games played  : {stats['n_games']}")
    print(f"P0 wins (Rand): {stats['wins_p0_random']}")
    print(f"P1 wins (Grdy): {stats['wins_p1_greedy']}")
    print(f"Draws         : {stats['draws']}")
    print(f"Avg turns     : {stats['avg_turns']:.1f}")
    print(f"Greedy win %  : {stats['win_rate_greedy'] * 100:.1f}%")
    print()


# ─────────────────────────────────────────────
# Demo 3: Env Interface (for AI training)
# ─────────────────────────────────────────────

def demo_env_interface():
    print("=" * 60)
    print("ENVIRONMENT INTERFACE DEMO")
    print("=" * 60)

    env = KOGEnvironment()
    obs, info = env.reset()

    print(f"Observation shape : {obs.shape}")
    print(f"Observation size  : {observation_size()} features")
    print(f"Initial state     : {env.render()}")
    print(f"Legal actions ({info['n_legal_actions']}): ")
    for i, desc in enumerate(env.legal_action_descriptions()):
        print(f"  [{i}] {desc}")
    print()

    # Take 5 random steps
    agent = RandomAgent(seed=0)
    for step in range(5):
        action_idx = agent.select_action(obs, env.legal_actions)
        obs, reward, terminated, truncated, info = env.step(action_idx)
        desc = env.legal_action_descriptions()
        print(f"Step {step+1}: action={action_idx} reward={reward:.3f} "
              f"phase={info['phase']} LP={info['lp']}")
        if terminated or truncated:
            print("  Game ended!")
            break
    print()


# ─────────────────────────────────────────────
# Demo 4: Card Library
# ─────────────────────────────────────────────

def demo_mcts_game():
    print("=" * 60)
    print("MCTS AGENT DEMO (MCTS vs Greedy)")
    print("=" * 60)

    # MCTS Agent settings
    # simulations=50 is low for speed, but enough to show it works
    mcts = MCTSAgent(simulations=50, verbose=True)
    greedy = GreedyAgent()

    print("Player 0: MCTS Agent")
    print("Player 1: Greedy Agent")
    print()

    result = run_game(
        agent0=mcts,
        agent1=greedy,
        verbose=True,
    )
    
    winner_idx = result["winner"]
    winner = "MCTS" if winner_idx == 0 else "Greedy" if winner_idx == 1 else "Draw"
    print(f"\nWinner: {winner}")
    print()


def demo_card_library():
    print("=" * 60)
    print("CARD LIBRARY")
    print("=" * 60)

    print(f"Total cards defined: {len(ALL_CARDS)}\n")
    for name, template in sorted(ALL_CARDS.items()):
        cost_str = f"Cost:{template.cost}"
        if template.card_type.value == "unit":
            stats = f"ATK:{template.base_attack} DEF:{template.base_defense}"
        else:
            stats = ""
        passives = [p.value for p in template.passives]
        triggers = [e.trigger.value for e in template.effects]
        print(f"  {name:<25} {template.card_type.value:<8} {template.rarity.value:<10} "
              f"{cost_str} {stats}")
        if passives:
            print(f"    Passives: {', '.join(passives)}")
        if triggers:
            print(f"    Triggers: {', '.join(triggers)}")
    print()

    deck, reserve = build_merchant_deck()
    print(f"Merchant deck : {len(deck)} cards")
    print(f"Merchant rsrv : {len(reserve)} cards")
    deck, reserve = build_demon_deck()
    print(f"Demon deck    : {len(deck)} cards")
    print(f"Demon reserve : {len(reserve)} cards")
    print()


# ─────────────────────────────────────────────
# Demo 5: Custom Neural Agent Scaffold
# ─────────────────────────────────────────────

def demo_custom_agent_scaffold():
    """
    Shows how to plug in a neural network agent.
    The agent only needs to implement select_action().
    """
    print("=" * 60)
    print("CUSTOM AGENT SCAFFOLD")
    print("=" * 60)

    import numpy as np

    class NeuralNetAgent:
        """
        Scaffold for a neural network agent.
        Replace _forward() with your actual model.

        For legal action masking with e.g. PyTorch:
            logits = model(obs_tensor)
            logits[invalid_mask] = -1e9
            action = logits.argmax().item()
        """

        def __init__(self, obs_size: int, seed: int = 0):
            self.obs_size = obs_size
            np.random.seed(seed)
            # Placeholder: random linear weights
            self.W = np.random.randn(64, obs_size).astype(np.float32) * 0.01
            self.b = np.zeros(64, dtype=np.float32)

        def _forward(self, obs: np.ndarray) -> np.ndarray:
            """Returns a quality score for each legal action index."""
            hidden = np.tanh(self.W @ obs + self.b)
            # In practice: fully connected layers → softmax over legal actions
            return hidden

        def select_action(self, obs: np.ndarray, legal_actions: list) -> int:
            n = len(legal_actions)
            if n == 0:
                raise ValueError("No legal actions.")
            # Simple: score legal actions by random projection (replace with real net)
            hidden = self._forward(obs)
            scores = np.array([hidden[i % len(hidden)] for i in range(n)])
            return int(np.argmax(scores))

    obs_size = observation_size()
    agent = NeuralNetAgent(obs_size=obs_size)
    print(f"Agent observation input size: {obs_size}")

    env = KOGEnvironment()
    obs, info = env.reset()

    done = False
    steps = 0
    while not done and steps < 20:
        action_idx = agent.select_action(obs, env.legal_actions)
        obs, reward, terminated, truncated, info = env.step(action_idx)
        done = terminated or truncated
        steps += 1

    print(f"Ran {steps} steps with neural scaffold agent.")
    print(f"Final state: {env.render()}")
    print()


# ─────────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    # demo_card_library()
    # demo_env_interface()
    # demo_single_game()
    demo_mcts_game()
    # demo_tournament(n=50)
    # demo_custom_agent_scaffold()
    print("All demos complete.")
