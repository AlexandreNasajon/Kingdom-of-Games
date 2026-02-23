
import logging
import sys
import time
from typing import List, Tuple

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

from game import Game, Player
from mcts_agent import MCTSAgent
from heuristic_agent import HeuristicAgent
from deck_builder import DeckBuilder

# Use the best deck file
DECK_FILE = "best_deck.json"

def play_match():
    builder = DeckBuilder()
    
    # Load Best Deck for Player 0
    try:
        best_deck, best_reserve = builder.load_deck(DECK_FILE)
        logger.info(f"Loaded Best Deck for Player 0 ({len(best_deck)} cards)")
    except Exception as e:
        logger.error(f"Failed to load best deck: {e}")
        return

    # Create Random/Standard Deck for Player 1
    # Let's use a fresh random deck as a baseline challenger
    challenger_deck = builder.create_random_deck()
    challenger_reserve = builder.create_random_reserve(challenger_deck)
    logger.info(f"Created Random Deck for Player 1 ({len(challenger_deck)} cards)")

    # Initialize Players
    # Player 0: MCTS Agent (The "AI" we are making play)
    # Player 1: Heuristic Agent (The opponent)
    p0 = Player("MCTS_AI", 0, best_deck, best_reserve)
    p1 = Player("Heuristic_Opponent", 1, challenger_deck, challenger_reserve)

    game = Game(p0, p1)
    
    # Initialize Agents
    # MCTS Agent: slightly higher simulations for better play
    agent0 = MCTSAgent(simulations=999, rollout_depth=20, verbose=True)
    agent1 = HeuristicAgent()

    logger.info("\n--- Starting Match ---")
    logger.info(f"{p0.name} (Best Deck) vs {p1.name} (Random Deck)")
    
    game.start()
    
    last_turn = -1
    while not game.is_over():
        # Display Turn Info
        if game.turn_number > last_turn:
            last_turn = game.turn_number
            logger.info(f"\nTurn {game.turn_number} - {game.active_player.name} ({game.phase.name})")
            logger.info(f"LP: {p0.life_points} vs {p1.life_points}")
            
        legal_actions = game.get_legal_actions()
        if not legal_actions:
            break
            
        active_idx = game.active_player_index
        
        # Select Action
        if active_idx == 0:
            # MCTS Agent
            # Note: MCTS select_action signature might vary, let's check mcts_agent.py
            # It is: select_action(self, obs, legal_actions, game, player_index)
            # We don't really use 'obs' in the simple MCTS, passing None is fine or dummy
            action_idx = agent0.select_action(None, legal_actions, game, 0)
            action_desc = f"MCTS chooses: {legal_actions[action_idx]}"
        else:
            # Heuristic Agent
            action_idx = agent1.select_action(game, 1, legal_actions)
            action_desc = f"Heuristic chooses: {legal_actions[action_idx]}"
            
        # Apply Action
        action = legal_actions[action_idx]
        # logger.info(action_desc) # Verbose logging can be enabled if needed
        
        game.apply_action(action)
        
        # Small delay for readability if watching live (optional)
        # time.sleep(0.1)

    logger.info("\n--- Game Over ---")
    logger.info(f"Winner: {game.players[game.winner].name}!")
    logger.info(f"Final LP: {p0.life_points} vs {p1.life_points}")
    logger.info(f"Total Turns: {game.turn_number}")

if __name__ == "__main__":
    play_match()
