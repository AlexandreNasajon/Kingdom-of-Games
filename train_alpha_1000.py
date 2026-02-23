
import os
import time
import logging
import random
import pickle
from typing import List, Tuple
from collections import deque
import numpy as np
import torch
import torch.optim as optim
import torch.nn.functional as F

from game import Game, Player
from mcts_agent import AlphaMCTSAgent, MCTSAgent
from heuristic_agent import HeuristicAgent
from alphago_net import AlphaKoGNet, GameEncoder, ACTION_SPACE_SIZE
from deck_builder import DeckBuilder, DeckList, save_deck_to_file, generate_deck_name
from train_alphazero import execute_episode, evolve_deck, MUT_MIN, MUT_MAX

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Training Parameters for ~1000 games
# 20 iterations * 10 matches * ~5 games/match = ~1000 games
ITERATIONS = 20           # Total iterations
EPISODES_PER_ITER = 10    # Matches per iteration (Best of 7)
MCTS_SIMS = 25            # Simulations per move (kept low for speed)
EPOCHS = 2                # Training epochs per iteration
BATCH_SIZE = 32
LEARNING_RATE = 0.001
TEMP_THRESHOLD = 10       # Temperature threshold for exploration
WINDOW_SIZE = 5000        # Replay buffer size
CHECKPOINT_DIR = "checkpoints"
MODEL_FILENAME = "best_model_1000.pth"
LOG_DIR = "logs_1000"

# Evaluation Parameters
EVAL_MATCHES = 5          # Matches against HeuristicAgent per iteration
EVAL_MCTS_SIMS = 10       # Faster sims for evaluation

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def evaluate_vs_greedy(agent: AlphaMCTSAgent, builder: DeckBuilder, n_matches=EVAL_MATCHES):
    """
    Runs n_matches (Best of 7) against HeuristicAgent.
    Returns win rate of AlphaAgent.
    """
    logger.info(f"Evaluating against HeuristicAgent for {n_matches} matches...")
    greedy = HeuristicAgent(aggressive=True)
    
    alpha_wins = 0
    total_games = 0
    
    for match_idx in range(n_matches):
        # Create random decks
        deck0 = builder.create_random_deck()
        res0 = builder.create_random_reserve(deck0)
        deck1 = builder.create_random_deck()
        res1 = builder.create_random_reserve(deck1)
        
        p0_wins = 0
        p1_wins = 0
        
        # Best of 7
        for game_idx in range(7):
            if p0_wins >= 4 or p1_wins >= 4:
                break
                
            # Alpha is P0, Greedy is P1
            p0 = Player("Alpha", 0, deck0, res0)
            p1 = Player("Greedy", 1, deck1, res1)
            game = Game(p0, p1)
            game.start()
            
            step = 0
            while not game.is_over():
                step += 1
                if step > 200: break # Safety
                
                legal = game.get_legal_actions()
                if not legal: break
                
                pid = game.active_player_index
                if pid == 0:
                    # Alpha (uses MCTS with temp=0 for eval - strictly greedy w.r.t policy)
                    # Note: get_action_probs handles the search
                    # Temporarily reduce sims for eval speed
                    original_sims = agent.simulations
                    agent.simulations = EVAL_MCTS_SIMS
                    action_idx, _, _ = agent.get_action_probs(game, pid, temp=0)
                    agent.simulations = original_sims
                    
                    if action_idx == -1: break
                    action = legal[action_idx]
                else:
                    # Greedy
                    action_idx = greedy.select_action(game, pid, legal)
                    action = legal[action_idx]
                    
                try:
                    game.apply_action(action)
                except Exception as e:
                    logger.error(f"Error applying action: {e}")
                    break
            
            if game.winner == 0:
                p0_wins += 1
                alpha_wins += 1
            elif game.winner == 1:
                p1_wins += 1
            
            total_games += 1
            
            # Evolve decks
            num_mutations = random.randint(MUT_MIN, MUT_MAX)
            deck0, res0 = evolve_deck(builder, deck0, res0, num_mutations)
            deck1, res1 = evolve_deck(builder, deck1, res1, num_mutations)
            
    win_rate = alpha_wins / total_games if total_games > 0 else 0
    logger.info(f"Evaluation: Alpha won {alpha_wins}/{total_games} games ({win_rate:.2%})")
    return win_rate

