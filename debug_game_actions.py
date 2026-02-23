
from game import Game, Player
from cards import CardInstance, CardTemplate
from deck_builder import CardLibrary
from actions import ActionType

def debug_actions():
    # Load cards
    CardLibrary.load()
    all_cards = CardLibrary.get_all_cards()

    # Create valid decks and reserves
    all_cards = CardLibrary.get_all_cards()
    # Filter for non-token cards
    valid_cards = [c for c in all_cards if not c.is_token]
    
    deck1 = []
    while len(deck1) < 30:
        deck1.append(valid_cards[0]) # Just fill with first card for simplicity, assuming it's not unique or we don't care about validation for dummy player if we bypass it? 
        # Wait, Player.__init__ calls _validate_deck. We need a valid deck.
    
    # Let's use DeckBuilder to get a valid random deck/reserve
    from deck_builder import DeckBuilder
    builder = DeckBuilder()
    deck1 = builder.create_random_deck()
    reserve1 = builder.create_random_reserve(deck1)
    
    deck2 = builder.create_random_deck()
    reserve2 = builder.create_random_reserve(deck2)

    # Setup a dummy game
    p1 = Player("P1", 0, deck1, reserve1)
    p2 = Player("P2", 1, deck2, reserve2)
    game = Game(p1, p2)
    
    # Give p1 some coins and cards
    p1.coins = 10
    # Add a simple unit to hand
    # Find a low cost unit from templates
    unit_template = next((c for c in all_cards if c.card_type.name == 'UNIT' and c.cost <= 3), None)
    if unit_template:
        # We need to instantiate it properly or just append to hand if it expects CardInstance
        # Player.hand expects CardInstance
        card = unit_template.instantiate()
        p1.hand.append(card)
        print(f"Added {card.name} to hand.")
    
    # Start the game/turn
    game.start()
    
    # Force phase to DEVELOP (Main Phase 1)
    # Note: game.start() might put it in DRAW then DEVELOP
    print(f"Current Phase: {game.phase}")
    print(f"Active Player Coins: {game.active_player.coins}")
    print(f"Active Player Hand: {[c.name for c in game.active_player.hand]}")
    
    actions = game.get_legal_actions()
    print("\nLegal Actions:")
    for a in actions:
        print(a)
        
    if len(actions) <= 1:
        print("\nWARNING: Only EndPhase or no actions found!")
    else:
        print("\nSuccess: Found meaningful actions.")

    # Test Encoding
    try:
        from alphago_net import GameEncoder, AlphaKoGNet
        import torch
        encoder = GameEncoder()
        print("\n--- Encoding Test ---")
        
        # Encode State
        state_tensor = encoder.encode_state(game, game.active_player_index)
        print(f"State Tensor Shape: {state_tensor.shape}")
        
        # Encode Actions
        print("Action Indices:")
        for a in actions:
            idx = encoder.encode_action(a, game, game.active_player_index)
            print(f"  {type(a).__name__} -> {idx}")
            
        # Test Network Output
        print("\n--- Network Test ---")
        net = AlphaKoGNet(encoder.input_dim())
        net.eval()
        with torch.no_grad():
            policy, value = net(state_tensor.unsqueeze(0))
            probs = torch.softmax(policy, dim=1).squeeze(0)
            
            print(f"Value: {value.item()}")
            print("Action Probabilities:")
            for a in actions:
                idx = encoder.encode_action(a, game, game.active_player_index)
                if 0 <= idx < len(probs):
                    print(f"  {type(a).__name__} ({idx}): {probs[idx].item():.4f}")
                else:
                    print(f"  {type(a).__name__} ({idx}): OUT OF BOUNDS")
                    
    except ImportError:
        print("\nSkipping network test (torch not found)")
    except Exception as e:
        print(f"\nNetwork test failed: {e}")

if __name__ == "__main__":
    debug_actions()
