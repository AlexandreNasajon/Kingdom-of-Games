"""
AlphaZero Training Script for Kingdom of Games
"""

import os
import time
import random
import pickle
import numpy as np
import torch
import torch.optim as optim
import torch.nn.functional as F
from collections import deque
from typing import List, Tuple
from concurrent.futures import ProcessPoolExecutor, as_completed

from game import Game, Player
from mcts_agent import AlphaMCTSAgent
from alphago_net import AlphaKoGNet, GameEncoder, ACTION_SPACE_SIZE
from deck_builder import DeckBuilder, DeckList, save_deck_to_file, generate_deck_name

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ITERATIONS = 5           # Total number of training loops; each loop self-plays then trains the network
EPISODES_PER_ITER = 5    # Number of MATCHES (Best of 7) per iteration
MCTS_SIMS = 50           # MCTS roll-outs executed for every move during self-play (higher = stronger but slower)
EPOCHS = 4               # How many times the network is shown the entire replay buffer each iteration
BATCH_SIZE = 32          # Number of (state, policy, value) tuples fed to the GPU/CPU at once during gradient descent
LEARNING_RATE = 0.001    # Adam optimizer step size; scales weight updates
TEMP_THRESHOLD = 10      # For the first N moves of each game the policy uses temperature=1 (exploration), then switches to temperature=0 (greedy)
WINDOW_SIZE = 2000       # Maximum examples kept in the sliding replay buffer; older examples are discarded FIFO
CHECKPOINT_DIR = "checkpoints"   # Folder where model snapshots are saved
MODEL_FILENAME = "best_model.pth"  # Name of the latest network weights file inside CHECKPOINT_DIR
LOG_DIR = "logs"
DEFAULT_TOTAL_MATCHES = None  # If provided via CLI, runs approximately this many matches total
DEFAULT_WORKERS = 1
MUT_MIN = 1
MUT_MAX = 3

def execute_episode(agent: AlphaMCTSAgent, game: Game, log_file=None) -> List[Tuple]:
    """
    Executes one episode (GAME) of self-play.
    Returns a list of training examples: (state_tensor, policy_target, value_target)
    """
    train_examples = []
    
    step = 0
    if log_file:
        log_file.write(f"--- New Game Started ---\n")
        log_file.write(f"P0: {game.players[0].name} | P1: {game.players[1].name}\n")

    while not game.is_over():
        step += 1
        player_index = game.active_player_index
        
        # Get MCTS probabilities
        # For first few moves, use temperature > 0 to explore
        temp = 1.0 if step < TEMP_THRESHOLD else 0.0
        
        # We need the state from the perspective of the current player
        # The agent.get_action_probs will compute MCTS from this state
        action_idx, action_probs, root = agent.get_action_probs(game, player_index, temp=temp)
        
        # Encode state for training input
        state_tensor = agent.encoder.encode_state(game, player_index)
        
        # Store example: (state, policy_probs, player_who_moved)
        # Map variable-length action_probs to fixed-size policy vector
        full_policy = [0.0] * ACTION_SPACE_SIZE
        current_legal_actions = game.get_legal_actions()
        
        for i, prob in enumerate(action_probs):
            if i < len(current_legal_actions):
                act = current_legal_actions[i]
                enc_idx = agent.encoder.encode_action(act, game, player_index)
                if 0 <= enc_idx < ACTION_SPACE_SIZE:
                    full_policy[enc_idx] = prob
                    
        # Normalize policy
        total_p = sum(full_policy)
        if total_p > 0:
            full_policy = [p / total_p for p in full_policy]
            
        train_examples.append([state_tensor, full_policy, player_index])
        
        # Apply action
        legal_actions = game.get_legal_actions()
        if not legal_actions or action_idx == -1:
            msg = f"  [Warning] No legal actions at step {step}. Ending episode."
            print(msg)
            if log_file: log_file.write(msg + "\n")
            break
            
        action = legal_actions[action_idx]
        
        if log_file:
            log_file.write(f"Turn {game.turn_number} [{game.phase.name}] Player {player_index}: {action}\n")
            
        game.apply_action(action)
        
        if step > 200: # Safety break for infinite loops
            if log_file: log_file.write("Game terminated due to step limit.\n")
            break

    # Game over
    winner = game.winner
    if log_file:
        log_file.write(f"Game Over. Winner: {winner}\n")
    
    # Assign values to examples
    # If winner == player_who_moved, value = +1, else -1
    # If draw (winner is None), value = 0
    final_examples = []
    for state_tensor, action_probs, player_index in train_examples:
        value = 0.0
        if winner is not None:
            if winner == player_index:
                value = 1.0
            else:
                value = -1.0
        
        final_examples.append((state_tensor, torch.tensor(action_probs, dtype=torch.float32), torch.tensor(value, dtype=torch.float32)))
        
    return final_examples

