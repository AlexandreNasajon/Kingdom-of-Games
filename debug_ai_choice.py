
import torch
import numpy as np
from game import Game
from deck_builder import DeckBuilder
from mcts_agent import AlphaMCTSAgent
from alphago_net import AlphaKoGNet, GameEncoder, ACTION_SPACE_SIZE
from game import Game, Player
import os

def debug_ai():
    print("--- Debugging AI Choice ---")
    
    # 1. Setup Game
    builder = DeckBuilder()
    deck1, reserve1 = builder.create_random_deck(), builder.create_random_reserve([])
    deck2, reserve2 = builder.create_random_deck(), builder.create_random_reserve([])
    
    p0 = Player("P0", 0, deck1, reserve1)
    p1 = Player("P1", 1, deck2, reserve2)
    game = Game(p0, p1)
    game.start()
    
    # Fast forward to a state where actions are possible
    # Turn 1: Player 0 has 1 coin.
    print(f"Game Phase: {game.phase}")
    print(f"Active Player: {game.active_player_index}")
    print(f"Hand: {[c.name for c in game.active_player.hand]}")
    print(f"Coins: {game.active_player.coins}")
    
    legal_actions = game.get_legal_actions()
    print(f"Legal Actions ({len(legal_actions)}):")
    for a in legal_actions:
        print(f" - {a}")
        
    if not legal_actions:
        print("No legal actions! Aborting.")
        return

    # 2. Setup Agent
    device = torch.device("cpu")
    encoder = GameEncoder()
    
    checkpoint_path = "best_model.pth"
    model_path = None
    if os.path.exists(checkpoint_path):
        print(f"Loading model from {checkpoint_path}")
        model_path = checkpoint_path
    else:
        print("No checkpoint found, using random weights.")
        
    # AlphaMCTSAgent(model_path=..., device=..., simulations=...)
    agent = AlphaMCTSAgent(model_path=model_path, device=device, simulations=50, c_explore=1.0)
    
    # We can access agent.net and agent.encoder if we need to
    net = agent.net
    encoder = agent.encoder
    
    # 3. Get Action Probs
    # This calls agent.get_action_probs which runs MCTS
    print("\nRunning MCTS...")
    idx, probs, root = agent.get_action_probs(game, game.active_player_index, temp=1.0)
    
    print("\nAction Probabilities from MCTS:")
    for i, (action, prob) in enumerate(zip(legal_actions, probs)):
        print(f"[{i}] {action} -> {prob:.4f}")
        
    print(f"\nSelected Action Index: {idx} -> {legal_actions[idx]}")
    
    print("\n--- Network Priors (Root Children) ---")
    if root and root.children:
        # Sort by prior
        sorted_children = sorted(root.children, key=lambda c: c.prior, reverse=True)
        for child in sorted_children:
            print(f"Action: {child.action} | Prior: {child.prior:.4f} | Visits: {child.visits} | Q: {child.wins / max(1, child.visits):.4f}")
    else:
        print("No children in root node!")

    # Check encode_action for the legal actions
    print("\n--- Encoding Check ---")
    for action in legal_actions:
        enc_idx = encoder.encode_action(action, game, game.active_player_index)
        print(f"Action: {action} -> Encoded Index: {enc_idx}")

if __name__ == "__main__":
    debug_ai()