def my_train(agent, examples):
    optimizer = optim.Adam(agent.net.parameters(), lr=LEARNING_RATE)
    agent.net.train()
    
    for epoch in range(EPOCHS):
        random.shuffle(examples)
        batch_count = int(len(examples) / BATCH_SIZE)
        total_loss = 0.0
        
        for i in range(batch_count):
            start = i * BATCH_SIZE
            end = start + BATCH_SIZE
            batch = examples[start:end]
            
            states, policies, values = zip(*batch)
            states = torch.stack(states).to(agent.device)
            target_pis = torch.stack(policies).to(agent.device)
            target_vs = torch.stack(values).to(agent.device).unsqueeze(1)
            
            out_pi, out_v = agent.net(states)
            loss_v = F.mse_loss(out_v, target_vs)
            log_probs = F.log_softmax(out_pi, dim=1)
            loss_pi = -(target_pis * log_probs).sum(dim=1).mean()
            loss = loss_v + loss_pi
            
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total_loss += loss.item()
            
        logger.info(f"    Epoch {epoch+1}/{EPOCHS} Loss: {total_loss/max(1, batch_count):.4f}")
    
    agent.net.eval()

def run_training_loop():
    ensure_dir(CHECKPOINT_DIR)
    ensure_dir(LOG_DIR)
    
    builder = DeckBuilder()
    
    # Initialize Agent
    model_path = os.path.join(CHECKPOINT_DIR, MODEL_FILENAME)
    if os.path.exists(model_path):
        logger.info(f"Loading existing model from {model_path}")
        agent = AlphaMCTSAgent(model_path=model_path, simulations=MCTS_SIMS)
    else:
        logger.info("Initializing new AlphaMCTSAgent")
        agent = AlphaMCTSAgent(simulations=MCTS_SIMS)
        # Save initial model
        agent.net.save(model_path)
        
    replay_buffer = deque(maxlen=WINDOW_SIZE)
    
    for iteration in range(1, ITERATIONS + 1):
        logger.info(f"=== Iteration {iteration}/{ITERATIONS} ===")
        
        # Self-Play
        iter_examples = []
        for match_idx in range(EPISODES_PER_ITER):
            if match_idx % 2 == 0:
                logger.info(f"  Self-Play Match {match_idx+1}/{EPISODES_PER_ITER}")
            
            # Setup Match
            deck0 = builder.create_random_deck()
            res0 = builder.create_random_reserve(deck0)
            deck1 = builder.create_random_deck()
            res1 = builder.create_random_reserve(deck1)
            
            p0_wins = 0
            p1_wins = 0
            
            match_log_file = os.path.join(LOG_DIR, f"iter{iteration}_match{match_idx}.txt")
            with open(match_log_file, "w", encoding="utf-8") as f:
                f.write(f"Iteration {iteration} Match {match_idx}\n")
            
            for game_idx in range(7):
                if p0_wins >= 4 or p1_wins >= 4: break
                
                p0 = Player("P0", 0, deck0, res0)
                p1 = Player("P1", 1, deck1, res1)
                game = Game(p0, p1)
                game.start()
                
                # Execute Episode
                with open(match_log_file, "a", encoding="utf-8") as f:
                    examples = execute_episode(agent, game, log_file=f)
                
                winner = game.winner
                if winner == 0: p0_wins += 1
                elif winner == 1: p1_wins += 1
                
                # Assign value
                for state, policy, player in examples:
                    value = 0
                    if winner is not None:
                        value = 1 if winner == player else -1
                    iter_examples.append((state, torch.tensor(policy), torch.tensor(value, dtype=torch.float32)))
                
                # Evolve
                num_mutations = random.randint(MUT_MIN, MUT_MAX)
                deck0, res0 = evolve_deck(builder, deck0, res0, num_mutations)
                deck1, res1 = evolve_deck(builder, deck1, res1, num_mutations)
        
        # Update Replay Buffer
        replay_buffer.extend(iter_examples)
        logger.info(f"  Collected {len(iter_examples)} examples. Buffer size: {len(replay_buffer)}")
        
        # Training
        if len(replay_buffer) >= BATCH_SIZE:
            logger.info("  Training Network...")
            my_train(agent, list(replay_buffer))
            
            # Save Checkpoint
            agent.net.save(model_path)
            logger.info(f"  Saved checkpoint to {model_path}")
            
        # Evaluation
        win_rate = evaluate_vs_greedy(agent, builder)
        
        # Log Win Rate to a file
        with open(os.path.join(LOG_DIR, "win_rates.txt"), "a") as f:
            f.write(f"Iter {iteration}: {win_rate:.4f}\n")

import argparse

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train AlphaGo agent for 1000+ games.")
    parser.add_argument("--iterations", type=int, default=ITERATIONS, help="Number of iterations (default: 20)")
    parser.add_argument("--episodes", type=int, default=EPISODES_PER_ITER, help="Episodes per iteration (default: 10)")
    args = parser.parse_args()
    
    ITERATIONS = args.iterations
    EPISODES_PER_ITER = args.episodes
    
    run_training_loop()
