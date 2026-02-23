import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
from typing import List, Tuple
from game import Game
from enums import Phase, CardType
from actions import (Action, PlayCardAction, UnitAttackAction, UnitDefendAction, 
                     UnitAbilityAction, EndPhaseAction, AttachRelicAction,
                     ChooseTargetAction, ChooseCardAction, ChooseYesNoAction)

# Expanded Action Space
# 0-9: Play Card (Hand Index 0-9) -> No Target
# 10-109: Play Card (Hand Index 0-9) -> Target (Unit Index 0-9) [10 * hand_idx + target_idx + 10]
# 110-119: Attack Face (Attacker Index 0-9)
# 120-219: Attack Unit (Attacker Index 0-9, Target Unit Index 0-9) [10 * attacker_idx + target_idx + 120]
# 220-229: Defend (Unit Index 0-9)
# 230-239: Use Ability (Unit Index 0-9)
# 240-339: Attach Relic (Relic Index 0-9, Unit Index 0-9) [10 * relic_idx + unit_idx + 240]
# 340: End Phase
# 341-350: Choose Target (Unit Index 0-9)
# 351: Choose Yes
# 352: Choose No
# 353-362: Choose Card (Hand/Field Index 0-9) - Simplified
# Reserve for future expansion: up to 1000

ACTION_SPACE_SIZE = 1000
INPUT_CHANNELS = 10 
BOARD_SIZE = 10

class AlphaKoGNet(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int = 512):
        super(AlphaKoGNet, self).__init__()
        
        # Deeper MLP
        self.fc1 = nn.Linear(input_dim, hidden_dim)
        self.bn1 = nn.BatchNorm1d(hidden_dim)
        self.fc2 = nn.Linear(hidden_dim, hidden_dim)
        self.bn2 = nn.BatchNorm1d(hidden_dim)
        self.fc3 = nn.Linear(hidden_dim, hidden_dim)
        self.bn3 = nn.BatchNorm1d(hidden_dim)
        self.fc4 = nn.Linear(hidden_dim, hidden_dim)
        self.bn4 = nn.BatchNorm1d(hidden_dim)

        # Policy Head
        self.policy_head = nn.Linear(hidden_dim, ACTION_SPACE_SIZE)
        
        # Value Head
        self.value_head = nn.Linear(hidden_dim, 1)

    def forward(self, x):
        # Handle single sample (batch size 1) or batch
        if x.dim() == 1:
            x = x.unsqueeze(0)
            
        x = F.relu(self.bn1(self.fc1(x)))
        x = F.relu(self.bn2(self.fc2(x)))
        x = F.relu(self.bn3(self.fc3(x)))
        x = F.relu(self.bn4(self.fc4(x)))

        policy_logits = self.policy_head(x)
        value = torch.tanh(self.value_head(x))
        
        return policy_logits, value
        
    def save(self, path):
        torch.save(self.state_dict(), path)
        
    def load(self, path):
        # Use strict=False to allow loading models with different sizes if we change architecture
        # But for now, we want to be careful.
        try:
            self.load_state_dict(torch.load(path))
        except RuntimeError:
            print("Warning: Model architecture mismatch. Starting with new weights.")