def evolve_deck(builder: DeckBuilder, deck, reserve, num_mutations=1):
    """
    Uses DeckBuilder.mutate_deck to modify the deck/reserve.
    Allows swapping with library (evolving).
    """
    d = list(deck)
    r = list(reserve)
    for _ in range(num_mutations):
        d, r = builder.mutate_deck(d, r)
    return d, r

def run_match(agent, builder, match_id):
    """
    Runs a Best-of-7 match between two decks.
    Returns collected examples from all games.
    """
    # Create initial random decks
    deck0_templates = builder.create_random_deck()
    res0_templates = builder.create_random_reserve(deck0_templates)
    
    deck1_templates = builder.create_random_deck()
    res1_templates = builder.create_random_reserve(deck1_templates)
    
    p0_wins = 0
    p1_wins = 0
    match_examples = []
    
    log_filename = os.path.join(LOG_DIR, f"match_{match_id}.txt")
    with open(log_filename, "w", encoding="utf-8") as f:
        f.write(f"Match {match_id} (Best of 7)\n")
        f.write("============================\n")
        f.write(f"Initial Deck P0: {[c.name for c in deck0_templates]}\n")
        f.write(f"Initial Deck P1: {[c.name for c in deck1_templates]}\n")
    
    for game_num in range(1, 8):
        if p0_wins >= 4 or p1_wins >= 4:
            break
            
        # Instantiate players for this game
        p0 = Player("P0", 0, deck0_templates, res0_templates)
        p1 = Player("P1", 1, deck1_templates, res1_templates)
        
        game = Game(p0, p1)
        game.start()
        
        with open(log_filename, "a", encoding="utf-8") as f:
            f.write(f"\n--- Game {game_num} ---\n")
            examples = execute_episode(agent, game, log_file=f)
            
        match_examples.extend(examples)
        
        if game.winner == 0:
            p0_wins += 1
        elif game.winner == 1:
            p1_wins += 1
            
        # Evolve Decks between games
        # Modify decks using library or reserve swap
        num_mutations = random.randint(MUT_MIN, MUT_MAX)
        deck0_templates, res0_templates = evolve_deck(builder, deck0_templates, res0_templates, num_mutations)
        deck1_templates, res1_templates = evolve_deck(builder, deck1_templates, res1_templates, num_mutations)
        
        with open(log_filename, "a", encoding="utf-8") as f:
             f.write(f"Deck Evolution P0 (x{num_mutations}): {[c.name for c in deck0_templates]}\n")

    winner = "P0" if p0_wins > p1_wins else "P1"
    os.makedirs("best decks", exist_ok=True)
    if p0_wins != p1_wins:
        w_idx = 0 if p0_wins > p1_wins else 1
        w = max(p0_wins, p1_wins)
        l = min(p0_wins, p1_wins)
        w_dl = DeckList(deck0_templates, res0_templates) if w_idx == 0 else DeckList(deck1_templates, res1_templates)
        arch = generate_deck_name(w_dl).replace(" ", "_")
        out_name = f"{match_id}_P{w_idx}_{w}-{l}_{arch}.json"
        out_path = os.path.join("best decks", out_name)
        save_deck_to_file(w_dl, out_path)
    print(f"Match {match_id} finished. Score: P0 {p0_wins} - {p1_wins} P1. Winner: {winner}")
    return match_examples, {"p0_wins": p0_wins, "p1_wins": p1_wins, "games": p0_wins + p1_wins}

