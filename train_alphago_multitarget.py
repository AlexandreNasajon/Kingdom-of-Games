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
TARGET_WIN_RATE = 0.55      # Stop when win rate >= 55% against EACH opponent
EPISODES_PER_ITER = 10      # Matches per iteration (Self-Play)
MCTS_SIMS = 25              # Simulations per move
EVAL_MATCHES = 20           # Evaluation matches vs EACH opponent (10 as P0, 10 as P1)
BATCH_SIZE = 32
LEARNING_RATE = 0.001
REPLAY_BUFFER_SIZE = 5000
WINDOW_SIZE = 5000 
EPOCHS = 2
CHECKPOINT_DIR = "checkpoints"
MODEL_FILENAME = "best_model_multitarget.pth"
LOG_DIR = "logs_multitarget"

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

ensure_dir(LOG_DIR)

# Configure logging to output to both console and file
log_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)

# Console Handler
console_handler = logging.StreamHandler()
console_handler.setFormatter(log_formatter)
root_logger.addHandler(console_handler)

# File Handler
file_handler = logging.FileHandler(os.path.join(LOG_DIR, "training.log"), mode='a', encoding='utf-8')
file_handler.setFormatter(log_formatter)
root_logger.addHandler(file_handler)

logger = logging.getLogger(__name__)

class RandomOpponent:
    """A simple random agent wrapper matching the interface."""
    def select_action(self, game: Game, player_index: int, legal_actions: List) -> int:
        return random.randrange(len(legal_actions))

class TrainingSession:
    def __init__(self, agent_net):
        self.net = agent_net
        self.current_deck, self.current_reserve = self._get_random_meta_deck_and_reserve()
        
    def _get_random_meta_deck_and_reserve(self):
        deck, reserve = meta_decks.get_meta_deck_and_reserve()
        logger.info(f"Selected Meta Deck with {len(deck)} cards and {len(reserve)} reserve cards.")
        return deck, reserve

    def update_deck(self):
        self.current_deck, self.current_reserve = self._get_random_meta_deck_and_reserve()
        logger.info(f"Switched to new Meta Deck")

def evaluate_match(alpha_agent, opponent_agent, deck_alpha, res_alpha, deck_opp, res_opp, alpha_p_index):
    # Setup Players
    if alpha_p_index == 0:
        p0 = Player("Alpha", 0, deck_alpha, res_alpha)
        p1 = Player("Opponent", 1, deck_opp, res_opp)
    else:
        p0 = Player("Opponent", 0, deck_opp, res_opp)
        p1 = Player("Alpha", 1, deck_alpha, res_alpha)
        
    game = Game(p0, p1)
    game.start()
    
    step = 0
    while not game.is_over():
        step += 1
        if step > 500: break
            
        pid = game.active_player_index
        legal = game.get_legal_actions()
        if not legal: break
        
        if pid == alpha_p_index:
            # Alpha Agent
            action_idx, _, _ = alpha_agent.get_action_probs(game, pid, temp=0)
        else:
            # Opponent Agent
            action_idx = opponent_agent.select_action(game, pid, legal)
            
        if action_idx == -1: break
        action = legal[action_idx]
        
        try:
            game.apply_action(action)
        except Exception as e:
            logger.error(f"Error applying action: {e}")
            break
            
    return game.winner

def evaluate_vs_opponents(agent: AlphaMCTSAgent, n_matches=EVAL_MATCHES):
    """
    Evaluates AlphaMCTSAgent against a list of opponents using MIRROR MATCHES.
    Returns True if win rate >= TARGET_WIN_RATE against ALL opponents.
    """
    opponents = [
        ("Random", RandomOpponent()),
        ("Heuristic_Aggro", HeuristicAgent(aggressive=True)),
        ("Heuristic_Control", HeuristicAgent(aggressive=False))
    ]
    
    logger.info(f"Evaluating AlphaMCTSAgent vs {len(opponents)} opponents ({n_matches} matches each)...")
    
    all_passed = True
    results = {}
    
    for opp_name, opp_agent in opponents:
        alpha_wins = 0
        total_games = 0
        
        # We play n_matches total: half as P0, half as P1
        games_as_p0 = n_matches // 2
        games_as_p1 = n_matches - games_as_p0
        
        # Part 1: Alpha is P0
        for _ in range(games_as_p0):
            deck, res = meta_decks.get_meta_deck_and_reserve()
            winner = evaluate_match(agent, opp_agent, 
                                  list(deck), list(res), 
                                  list(deck), list(res), 
                                  alpha_p_index=0)
            if winner == 0: alpha_wins += 1
            total_games += 1
            
        # Part 2: Alpha is P1
        for _ in range(games_as_p1):
            deck, res = meta_decks.get_meta_deck_and_reserve()
            winner = evaluate_match(agent, opp_agent, 
                                  list(deck), list(res), 
                                  list(deck), list(res), 
                                  alpha_p_index=1)
            if winner == 1: alpha_wins += 1
            total_games += 1
            
        win_rate = alpha_wins / total_games if total_games > 0 else 0
        results[opp_name] = win_rate
        logger.info(f"  vs {opp_name}: {alpha_wins}/{total_games} wins ({win_rate:.2%})")
        
        if win_rate < TARGET_WIN_RATE:
            all_passed = False
            
    return all_passed, results

