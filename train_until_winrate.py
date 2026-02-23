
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
from cards import ALL_CARDS
import meta_decks

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Training Parameters
TARGET_WIN_RATE = 0.52      # Stop when win rate >= 52%
EPISODES_PER_ITER = 10      # Matches per iteration (Best of 7)
MCTS_SIMS = 25              # Simulations per move
EVAL_MATCHES = 10           # Evaluation matches vs Greedy
BATCH_SIZE = 32
LEARNING_RATE = 0.001
REPLAY_BUFFER_SIZE = 5000
WINDOW_SIZE = 5000 # Keep 5000 recent examples

# Preserved for compatibility
EPOCHS = 2
TEMP_THRESHOLD = 10
CHECKPOINT_DIR = "checkpoints"
MODEL_FILENAME = "best_model_winrate.pth"
LOG_DIR = "logs_winrate"
EVAL_MCTS_SIMS = 10

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

class TrainingSession:
    def __init__(self, agent_net):
        self.net = agent_net
        # Initialize with a random meta deck and reserve
        self.current_deck, self.current_reserve = self._get_random_meta_deck_and_reserve()
        self.best_win_rate = 0.0
        
    def _get_random_meta_deck_and_reserve(self):
        deck, reserve = meta_decks.get_meta_deck_and_reserve()
        logger.info(f"Selected Meta Deck with {len(deck)} cards and {len(reserve)} reserve cards.")
        return deck, reserve

    def update_deck(self, win_rate):
        # Instead of evolving, just pick a new random meta deck periodically
        self.current_deck, self.current_reserve = self._get_random_meta_deck_and_reserve()
        logger.info(f"Switched to new Meta Deck")

def evaluate_match(alpha_agent, greedy_agent, deck_alpha, res_alpha, deck_greedy, res_greedy):
    # Setup Players
    p0 = Player("Alpha", 0, deck_alpha, res_alpha)
    p1 = Player("Greedy", 1, deck_greedy, res_greedy)
    game = Game(p0, p1)
    game.start()
    
    step = 0
    while not game.is_over():
        step += 1
        if step > 500: # Safety break
            break
            
        pid = game.active_player_index
        legal = game.get_legal_actions()
        if not legal: break
        
        if pid == 0:
            # Alpha (Player 0)
            # Use temp=0 for deterministic best move during evaluation
            action_idx, _, _ = alpha_agent.get_action_probs(game, pid, temp=0)
        else:
            # Greedy (Player 1)
            action_idx = greedy_agent.select_action(game, pid, legal)
            
        if action_idx == -1: break
        action = legal[action_idx]
        
        try:
            game.apply_action(action)
        except Exception as e:
            logger.error(f"Error applying action: {e}")
            break
            
    return game.winner