def run_match_worker(args):
    match_id, model_path, mcts_sims, temp_threshold, mut_min, mut_max = args
    from mcts_agent import AlphaMCTSAgent
    builder = DeckBuilder()
    agent = AlphaMCTSAgent(model_path=model_path, device="cpu", simulations=mcts_sims)
    global TEMP_THRESHOLD, MUT_MIN, MUT_MAX
    TEMP_THRESHOLD = temp_threshold
    MUT_MIN = mut_min
    MUT_MAX = mut_max
    examples, stats = run_match(agent, builder, match_id)
    return examples, stats

def train(agent: AlphaMCTSAgent, examples: List[Tuple]):
    """
    Trains the neural network using the collected examples.
    """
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
            
            # Unzip batch
            states, policies, values = zip(*batch)
            
            states = torch.stack(states).to(agent.device)
            target_pis = torch.stack(policies).to(agent.device)
            target_vs = torch.stack(values).to(agent.device).unsqueeze(1)
            
            # Forward pass
            out_pi, out_v = agent.net(states)
            
            # Loss: (v - z)^2 - pi^T * log(p)
            # Value loss (MSE)
            loss_v = F.mse_loss(out_v, target_vs)
            
            # Policy loss (Cross Entropy)
            # out_pi are logits, so use log_softmax
            log_probs = F.log_softmax(out_pi, dim=1)
            loss_pi = -(target_pis * log_probs).sum(dim=1).mean()
            
            loss = loss_v + loss_pi
            
            # Backward pass
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            
            total_loss += loss.item()
            
        print(f"Epoch {epoch+1}/{EPOCHS} | Loss: {total_loss/max(1, batch_count):.4f}")