def self_play_collection(agent: AlphaMCTSAgent, session: TrainingSession):
    """
    Collects training examples via self-play using the current meta deck.
    Uses MIRROR MATCHES.
    """
    examples = []
    
    for _ in range(EPISODES_PER_ITER):
        deck = list(session.current_deck)
        res = list(session.current_reserve)
        
        p0 = Player("P0", 0, list(deck), list(res))
        p1 = Player("P1", 1, list(deck), list(res))
        game = Game(p0, p1)
        game.start()
        
        episode_examples = execute_episode(agent, game)
        examples.extend(episode_examples)
        
    return examples

def train_network(agent, examples):
    logger.info(f"Starting training with {len(examples)} examples")
    
    # Initialize optimizer if not present (persists momentum across iterations)
    if not hasattr(agent, 'optimizer'):
        logger.info("Initializing new optimizer")
        agent.optimizer = optim.Adam(agent.net.parameters(), lr=LEARNING_RATE)
    
    agent.net.train()
    
    try:
        for epoch in range(EPOCHS):
            logger.info(f"  Epoch {epoch+1}/{EPOCHS}")
            random.shuffle(examples)
            batch_count = int(len(examples) / BATCH_SIZE)
            total_loss = 0.0
            
            for i in range(batch_count):
                start = i * BATCH_SIZE
                end = start + BATCH_SIZE
                batch = examples[start:end]
                
                try:
                    states, policies, values = zip(*batch)
                    states = torch.stack(states).to(agent.device)
                    target_pis = torch.stack(policies).to(agent.device)
                    target_vs = torch.stack(values).to(agent.device).unsqueeze(1)
                    
                    out_pi, out_v = agent.net(states)
                    loss_v = F.mse_loss(out_v, target_vs)
                    log_probs = F.log_softmax(out_pi, dim=1)
                    loss_pi = -(target_pis * log_probs).sum(dim=1).mean()
                    loss = loss_v + loss_pi
                    
                    agent.optimizer.zero_grad()
                    loss.backward()
                    agent.optimizer.step()
                    total_loss += loss.item()
                except Exception as e:
                    logger.error(f"Error in batch {i}: {e}")
                    raise
                
            avg_loss = total_loss / max(1, batch_count)
            logger.info(f"    Epoch {epoch+1} Loss: {avg_loss:.4f}")
        
        agent.net.eval()
        logger.info("Training complete")
        
    except Exception as e:
        logger.exception("Fatal error during train_network:")
        raise

def run_training_loop():
    ensure_dir(CHECKPOINT_DIR)
    ensure_dir(LOG_DIR)
    
    # Initialize Agent
    model_path = os.path.join(CHECKPOINT_DIR, MODEL_FILENAME)
    if os.path.exists(model_path):
        logger.info(f"Loading existing model from {model_path}")
        agent = AlphaMCTSAgent(model_path=model_path, simulations=MCTS_SIMS)
    else:
        logger.info("Initializing new AlphaMCTSAgent")
        agent = AlphaMCTSAgent(simulations=MCTS_SIMS)
        agent.net.save(model_path)
        
    replay_buffer = deque(maxlen=WINDOW_SIZE)
    session = TrainingSession(agent.net)
    
    iteration = 0
    try:
        while True:
            iteration += 1
            logger.info(f"=== Iteration {iteration} (Target WR: {TARGET_WIN_RATE:.0%}) ===")
            
            # 1. Self-Play
            logger.info("Starting Self-Play...")
            new_examples = self_play_collection(agent, session)
            replay_buffer.extend(new_examples)
            logger.info(f"Replay Buffer Size: {len(replay_buffer)}")
            
            # 2. Training
            if len(replay_buffer) >= BATCH_SIZE:
                logger.info("Training Neural Network...")
                train_network(agent, list(replay_buffer))
                agent.save_model(model_path) # Save best/current model
            else:
                logger.info("Not enough data to train yet.")
                
            # 3. Evaluation
            passed, results = evaluate_vs_opponents(agent, n_matches=EVAL_MATCHES)
            
            # 4. Update Strategy
            session.update_deck()
            
            if passed:
                logger.info(f"SUCCESS! Target win rate reached against ALL opponents!")
                logger.info(f"Final Results: {results}")
                break
    except Exception as e:
        logger.exception("Fatal error during training loop:")
        raise

if __name__ == "__main__":
    run_training_loop()