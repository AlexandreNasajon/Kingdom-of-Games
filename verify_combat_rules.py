import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

from game import Game, Player, Phase
from cards import CardTemplate, CardType, CardSubtype, PassiveEffect
from actions import UnitAttackAction, UnitDefendAction, EndPhaseAction

# Mock Card Templates
def create_unit(name, attack, defense, passives=None):
    return CardTemplate(
        id=name, name=name, card_type=CardType.UNIT, subtype=CardSubtype.NONE,
        cost=1, attack=attack, defense=defense, passives=passives or [], 
        effects=[], keywords=[]
    )

# Setup Game
p1_deck = [create_unit("P1_Unit", 1, 1)] * 10
p2_deck = [create_unit("P2_Unit", 1, 1)] * 10
p1 = Player("P1", 0, p1_deck, [])
p2 = Player("P2", 1, p2_deck, [])
game = Game(p1, p2)

def reset_field():
    p1.field_units.clear()
    p2.field_units.clear()
    p1.hand.clear()
    p2.hand.clear()
    game.phase = Phase.ACTIVATE
    game.active_player_index = 0

def test_rule(description, setup_fn, action_fn, expect_success):
    print(f"Test: {description} ... ", end="")
    reset_field()
    setup_fn()
    try:
        action_fn()
        if expect_success:
            print("PASS (Allowed)")
        else:
            print("FAIL (Allowed but should have failed)")
    except ValueError as e:
        if not expect_success:
            print(f"PASS (Blocked: {e})")
        else:
            print(f"FAIL (Blocked: {e})")
    except Exception as e:
        print(f"ERROR ({e})")

# Define Units
u_norm = create_unit("Normal", 2, 2)
u_fly = create_unit("Flyer", 2, 2, [PassiveEffect.FLY])

# Test 1: Non-Flyer vs Defender
def setup_1():
    p1_u = game.create_token(u_norm, p1)
    p2_u = game.create_token(u_norm, p2)
    p2_u.is_defending = True # Manually set defending

def action_1_direct():
    # Try attack opponent
    p1_u = p1.field_units[0]
    action = UnitAttackAction(0, p1_u.id, "opponent")
    game._handle_attack(action)

def action_1_defender():
    # Try attack defender
    p1_u = p1.field_units[0]
    p2_u = p2.field_units[0]
    action = UnitAttackAction(0, p1_u.id, p2_u.id)
    game._handle_attack(action)

# Test 2: Flyer vs Non-Fly Defender
def setup_2():
    p1_u = game.create_token(u_fly, p1)
    p2_u = game.create_token(u_norm, p2)
    p2_u.is_defending = True

def action_2_direct():
    p1_u = p1.field_units[0]
    action = UnitAttackAction(0, p1_u.id, "opponent")
    game._handle_attack(action)

# Test 3: Non-Flyer vs Flying Defender
def setup_3():
    p1_u = game.create_token(u_norm, p1)
    p2_u = game.create_token(u_fly, p2)
    p2_u.is_defending = True

def action_3_attack():
    p1_u = p1.field_units[0]
    p2_u = p2.field_units[0]
    action = UnitAttackAction(0, p1_u.id, p2_u.id)
    game._handle_attack(action)

# Test 4: Non-Flyer vs Flying Non-Defender
def setup_4():
    p1_u = game.create_token(u_norm, p1)
    p2_u = game.create_token(u_fly, p2)
    # Not defending

def action_4_attack():
    p1_u = p1.field_units[0]
    p2_u = p2.field_units[0]
    action = UnitAttackAction(0, p1_u.id, p2_u.id)
    game._handle_attack(action)

if __name__ == "__main__":
    print("Verifying Combat Rules...")
    test_rule("Non-Flyer attacks Opponent with Defender present", setup_1, action_1_direct, False)
    test_rule("Non-Flyer attacks Defender", setup_1, action_1_defender, True)
    test_rule("Flyer attacks Opponent (ignoring Non-Fly Defender)", setup_2, action_2_direct, True)
    test_rule("Non-Flyer attacks Flying Defender", setup_3, action_3_attack, True)
    test_rule("Non-Flyer attacks Flying Non-Defender", setup_4, action_4_attack, False)