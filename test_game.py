from game import Game, Player
from cards import CARD_TEMPLATES
from actions import EndPhaseAction
import random

def test_game():
    print(f"Loaded {len(CARD_TEMPLATES)} cards.")
    # loaded_ids = {t.card_id for t in CARD_TEMPLATES}
    # all_ids = {f"{i:03d}" for i in range(1, 235)}
    # missing = sorted(list(all_ids - loaded_ids))
    # if missing:
    #     print(f"Missing IDs: {missing}")
    
    if len(CARD_TEMPLATES) != 234:
        print("WARNING: Expected 234 cards.")

    # Create decks (pass templates, Game instantiates them)
    # Use sample to avoid duplicates which might violate Unique constraints
    deck1 = random.sample(CARD_TEMPLATES, k=40)
    deck2 = random.sample(CARD_TEMPLATES, k=40)
    
    # Create reserves (must be 10)
    # Just take first 10 remaining
    res1 = random.sample(CARD_TEMPLATES, k=10)
    res2 = random.sample(CARD_TEMPLATES, k=10)

    p1 = Player("Alice", 0, deck1, res1)
    p2 = Player("Bob", 1, deck2, res2)

    game = Game(p1, p2)
    game.start()
    
    print("Game started successfully.")
    print(f"P1 Hand: {len(p1.hand)}")
    print(f"P2 Hand: {len(p2.hand)}")
    
    # Run a few phases
    # Game starts in START phase, then auto-transitions to COLLECT, then DEVELOP
    # So we should be in DEVELOP phase now if start() runs until it stops at a decision point.
    # Actually, _start_phase(START) calls _do_start_turn -> ... -> _start_phase(COLLECT) -> _do_collect -> _start_phase(DEVELOP)
    # So it should be in DEVELOP phase.
    
    print(f"Current Phase: {game.phase}")
    
    # End Develop Phase
    game.apply_action(EndPhaseAction(game.active_player_index))
    print(f"Phase after EndPhase: {game.phase}") # Should be ACTIVATE
    
    # End Activate Phase
    game.apply_action(EndPhaseAction(game.active_player_index))
    print(f"Phase after EndPhase: {game.phase}") # Should be END -> START -> COLLECT -> DEVELOP (next turn)
    
    print("Phases advanced successfully.")

if __name__ == "__main__":
    test_game()
