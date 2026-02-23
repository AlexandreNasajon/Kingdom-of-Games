
import random
import time
import json
import os
from typing import List, Callable

from game import Game, Player
from ai_env import KOGEnvironment
from deck_builder import DeckBuilder, CardLibrary
from heuristic_agent import HeuristicAgent
from mcts_agent import MCTSAgent

DECK_FILE = "best_deck.json"
GENERATIONS = 5  # Number of improvement cycles to run in this session
GAMES_PER_GEN = 4 # Even number for fair comparison (swap sides)

def evaluate_decks(deck_a, reserve_a, deck_b, reserve_b, num_games=GAMES_PER_GEN):
    """
    Simulates games between Deck A and Deck B.
    Returns the number of wins for Deck B (Challenger).
    """
    wins_b = 0
    
    # We use MCTS Agents for better evaluation (slower but more accurate)
    # Using 50 simulations for speed during evolution
    agent_a = MCTSAgent(simulations=50, rollout_depth=10)
    agent_b = MCTSAgent(simulations=50, rollout_depth=10)
    
    # Run games
    # Half as P1 (B vs A), Half as P2 (A vs B) to reduce first-turn advantage bias
    
    # Part 1: Deck A is P0, Deck B is P1
    for _ in range(num_games // 2):
        env = KOGEnvironment(lambda: deck_a, lambda: deck_b)
        # We need to inject reserves too? KOGEnvironment uses deck_fn but Game expects reserves.
        # Game.__init__ calls _validate_deck which takes reserves.
        # KOGEnvironment.reset() calls Game(p0, p1).
        # We need to modify KOGEnvironment or just instantiate Game directly here.
        # Direct Game instantiation is easier and faster (no Gym overhead).
        
        p0 = Player("Best", 0, deck_a, reserve_a)
        p1 = Player("Challenger", 1, deck_b, reserve_b)
        game = Game(p0, p1)
        game.start()
        
        while not game.is_over():
            ap = game.active_player
            legal = game.get_legal_actions()
            if not legal:
                break
                
            # Agent select
            if ap.index == 0:
                action_idx = agent_a.select_action(None, legal, game, 0)
            else:
                action_idx = agent_b.select_action(None, legal, game, 1)
                
            game.apply_action(legal[action_idx])
            
        if game.winner == 1: # Challenger (P1) won
            wins_b += 1

    # Part 2: Deck B is P0, Deck A is P1
    for _ in range(num_games // 2):
        p0 = Player("Challenger", 0, deck_b, reserve_b)
        p1 = Player("Best", 1, deck_a, reserve_a)
        game = Game(p0, p1)
        game.start()
        
        while not game.is_over():
            ap = game.active_player
            legal = game.get_legal_actions()
            if not legal:
                break
                
            if ap.index == 0:
                action_idx = agent_b.select_action(None, legal, game, 0)
            else:
                action_idx = agent_a.select_action(None, legal, game, 1)
                
            game.apply_action(legal[action_idx])
            
        if game.winner == 0: # Challenger (P0) won
            wins_b += 1
            
    return wins_b

def run_evolution():
    builder = DeckBuilder()
    
    # Load or Create initial deck
    if os.path.exists(DECK_FILE):
        print(f"Loading existing best deck from {DECK_FILE}...")
        best_deck, best_reserve = builder.load_deck(DECK_FILE)
    else:
        print("Creating new random deck...")
        best_deck = builder.create_random_deck()
        best_reserve = builder.create_random_reserve(best_deck)
        builder.save_deck(best_deck, best_reserve, DECK_FILE)

    print(f"Starting Evolution for {GENERATIONS} generations...")
    print(f"Initial Deck Size: {len(best_deck)}")
    
    for gen in range(1, GENERATIONS + 1):
        # Create Challenger
        challenger_deck, challenger_reserve = builder.mutate_deck(best_deck, best_reserve)
        
        # Evaluate
        wins = evaluate_decks(best_deck, best_reserve, challenger_deck, challenger_reserve)
        win_rate = wins / GAMES_PER_GEN
        
        print(f"Gen {gen}: Challenger Wins {wins}/{GAMES_PER_GEN} ({win_rate:.0%})", end="")
        
        if win_rate > 0.5:
            print(" -> NEW BEST DECK!")
            best_deck, best_reserve = challenger_deck, challenger_reserve
            builder.save_deck(best_deck, best_reserve, DECK_FILE)
        else:
            print(" -> Discarded.")
            
    print("\nEvolution Complete.")
    print("Final Best Deck:")
    for card in best_deck:
        print(f"- {card.name}")

if __name__ == "__main__":
    run_evolution()