def evaluate_vs_greedy(agent: AlphaMCTSAgent, builder: DeckBuilder, n_matches=EVAL_MATCHES):
    """
    Evaluates the current AlphaMCTSAgent against the Greedy HeuristicAgent.
    Uses MIRROR MATCHES (same deck for both) to test pure skill.
    """
    logger.info(f"Evaluating AlphaMCTSAgent vs Greedy Agent ({n_matches} matches) - MIRROR MATCHES...")
    
    alpha_wins = 0
    total_games = 0
    greedy_agent = HeuristicAgent(aggressive=True)
    
    for match_idx in range(n_matches):
        # Pick ONE random meta deck for this match (Mirror Match)
        deck_mirror, res_mirror = meta_decks.get_meta_deck_and_reserve()
        
        # Play one game (Alpha is P0)
        winner = evaluate_match(agent, greedy_agent, 
                              list(deck_mirror), list(res_mirror), 
                              list(deck_mirror), list(res_mirror))
        
        if winner == 0:
            alpha_wins += 1
        
        total_games += 1
        
        # Swap sides (Alpha is Player 1)
        # Use a NEW random meta deck for the next pair
        deck_mirror, res_mirror = meta_decks.get_meta_deck_and_reserve()
        
        # Note: evaluate_match assumes Alpha is P0. 
        # To swap, we pass greedy as P0 agent and alpha as P1? 
        # But evaluate_match hardcodes "if pid == 0: Alpha".
        # We need to swap the logic or just run another game where Alpha is P1.
        
        # Let's write a flexible evaluate_match or just duplicate logic for P1 case?
        # Actually, simpler to just run evaluate_match again but handle the P1 win check manually?
        # No, evaluate_match logic is coupled to P0=Alpha.
        # Let's make evaluate_match generic? No, keep it simple.
        
        # Just run another game where Alpha is P1.
        # We need a evaluate_match_swapped?
        
        # Setup Players for Swapped Game
        p0 = Player("Greedy", 0, list(deck_mirror), list(res_mirror))
        p1 = Player("Alpha", 1, list(deck_mirror), list(res_mirror))
        game = Game(p0, p1)
        game.start()
        
        step = 0
        while not game.is_over():
            step += 1
            if step > 500: break
            pid = game.active_player_index
            legal = game.get_legal_actions()
            if not legal: break
            
            if pid == 1: # Alpha is P1
                action_idx, _, _ = agent.get_action_probs(game, pid, temp=0)
            else: # Greedy is P0
                action_idx = greedy_agent.select_action(game, pid, legal)
                
            if action_idx == -1: break
            action = legal[action_idx]
            try:
                game.apply_action(action)
            except Exception:
                break
        
        if game.winner == 1:
            alpha_wins += 1
            
        total_games += 1
            
    win_rate = alpha_wins / total_games if total_games > 0 else 0
    logger.info(f"Evaluation Results: {alpha_wins}/{total_games} wins ({win_rate:.2%})")
    
    return win_rate

def self_play_collection(agent: AlphaMCTSAgent, builder: DeckBuilder, session: TrainingSession):
    """
    Collects training examples via self-play using the current meta deck.
    Uses MIRROR MATCHES (same deck for both) so agent learns to play the deck against itself.
    """
    examples = []
    
    for _ in range(EPISODES_PER_ITER):
        # Use the session's current meta deck for BOTH players
        deck0 = list(session.current_deck) # Copy list references
        res0 = list(session.current_reserve)
        
        # Mirror match
        deck1 = list(session.current_deck)
        res1 = list(session.current_reserve)
        
        # Create Game
        p0 = Player("P0", 0, deck0, res0)
        p1 = Player("P1", 1, deck1, res1)
        game = Game(p0, p1)
        game.start()
        
        # Execute Episode (handles self-play)
        episode_examples = execute_episode(agent, game)
        examples.extend(episode_examples)
        
    return examples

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
    session = TrainingSession(agent.net)
    
    iteration = 0
    while True:
        iteration += 1
        logger.info(f"=== Iteration {iteration} (Target WR: {TARGET_WIN_RATE:.0%}) ===")
        
        # 1. Self-Play (Data Collection)
        logger.info("Starting Self-Play...")
        new_examples = self_play_collection(agent, builder, session)
        
        # Update Replay Buffer
        replay_buffer.extend(new_examples)
        logger.info(f"Replay Buffer Size: {len(replay_buffer)}")
        
        # 2. Training
        if len(replay_buffer) >= BATCH_SIZE:
            logger.info("Training Neural Network...")
            my_train(agent, list(replay_buffer))
            
            # Save latest checkpoint
            agent.save_model("checkpoints/latest_model.pth")
        else:
            logger.info("Not enough data to train yet.")
            
        # 3. Evaluation
        win_rate = evaluate_vs_greedy(agent, builder, n_matches=EVAL_MATCHES)
        
        # 4. Update Strategy (Deck)
        session.update_deck(win_rate)
        
        if win_rate >= TARGET_WIN_RATE:
            logger.info(f"SUCCESS! Target win rate reached: {win_rate:.2%} >= {TARGET_WIN_RATE:.2%}")
            break

if __name__ == "__main__":
    run_training_loop()