class GameEncoder:
    """
    Encodes the Game state into a tensor for the network.
    """
    def input_dim(self) -> int:
        return 245 # Updated calculation below

    def encode_state(self, game: Game, player_index: int) -> torch.Tensor:
        """
        Converts the game state into a flat float tensor.
        Perspective is from player_index.
        """
        p = game.players[player_index]
        op = game.players[1 - player_index]
        
        features = []
        
        # 1. Global stats (Self) [4]
        features.append(p.life_points / 30.0)
        features.append(p.coins / 20.0)
        features.append(len(p.hand) / 10.0)
        features.append(len(p.deck) / 60.0)
        
        # 2. Global stats (Opponent) [4]
        features.append(op.life_points / 30.0)
        features.append(op.coins / 20.0)
        features.append(len(op.hand) / 10.0)
        features.append(len(op.deck) / 60.0)
        
        # 3. Game State [6]
        features.append(game.turn_number / 20.0)
        # Phase one-hot (5 phases)
        phases = [Phase.START, Phase.COLLECT, Phase.DEVELOP, Phase.ACTIVATE, Phase.END]
        for ph in phases:
            features.append(1.0 if game.phase == ph else 0.0)

        # 4. Field Units (Self) - Max 10 [10 * 6 = 60]
        # Features: Attack, Defense, Cost, Activated, Taunt/Defending, Flying
        for i in range(10):
            if i < len(p.field_units):
                u = p.field_units[i]
                features.extend([
                    u.attack/20.0, 
                    u.defense/20.0, 
                    u.cost/10.0, 
                    1.0 if u.activated_this_turn else 0.0,
                    1.0 if u.is_defending else 0.0,
                    # 1.0 if u.has_passive(PassiveEffect.FLY) else 0.0 # Simplify: just basic stats for now
                    0.0 # Placeholder for keyword
                ])
            else:
                features.extend([0]*6)
                
        # 5. Field Units (Opponent) - Max 10 [10 * 6 = 60]
        for i in range(10):
            if i < len(op.field_units):
                u = op.field_units[i]
                features.extend([
                    u.attack/20.0, 
                    u.defense/20.0, 
                    u.cost/10.0, 
                    1.0 if u.activated_this_turn else 0.0,
                    1.0 if u.is_defending else 0.0,
                    0.0
                ])
            else:
                features.extend([0]*6)

        # 6. Hand Cards (Self) - Max 10 [10 * 3 = 30]
        # Features: Cost, Type (Unit/Relic/Spell)
        for i in range(10):
            if i < len(p.hand):
                c = p.hand[i]
                ctype = 0.0
                if c.card_type == CardType.UNIT: ctype = 1.0
                elif c.card_type == CardType.RELIC: ctype = 0.5
                features.extend([c.cost / 10.0, ctype, 1.0]) # 1.0 = present
            else:
                features.extend([0.0, 0.0, 0.0])
                
        # 7. Field Relics (Self) - Max 5 [5 * 2 = 10]
        for i in range(5):
            if i < len(p.field_relics):
                r = p.field_relics[i]
                features.extend([r.cost/10.0, 1.0])
            else:
                features.extend([0.0, 0.0])

        # 8. Field Relics (Opponent) - Max 5 [5 * 2 = 10]
        for i in range(5):
            if i < len(op.field_relics):
                r = op.field_relics[i]
                features.extend([r.cost/10.0, 1.0])
            else:
                features.extend([0.0, 0.0])
                
        # Total: 4 + 4 + 6 + 60 + 60 + 30 + 10 + 10 = 184
        # Wait, let's recount
        # 4+4=8
        # 6
        # 60+60=120
        # 30
        # 10+10=20
        # 8+6+120+30+20 = 184
        # Padding to be safe or just use dynamic
        
        # Let's add pending choice info [1]
        features.append(1.0 if game.pending_choice else 0.0)
        
        # Current Total = 185. 
        # I set input_dim to 245 to allow future expansion (e.g. reserve, graveyard size, etc)
        # Pad with zeros
        while len(features) < 245:
            features.append(0.0)
            
        return torch.tensor(features, dtype=torch.float32)

    def encode_action(self, action: Action, game: Game, player_index: int) -> int:
        """
        Maps an Action object to an integer index [0, ACTION_SPACE_SIZE-1].
        """
        p = game.players[player_index]
        op = game.players[1 - player_index]

        # Helper to find index in a list by ID
        def get_index(obj_list, obj_id):
            for i, obj in enumerate(obj_list):
                if obj.id == obj_id:
                    return i
            return -1

        if isinstance(action, PlayCardAction):
            hand_idx = get_index(p.hand, action.card_id)
            if hand_idx == -1: return 0 # Should not happen for valid actions
            
            if action.target_id:
                # Target usually a unit on field (own or opp?)
                # For simplicity, assume target is Own Unit for now (e.g. Equip)
                # If target is opponent unit, we need more range.
                # Let's check where the target is.
                target_idx = get_index(p.field_units, action.target_id)
                if target_idx != -1:
                    return 10 + (hand_idx * 10) + target_idx
                
                # If target is opponent unit?
                target_idx = get_index(op.field_units, action.target_id)
                if target_idx != -1:
                     # We didn't allocate space for PlayCard -> Opponent Unit in the simple map above
                     # But let's reuse the same range if possible or fallback
                     return 10 + (hand_idx * 10) + target_idx # Collision risk if we don't distinguish player
                
                return 0 + hand_idx # Fallback to just play
            else:
                return 0 + hand_idx

        elif isinstance(action, UnitAttackAction):
            attacker_idx = get_index(p.field_units, action.attacker_id)
            if attacker_idx == -1: return 340 # Fallback

            if action.target_id == "opponent":
                return 110 + attacker_idx
            else:
                target_idx = get_index(op.field_units, action.target_id)
                if target_idx == -1: return 110 + attacker_idx # Fallback
                return 120 + (attacker_idx * 10) + target_idx

        elif isinstance(action, UnitDefendAction):
            unit_idx = get_index(p.field_units, action.unit_id)
            if unit_idx == -1: return 340
            return 220 + unit_idx

        elif isinstance(action, UnitAbilityAction):
            unit_idx = get_index(p.field_units, action.unit_id)
            if unit_idx == -1: return 340
            return 230 + unit_idx

        elif isinstance(action, AttachRelicAction):
            relic_idx = get_index(p.field_relics, action.relic_id)
            unit_idx = get_index(p.field_units, action.unit_id)
            if relic_idx == -1 or unit_idx == -1: return 340
            return 240 + (relic_idx * 10) + unit_idx

        elif isinstance(action, EndPhaseAction):
            return 340

        elif isinstance(action, ChooseTargetAction):
            # Try to map target to field index
            t_idx = get_index(p.field_units, action.target_id)
            if t_idx != -1: return 341 + t_idx
            t_idx = get_index(op.field_units, action.target_id)
            if t_idx != -1: return 341 + t_idx # Overlap, but better than nothing
            return 341

        elif isinstance(action, ChooseYesNoAction):
            return 351 if action.choice else 352
            
        elif isinstance(action, ChooseCardAction):
            return 353 # Simplified

        return 340 # Default to EndPhase if unknown
