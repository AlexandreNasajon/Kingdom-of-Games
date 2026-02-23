
import random
import time
import os
from typing import List, Tuple, Callable
from dataclasses import dataclass

from ai_env import KOGEnvironment
from mcts_agent import MCTSAgent
from deck_builder import (
    ARCHETYPE_BUILDERS, get_decklist, build_random_deck, 
    save_deck_to_file, load_deck_from_file, generate_deck_name, DeckList
)

# ─────────────────────────────────────────────────────────────
# Tournament Configuration
# ─────────────────────────────────────────────────────────────

NUM_PLAYERS = 16
MCTS_SIMULATIONS = 30  # Keep low for reasonable tournament duration
MCTS_DEPTH = 15

@dataclass
class PlayerInfo:
    id: int
    name: str
    archetype_name: str
    agent: MCTSAgent
    deck_fn: Callable
    decklist: DeckList

def setup_tournament() -> List[PlayerInfo]:
    """Create 32 players with diverse decks."""
    players = []
    
    # Load champion deck if available
    champion_deck = None
    if os.path.exists("champion_deck.json"):
        try:
            champion_deck = load_deck_from_file("champion_deck.json")
            print("Loaded Champion's Legacy deck.")
        except Exception as e:
            print(f"Failed to load champion deck: {e}")

    for i in range(NUM_PLAYERS):
        # Only Player 1 (index 0) uses champion deck
        if i == 0 and champion_deck:
            decklist = champion_deck
            arch_name = "Champion's Legacy"
        else:
            # Generate a random deck for everyone else
            decklist = build_random_deck()
            arch_name = generate_deck_name(decklist)
        
        # Create deck function that returns this specific decklist
        # We need to capture decklist in closure using default arg
        def make_deck_fn(dl=decklist):
            def _fn():
                # Return copies to avoid modification issues
                return list(dl.deck), list(dl.reserve)
            return _fn

        # Create a unique agent for this player
        agent = MCTSAgent(
            simulations=MCTS_SIMULATIONS,
            rollout_depth=MCTS_DEPTH,
            verbose=False # Keep silent during matches
        )
        
        player = PlayerInfo(
            id=i+1,
            name=f"P{i+1}",
            archetype_name=arch_name,
            agent=agent,
            deck_fn=make_deck_fn(),
            decklist=decklist
        )
        players.append(player)
        
    return players

def run_match(p1: PlayerInfo, p2: PlayerInfo, match_id: str) -> PlayerInfo:
    """Run a single match between two players."""
    print(f"  Match {match_id}: {p1.name} ({p1.archetype_name}) vs {p2.name} ({p2.archetype_name})...", end="", flush=True)
    
    # Initialize environment with players' decks
    env = KOGEnvironment(
        deck0_fn=p1.deck_fn,
        deck1_fn=p2.deck_fn,
        max_turns=100  # Prevent infinite stalls
    )
    
    obs, info = env.reset()
    done = False
    steps = 0
    
    start_time = time.time()
    
    while not done:
        active_idx = env.game.active_player_index
        active_player = p1 if active_idx == 0 else p2
        active_agent = active_player.agent
        
        # MCTS Agent select_action
        action_idx = active_agent.select_action(
            obs, env.legal_actions, env.game, active_idx
        )
        
        obs, reward, terminated, truncated, info = env.step(action_idx)
        done = terminated or truncated
        steps += 1
        
    duration = time.time() - start_time
    winner_idx = info["winner"]
    
    if winner_idx == 0:
        winner = p1
        loser = p2
    elif winner_idx == 1:
        winner = p2
        loser = p1
    else:
        # Draw - Coin flip tiebreaker for tournament progress
        print(" DRAW! (Coin flip) ->", end="")
        if random.random() < 0.5:
            winner = p1
            loser = p2
        else:
            winner = p2
            loser = p1
            
    print(f" Winner: {winner.name} in {steps} steps ({duration:.1f}s)")
    
    # Save match logs
    os.makedirs("logs", exist_ok=True)
    log_filename = f"logs/match_{match_id}_{winner.name}_vs_{loser.name}.txt"
    with open(log_filename, "w") as f:
        f.write(f"Match {match_id}: {p1.name} ({p1.archetype_name}) vs {p2.name} ({p2.archetype_name})\n")
        f.write(f"Winner: {winner.name}\n")
        f.write("-" * 40 + "\n")
        for event in env.game.event_log:
            f.write(str(event) + "\n")
            
    return winner

def print_round_header(round_name: str, num_matches: int):
    print(f"\n{'='*60}")
    print(f" {round_name} ({num_matches} matches)")
    print(f"{'='*60}")

def run_tournament():
    print(f"Preparing {NUM_PLAYERS}-Player MCTS Tournament...")
    players = setup_tournament()
    
    # Print Roster
    print("\n--- Tournament Roster ---")
    for p in players:
        print(f"{p.name}: {p.archetype_name}")
    print("-------------------------\n")
    
    current_round_players = players
    round_num = 1
    
    while len(current_round_players) > 1:
        next_round_players = []
        num_matches = len(current_round_players) // 2
        round_name = "Grand Finals" if num_matches == 1 else f"Round {round_num}"
        if num_matches == 2: round_name = "Semifinals"
        if num_matches == 4: round_name = "Quarterfinals"
        
        print_round_header(round_name, num_matches)
        
        for i in range(num_matches):
            p1 = current_round_players[2*i]
            p2 = current_round_players[2*i+1]
            
            winner = run_match(p1, p2, f"{round_num}.{i+1}")
            next_round_players.append(winner)
            
        current_round_players = next_round_players
        round_num += 1
        
    champion = current_round_players[0]
    print(f"\n{'#'*60}")
    print(f" TOURNAMENT CHAMPION: {champion.name}")
    print(f" Deck Archetype: {champion.archetype_name}")
    print(f"{'#'*60}")
    
    # Save champion deck
    try:
        save_deck_to_file(champion.decklist, "champion_deck.json")
        print("Champion deck saved to 'champion_deck.json'.")
    except Exception as e:
        print(f"Failed to save champion deck: {e}")

if __name__ == "__main__":
    run_tournament()