def main():
    import argparse
    global ITERATIONS, EPISODES_PER_ITER, MCTS_SIMS, EPOCHS, BATCH_SIZE, WINDOW_SIZE, LEARNING_RATE, TEMP_THRESHOLD, MUT_MIN, MUT_MAX
    parser = argparse.ArgumentParser(description="AlphaZero self-play + training")
    parser.add_argument("--iterations", type=int, default=ITERATIONS, help="Number of training iterations")
    parser.add_argument("--episodes-per-iter", type=int, default=EPISODES_PER_ITER, help="Matches (Best of 7) per iteration")
    parser.add_argument("--total-matches", type=int, default=DEFAULT_TOTAL_MATCHES, help="Total matches to run (overrides iterations/episodes)")
    parser.add_argument("--mcts-sims", type=int, default=MCTS_SIMS, help="MCTS simulations per move")
    parser.add_argument("--epochs", type=int, default=EPOCHS, help="Training epochs per iteration")
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE, help="Batch size")
    parser.add_argument("--window-size", type=int, default=WINDOW_SIZE, help="Replay buffer size")
    parser.add_argument("--learning-rate", type=float, default=LEARNING_RATE, help="Learning rate")
    parser.add_argument("--temp-threshold", type=int, default=TEMP_THRESHOLD, help="Moves using temp=1 for exploration before greedy")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="Parallel workers for self-play")
    parser.add_argument("--mut-min", type=int, default=MUT_MIN, help="Minimum mutations per game")
    parser.add_argument("--mut-max", type=int, default=MUT_MAX, help="Maximum mutations per game")
    args = parser.parse_args()

    # Override config with CLI
    ITERATIONS = args.iterations
    EPISODES_PER_ITER = args.episodes_per_iter
    MCTS_SIMS = args.mcts_sims
    EPOCHS = args.epochs
    BATCH_SIZE = args.batch_size
    WINDOW_SIZE = args.window_size
    LEARNING_RATE = args.learning_rate
    TEMP_THRESHOLD = args.temp_threshold
    MUT_MIN = args.mut_min
    MUT_MAX = args.mut_max

    if not os.path.exists(CHECKPOINT_DIR):
        os.makedirs(CHECKPOINT_DIR)
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR)
        
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")
    
    # Initialize Agent with new network
    agent = AlphaMCTSAgent(model_path=None, device=device, simulations=MCTS_SIMS)
    
    # Load existing model if available
    model_path = os.path.join(CHECKPOINT_DIR, MODEL_FILENAME)
    if os.path.exists(model_path):
        print(f"Loading existing model from {model_path}")
        agent.net.load(model_path)
    
    # Replay buffer
    train_examples_history = deque(maxlen=WINDOW_SIZE)
    
    total_matches_target = args.total_matches
    matches_completed = 0
    iter_index = 0

    while True:
        iter_index += 1
        # Check stop condition for total matches
        if total_matches_target is not None and matches_completed >= total_matches_target:
            break

        print(f"--- Iteration {iter_index} ---")
        
        # 1. Self-Play
        print("Self-playing...")
        iteration_examples = []
        builder = DeckBuilder()
        
        episodes_this_iter = EPISODES_PER_ITER
        if total_matches_target is not None:
            remaining = total_matches_target - matches_completed
            episodes_this_iter = min(episodes_this_iter, max(0, remaining))
        agg_stats = {"p0_wins": 0, "p1_wins": 0, "games": 0}
        if args.workers > 1 and episodes_this_iter > 0:
            model_path = os.path.join(CHECKPOINT_DIR, MODEL_FILENAME) if os.path.exists(os.path.join(CHECKPOINT_DIR, MODEL_FILENAME)) else None
            tasks = []
            with ProcessPoolExecutor(max_workers=args.workers) as ex:
                for eps in range(episodes_this_iter):
                    match_id = f"iter{iter_index}_match{eps+1}"
                    tasks.append(ex.submit(run_match_worker, (match_id, model_path, MCTS_SIMS, TEMP_THRESHOLD, MUT_MIN, MUT_MAX)))
                for fut in as_completed(tasks):
                    ex_examples, ex_stats = fut.result()
                    iteration_examples.extend(ex_examples)
                    agg_stats["p0_wins"] += ex_stats.get("p0_wins", 0)
                    agg_stats["p1_wins"] += ex_stats.get("p1_wins", 0)
                    agg_stats["games"] += ex_stats.get("games", 0)
                    matches_completed += 1
                    if total_matches_target is not None and matches_completed >= total_matches_target:
                        break
        else:
            for eps in range(episodes_this_iter):
                match_id = f"iter{iter_index}_match{eps+1}"
                ex_examples, ex_stats = run_match(agent, builder, match_id)
                iteration_examples.extend(ex_examples)
                agg_stats["p0_wins"] += ex_stats.get("p0_wins", 0)
                agg_stats["p1_wins"] += ex_stats.get("p1_wins", 0)
                agg_stats["games"] += ex_stats.get("games", 0)
                matches_completed += 1
                if total_matches_target is not None and matches_completed >= total_matches_target:
                    break
            
        train_examples_history.extend(iteration_examples)
        print(f"Collected {len(iteration_examples)} examples. Total history: {len(train_examples_history)}")
        print(f"Wins this iter: P0 {agg_stats['p0_wins']} - {agg_stats['p1_wins']} P1 | Games: {agg_stats['games']}")
        
        # 2. Training
        print("Training network...")
        if len(train_examples_history) > BATCH_SIZE:
            train(agent, list(train_examples_history))
            
            # 3. Save Model
            print(f"Saving model to {model_path}")
            agent.net.save(model_path)
        else:
            print("Not enough examples to train yet.")
        
        # Stop if fixed iteration count requested and no total_matches_target
        if total_matches_target is None and iter_index >= ITERATIONS:
            break
    
    print(f"Self-play complete. Matches played: {matches_completed if total_matches_target is not None else ITERATIONS * EPISODES_PER_ITER}")

if __name__ == "__main__":
    main()
