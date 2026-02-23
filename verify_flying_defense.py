import sys
import os

sys.path.append(os.getcwd())

from game import Game, Player, Phase
from cards import CardTemplate, CardType, CardSubtype, PassiveEffect
from actions import UnitAttackAction

def create_unit(name, attack, defense, passives=None):
    return CardTemplate(
        id=name, name=name, card_type=CardType.UNIT, subtype=CardSubtype.NONE,
        cost=1, attack=attack, defense=defense, passives=passives or [], 
        effects=[], keywords=[]
    )

def test_flying_defense():
    print("=== Testing Flying Defense Logic ===")
    
    # Templates
    t_norm = create_unit("Normal", 2, 2)
    t_fly = create_unit("Flyer", 2, 2, [PassiveEffect.FLY])
    
    # 1. Non-Flyer Attacking Flying Defender
    print("\nTest 1: Non-Flyer vs Flying Defender")
    p1 = Player("P1", 0, [t_norm]*10, [])
    p2 = Player("P2", 1, [t_fly]*10, [])
    game = Game(p1, p2)
    game.phase = Phase.ACTIVATE
    
    u_atk = game.create_token(t_norm, p1)
    u_def = game.create_token(t_fly, p2)
    u_def.is_defending = True # Set to defend
    
    # Check Legal Actions
    legal = game.get_legal_actions()
    attack_actions = [a for a in legal if isinstance(a, UnitAttackAction)]
    
    # Should be able to attack the defender
    can_attack_defender = any(a.target_id == u_def.id for a in attack_actions)
    print(f"Can attack Flying Defender? {can_attack_defender}")
    
    # Should NOT be able to attack opponent directly (blocked)
    can_attack_direct = any(a.target_id == "opponent" for a in attack_actions)
    print(f"Can attack Direct? {can_attack_direct}")
    
    # Execute Attack
    try:
        game._handle_attack(UnitAttackAction(0, u_atk.id, u_def.id))
        print("Execution: SUCCESS")
    except Exception as e:
        print(f"Execution: FAILED ({e})")

    # 2. Flyer Attacking Flying Defender
    print("\nTest 2: Flyer vs Flying Defender")
    p1 = Player("P1", 0, [t_fly]*10, [])
    p2 = Player("P2", 1, [t_fly]*10, [])
    game = Game(p1, p2)
    game.phase = Phase.ACTIVATE
    
    u_atk = game.create_token(t_fly, p1)
    u_def = game.create_token(t_fly, p2)
    u_def.is_defending = True
    
    legal = game.get_legal_actions()
    attack_actions = [a for a in legal if isinstance(a, UnitAttackAction)]
    
    can_attack_defender = any(a.target_id == u_def.id for a in attack_actions)
    print(f"Can attack Flying Defender? {can_attack_defender}")
    
    can_attack_direct = any(a.target_id == "opponent" for a in attack_actions)
    print(f"Can attack Direct? {can_attack_direct}")
    
    try:
        game._handle_attack(UnitAttackAction(0, u_atk.id, u_def.id))
        print("Execution: SUCCESS")
    except Exception as e:
        print(f"Execution: FAILED ({e})")

if __name__ == "__main__":
    test_flying_defense()