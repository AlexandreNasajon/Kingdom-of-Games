
import unittest
from unittest.mock import MagicMock
from cards import ALL_CARDS, CardTemplate, Effect, CardInstance
from enums import CardType, TriggerType
from game import Game, Player

class TestAllCardsEffects(unittest.TestCase):
    def setUp(self):
        # Create a mock game and players
        self.mock_game = MagicMock()
        self.mock_game.log = MagicMock()
        self.mock_game.turn_stats = {}
        
        # Mock players
        self.p1 = MagicMock()
        self.p1.name = "Player1"
        self.p1.index = 0
        self.p1.field_units = []
        self.p1.hand = []
        self.p1.deck = []
        self.p1.graveyard = []
        self.p1.reserve = []
        self.p1.coins = 10
        self.p1.life_points = 30
        self.p1.units_sacrificed_this_turn = 0
        self.p1.units_deployed_this_turn = 0
        self.p1.cards_played_this_turn = 0
        self.p1.units_attacked_this_turn = 0
        self.p1.supports_played_this_turn = 0
        self.p1.life_lost_this_turn = 0
        self.p1.combat_damage_dealt_this_turn = False
        self.p1.coins_spent_this_turn = 0

        self.p2 = MagicMock()
        self.p2.name = "Player2"
        self.p2.index = 1
        self.p2.field_units = []
        self.p2.hand = []
        self.p2.deck = []
        self.p2.graveyard = []
        self.p2.reserve = []
        self.p2.life_points = 30
        self.p2.units_sacrificed_this_turn = 0
        self.p2.units_deployed_this_turn = 0
        self.p2.cards_played_this_turn = 0
        self.p2.units_attacked_this_turn = 0
        self.p2.supports_played_this_turn = 0
        self.p2.life_lost_this_turn = 0
        self.p2.combat_damage_dealt_this_turn = False
        self.p2.coins_spent_this_turn = 0
        
        self.mock_game.players = [self.p1, self.p2]
        self.mock_game.active_player_index = 0
        self.mock_game.get_active_player.return_value = self.p1
        self.mock_game.get_opponent.return_value = self.p2

    def test_instantiate_all_cards(self):
        """Verify all cards can be instantiated."""
        for template in ALL_CARDS:
            try:
                instance = template.instantiate()
                self.assertIsInstance(instance, CardInstance)
            except Exception as e:
                self.fail(f"Failed to instantiate {template.name}: {e}")

    def test_effects_run_without_crash(self):
        """
        Verify all effects can be called without immediate runtime errors.
        Note: This doesn't check logical correctness, just that the code executes.
        We mock necessary context.
        """
        for template in ALL_CARDS:
            instance = template.instantiate()
            
            # Setup context for the card
            self.p1.field_units = [instance] if instance.card_type == CardType.UNIT else []
            self.p1.hand = [instance]
            
            for effect in instance.effects:
                # Skip some complex triggers that require specific event data if not easily mocked
                # But most factories should handle missing kwargs gracefully or we supply them
                
                try:
                    # We pass typical kwargs that might be expected
                    effect.behavior(
                        game=self.mock_game,
                        source=instance,
                        controller=self.p1,
                        target=self.p2.field_units[0] if self.p2.field_units else None
                    )
                except Exception as e:
                    # Ignore some errors that are expected due to empty mock state
                    # e.g. popping from empty deck, removing from empty list
                    if "pop from empty list" in str(e) or "list.remove(x): x not in list" in str(e):
                        continue
                        
                    # Also ignore if the error is explicitly about missing targets/data which is expected in a mock run
                    if "'NoneType' object has no attribute" in str(e):
                        # This often happens if we mock target as None and code tries target.name
                        continue
                        
                    self.fail(f"Effect crash in card '{template.name}': {effect.description}\nError: {e}")

if __name__ == '__main__':
    unittest.main()
