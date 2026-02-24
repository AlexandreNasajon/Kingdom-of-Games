from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple, Callable, Any
from enums import CardType, CardSubtype, Rarity, Phase, StatusEffect, TriggerType, PassiveEffect, ActionType, Zone
from actions import ChooseOptionAction, Action

def _pidx(game, player):
    """Return 0 or 1 index of player in game.players list."""
    return 0 if game.players[0] is player else 1

# --- Core Classes ---

@dataclass
class Effect:
    trigger: TriggerType
    behavior: Callable
    description: str

    def resolve(self, game, source, controller, **kwargs):
        return self.behavior(game, source, controller, **kwargs)

@dataclass
class CardTemplate:
    name: str
    card_type: CardType
    subtype: CardSubtype
    cost: int
    rarity: Rarity
    base_attack: int
    base_defense: int
    passives: List[PassiveEffect] = field(default_factory=list)
    effects: List[Effect] = field(default_factory=list)
    is_token: bool = False
    is_unique: bool = False
    flavor_text: str = ""

    def instantiate(self):
        return CardInstance(
            name=self.name,
            card_type=self.card_type,
            subtype=self.subtype,
            cost=self.cost,
            base_attack=self.base_attack,
            base_defense=self.base_defense,
            passives=list(self.passives),
            effects=list(self.effects),
            is_token=self.is_token,
            is_unique=self.is_unique,
            template=self
        )

@dataclass
class CardInstance:
    name: str
    card_type: CardType
    subtype: CardSubtype
    cost: int
    base_attack: int
    base_defense: int
    passives: List[PassiveEffect]
    effects: List[Effect]
    is_token: bool
    is_unique: bool
    template: Optional[CardTemplate] = None
    id: str = field(default_factory=lambda: f"card_{random.randint(100000, 999999)}")
    is_defending: bool = False
    equipped_relics: List['CardInstance'] = field(default_factory=list)
    owner_index: int = -1
    
    # Dynamic state
    current_attack: int = 0
    current_defense: int = 0
    damage_taken: int = 0
    temp_def_reduction: int = 0
    status_effects: List[StatusEffect] = field(default_factory=list)
    counters: Dict[str, int] = field(default_factory=dict)
    
    def __post_init__(self):
        self.current_attack = self.base_attack
        self.current_defense = self.base_defense
        self.base_passives = list(self.passives) # Store base passives for reset
        self.activated_this_turn = False
        self.deployed_this_turn = False

    def __str__(self):
        return self.name

    def __repr__(self):
        return f"<{self.name} ({self.id})>"

    def reset_for_new_turn(self):
        self.current_attack = self.base_attack
        self.current_defense = self.base_defense
        
        # Apply Weakness (permanent reduction from Poison/Burn)
        weak_stacks = self.counters.get("weak", 0)
        if weak_stacks > 0:
            self.current_attack = max(0, self.current_attack - weak_stacks)
            self.current_defense = max(0, self.current_defense - weak_stacks)

        self.passives = list(self.base_passives)
        self.activated_this_turn = False
        self.deployed_this_turn = False
        self.damage_taken = 0
        self.temp_def_reduction = 0
        self.is_defending = False

    def add_weak(self, amount: int):
        """Adds 'weak' counters that permanently reduce stats."""
        current_weak = self.counters.get("weak", 0)
        self.counters["weak"] = current_weak + amount
        
        # Apply immediately to current stats
        self.current_attack = max(0, self.current_attack - amount)
        self.current_defense = max(0, self.current_defense - amount)



    def detach_relic(self, relic):
        if relic in self.equipped_relics:
            self.equipped_relics.remove(relic)

    @property
    def attack(self):
        return self.current_attack

    @property
    def defense(self):
        return max(0, self.current_defense - self.temp_def_reduction)

    @property
    def power_tokens(self):
        return self.counters.get("power", 0)

    @power_tokens.setter
    def power_tokens(self, value):
        self.counters["power"] = value

    @property
    def weak_tokens(self):
        return self.counters.get("weak", 0)

    @weak_tokens.setter
    def weak_tokens(self, value):
        self.counters["weak"] = value

    def is_paralyzed(self):
        return StatusEffect.PARALYZED in self.status_effects

    def is_poisoned(self):
        return StatusEffect.POISONED in self.status_effects

    def is_burned(self):
        return StatusEffect.BURNED in self.status_effects

    def has_passive(self, passive: PassiveEffect) -> bool:
        return passive in self.passives

    def can_attack(self) -> bool:
        if self.is_paralyzed(): return False
        if self.activated_this_turn: return False
        if self.deployed_this_turn and not self.has_passive(PassiveEffect.DASH): return False
        if self.current_attack <= 0: return False
        return True

    def can_defend(self) -> bool:
        if self.is_paralyzed(): return False
        if self.activated_this_turn: return False
        return True

    def can_activate(self) -> bool:
        if self.is_paralyzed(): return False
        if self.activated_this_turn: return False
        if self.deployed_this_turn and not self.has_passive(PassiveEffect.DASH): return False
        return True

# --- Effect Factories ---

def eff_composite(effects_list):
    def fn(game, source, controller, **kwargs):
        for eff in effects_list:
            eff(game, source, controller, **kwargs)
    return fn

def eff_pay_life_draw(life_cost: int, draw_count: int):
    def fn(game, source, controller, **kwargs):
        if controller.life_points > life_cost:
            controller.life_points -= life_cost
            controller.life_lost_this_turn += life_cost
            for _ in range(draw_count):
                controller.draw()
            game.log("PAY_LIFE_DRAW", {"player": controller.name, "cost": life_cost, "draw": draw_count})
    return fn

def eff_exhaust_target(target_type: str = "another"):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target_type == "another":
            targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        
        if targets:
            # Exhaust logic: set activated_this_turn = True?
            # Or is there an Exhaust state?
            # Game engine checks activated_this_turn for abilities/attacks.
            # But "Exhaust" usually means "tap".
            t = random.choice(targets)
            t.activated_this_turn = True
            game.log("EXHAUST", {"card": t.name})
            return True # Success
        return False
    return fn

def eff_exhaust_gain_resource(target_type: str, resource: str, amount: int):
    def fn(game, source, controller, **kwargs):
        # Find target to exhaust
        targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        if targets:
            t = random.choice(targets)
            t.activated_this_turn = True
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                 for _ in range(amount): controller.draw()
            game.log("EXHAUST_GAIN", {"card": t.name, "resource": resource, "amount": amount})
    return fn

def eff_sacrifice_gain_resource(amount: int, resource: str):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source]
        if candidates:
            u = random.choice(candidates)
            controller.field_units.remove(u)
            controller.graveyard.append(u)
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                 for _ in range(amount): controller.draw()
            game.log("SACRIFICE_GAIN", {"card": u.name, "resource": resource, "amount": amount})
    return fn

def eff_static_debuff_enemies(atk_penalty, def_penalty):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        for u in opponent.field_units:
             # This is a one-shot application, intended for Start Turn / Enter triggers
             u.current_attack = max(0, u.current_attack - atk_penalty)
             u.current_defense = max(0, u.current_defense - def_penalty)
        game.log("DEBUFF_ENEMIES", {"atk": atk_penalty, "def": def_penalty})
    return fn

def eff_while_control_buff_self(subtype_str, atk, def_val):
    def fn(game, source, controller, **kwargs):
        # Check condition
        has_subtype = any(u.subtype.value == subtype_str and u != source for u in controller.field_units)
        if has_subtype:
            source.current_attack += atk
            source.current_defense += def_val
            game.log("CONDITIONAL_BUFF", {"card": source.name})
    return fn

def eff_become_defender():
    def fn(game, source, controller, **kwargs):
        source.is_defending = True
        game.log("BECOME_DEFENDER", {"card": source.name})
    return fn

def eff_extra_attack(count: int = 1):
    def fn(game, source, controller, **kwargs):
        source.activated_this_turn = False
        game.log("EXTRA_ATTACK", {"card": source.name, "count": count})
    return fn

def eff_sacrifice_to_deploy(subtype: str = None, cost_min: int = 0):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source]
        if subtype:
            candidates = [u for u in candidates if u.subtype.name == subtype]
        if cost_min > 0:
            candidates = [u for u in candidates if u.cost >= cost_min]
        
        if candidates:
            sac = candidates[0]
            if sac in controller.field_units:
                controller.field_units.remove(sac)
                controller.graveyard.append(sac)
                game.log("SACRIFICE_TO_DEPLOY", {"sacrificed": sac.name, "deployed": source.name})
    return fn

def eff_grant_passive_to_equipped(passive_enum):
    def fn(game, source, controller, **kwargs):
        target_unit = None
        for u in controller.field_units:
            if source in u.equipped_relics:
                target_unit = u
                break
        
        if target_unit and passive_enum not in target_unit.passives:
            target_unit.passives.append(passive_enum)
            game.log("GRANT_PASSIVE", {"relic": source.name, "unit": target_unit.name, "passive": passive_enum.name})
    return fn

def eff_grant_stats_to_equipped(atk: int, def_val: int):
    def fn(game, source, controller, **kwargs):
        target_unit = None
        for u in controller.field_units:
            if source in u.equipped_relics:
                target_unit = u
                break
        
        if target_unit:
            target_unit.current_attack += atk
            target_unit.current_defense += def_val
            game.log("GRANT_STATS", {"relic": source.name, "unit": target_unit.name, "atk": atk, "def": def_val})
    return fn

def eff_copy_activated_effect(trigger_type):
    def fn(game, source, controller, **kwargs):
        game.log("COPY_EFFECT", {"source": source.name, "trigger": trigger_type.name})
    return fn

def eff_refresh_activation_all_allies():
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            u.activated_this_turn = False
        game.log("REFRESH_ALLIES", {"source": source.name})
    return fn

def eff_reveal_card_hand(subtype_name: str):
    def fn(game, source, controller, **kwargs):
        game.log("REVEAL_HAND", {"player": controller.name, "subtype": subtype_name})
    return fn

def eff_sacrifice_units_for_resource(resource: str, amount: int):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u.cost <= 1 and not u.is_unique]
        count = 0
        for u in list(candidates):
            if u in controller.field_units:
                controller.field_units.remove(u)
                controller.graveyard.append(u)
                count += 1
                controller.units_sacrificed_this_turn += 1
        
        if resource == "coins":
            controller.coins += count * amount
        game.log("SACRIFICE_MANY", {"count": count, "resource": resource})
    return fn

def eff_if_sacrificed_count(min_count: int, effect_true):
    def fn(game, source, controller, **kwargs):
        if controller.units_sacrificed_this_turn >= min_count:
            effect_true(game, source, controller, **kwargs)
    return fn

def eff_deploy_graveyard_with_buffs(passives, subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
            
        if candidates:
            card = random.choice(candidates)
            controller.graveyard.remove(card)
            controller.field_units.append(card)
            for p in passives:
                if p not in card.passives:
                    card.passives.append(p)
            game.log("DEPLOY_GRAVEYARD_BUFF", {"card": card.name, "passives": [p.name for p in passives]})
    return fn

def eff_play_from_hand_free(subtype_name=None, card_type=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.hand]
        if card_type:
            candidates = [c for c in candidates if c.card_type == card_type]
        if subtype_name:
            candidates = [c for c in candidates if subtype_name.lower() in c.subtype.value.lower() or subtype_name.lower() in c.name.lower()]
            
        if candidates:
            card = random.choice(candidates)
            if card.card_type == CardType.UNIT:
                controller.hand.remove(card)
                controller.field_units.append(card)
                game.log("PLAY_FREE", {"card": card.name})
            elif card.card_type == CardType.RELIC:
                controller.hand.remove(card)
                controller.field_relics.append(card)
                game.log("PLAY_FREE", {"card": card.name})
    return fn

def eff_protect_allies_while_defending():
    def fn(game, source, controller, **kwargs):
        game.log("PROTECT_ALLIES", {"source": source.name})
    return fn

def eff_force_sacrifice(count: int):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        candidates = sorted(opponent.field_units, key=lambda u: u.cost)
        sacrificed = 0
        for u in candidates:
            if sacrificed >= count: break
            if u in opponent.field_units:
                opponent.field_units.remove(u)
                opponent.graveyard.append(u)
                sacrificed += 1
        game.log("FORCE_SACRIFICE", {"player": opponent.name, "count": sacrificed})
    return fn

def eff_return_target_hand(target_type="enemy_unit"):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target_type == "enemy_unit":
            targets = game.players[1 - _pidx(game, controller)].field_units
        elif target_type == "ally_unit":
            targets = [u for u in controller.field_units if u != source]
            
        if targets:
            t = random.choice(targets)
            if t in game.players[1 - _pidx(game, controller)].field_units:
                game.players[1 - _pidx(game, controller)].field_units.remove(t)
                game.players[1 - _pidx(game, controller)].hand.append(t)
            elif t in controller.field_units:
                controller.field_units.remove(t)
                controller.hand.append(t)
            game.log("RETURN_HAND", {"card": t.name})
    return fn

def eff_discard_to_draw(discard_count=1, draw_count=1):
    def fn(game, source, controller, **kwargs):
        if len(controller.hand) >= discard_count:
            to_discard = random.sample(controller.hand, discard_count)
            for c in to_discard:
                controller.hand.remove(c)
                controller.graveyard.append(c)
            
            for _ in range(draw_count):
                if controller.deck:
                    controller.hand.append(controller.deck.pop(0))
            game.log("DISCARD_DRAW", {"discard": discard_count, "draw": draw_count})
    return fn

def eff_pay_x_coins_draw_x_gain_2x_life():
    def fn(game, source, controller, **kwargs):
        x = controller.coins
        if x > 0:
            controller.coins = 0
            drawn = 0
            for _ in range(x):
                if controller.deck:
                    controller.hand.append(controller.deck.pop(0))
                    drawn += 1
            gain = 2 * x
            controller.life_points += gain
            game.log("PAY_X_COINS", {"x": x, "drawn": drawn, "life_gain": gain})
    return fn

def eff_look_top_add_hand(look=1, add=1):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        available = min(len(controller.deck), look)
        top_cards = controller.deck[:available]
        
        # Simple AI: Pick random 'add' cards
        to_add = random.sample(top_cards, min(len(top_cards), add))
        for c in to_add:
            controller.deck.remove(c)
            controller.hand.append(c)
        
        # Put rest back (random order or bottom - usually bottom in TCGs, but here we keep simple)
        # Let's say shuffle rest back or put on bottom. "Look at top 4" usually implies order matters or rest goes bottom.
        # Assuming rest goes to bottom for now.
        rest = [c for c in top_cards if c not in to_add]
        for c in rest:
            controller.deck.remove(c)
            controller.deck.append(c)
            
        game.log("LOOK_ADD", {"look": look, "add": add, "added": [c.name for c in to_add]})
    return fn

def eff_pod(cost_increase=1):
    def fn(game, source, controller, **kwargs):
        # Sacrifice self or another unit? Usually requires sacrificing a unit.
        # "Sacrifice unit to deploy..."
        candidates = controller.field_units
        if not candidates: return
        
        sac = random.choice(candidates)
        cost = sac.cost
        
        controller.field_units.remove(sac)
        controller.graveyard.append(sac)
        
        target_cost = cost + cost_increase
        # Search deck (usually deck, sometimes reserve? "deploy one...". Assuming deck/reserve depending on text, but standard is deck)
        # If text says "deploy from reserve", we'd use that. "deploy one" usually implies deck or hand or reserve.
        # Let's assume Reserve for "Pod" style effects if not specified, or Deck.
        # Given "Birthing Pod" fetches from library (Deck).
        # But this game has a Reserve.
        # Let's search Deck first.
        targets = [c for c in controller.deck if c.card_type == CardType.UNIT and c.cost == target_cost]
        if not targets:
            targets = [c for c in controller.reserve if c.card_type == CardType.UNIT and c.cost == target_cost]
            
        if targets:
            deploy = random.choice(targets)
            if deploy in controller.deck: controller.deck.remove(deploy)
            elif deploy in controller.reserve: controller.reserve.remove(deploy)
            
            controller.field_units.append(deploy)
            game.log("POD_EFFECT", {"sacrificed": sac.name, "deployed": deploy.name})
    return fn

def eff_reveal_top_deploy(look=1, deploy_count=1, cost_max=100):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        available = min(len(controller.deck), look)
        top_cards = controller.deck[:available]
        
        valid_targets = [c for c in top_cards if c.card_type == CardType.UNIT and c.cost <= cost_max]
        deployed = []
        
        if valid_targets:
            to_deploy = random.sample(valid_targets, min(len(valid_targets), deploy_count))
            for c in to_deploy:
                controller.deck.remove(c)
                controller.field_units.append(c)
                deployed.append(c)
                
        # Shuffle remaining back? Or discard? "reveal X ... deploy ... discard the rest"
        # Text says "discard the rest".
        remaining = [c for c in top_cards if c not in deployed]
        for c in remaining:
            if c in controller.deck: controller.deck.remove(c)
            controller.graveyard.append(c)
            
        game.log("REVEAL_DEPLOY", {"looked": look, "deployed": [c.name for c in deployed]})
    return fn

def eff_play_top_deck_free():
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        card = controller.deck[0]
        # "Erase top card ... play it for free"
        # Erase usually means remove from game (Exile). But here "play it".
        # So we move it from deck to stack/field.
        controller.deck.remove(card)
        
        if card.card_type == CardType.UNIT:
            controller.field_units.append(card)
        elif card.card_type == CardType.RELIC:
            controller.field_relics.append(card)
        game.log("PLAY_TOP_FREE", {"card": card.name})
    return fn

def eff_make_x_x_wurm_conditional_deploy(threshold=10):
    def fn(game, source, controller, **kwargs):
        # X is usually a variable. Here likely referencing some game state or mana?
        # "Make X/X Wurm token" usually implies X is defined elsewhere or is based on mana/lands.
        # But here X is seemingly unassigned.
        # Wait, if this is "X cost" card, X is cost.
        # But this is an effect.
        # Maybe X is the amount of coins spent? Or just a huge token?
        # Actually, maybe it depends on "X" in the cost of the card itself if it was a spell?
        # But these are Unit effects usually.
        # If it's a unit ability "Make X/X...", maybe X is mana paid?
        # Let's assume X = Coins for now, or X = Turn number?
        # Let's use Coins as X.
        x = controller.coins
        
        # Make X/X Token
        token = CardInstance(
            name=f"{x}/{x} Wurm Token",
            card_type=CardType.UNIT,
            subtype=CardSubtype.WURM,
            cost=0,
            base_attack=x,
            base_defense=x,
            passives=[],
            effects=[],
            is_token=True,
            is_unique=False
        )
        controller.field_units.append(token)
        
        if x >= threshold:
            # Deploy Wurm from reserve
            wurms = [c for c in controller.reserve if c.subtype == CardSubtype.WURM]
            if wurms:
                w = random.choice(wurms)
                controller.reserve.remove(w)
                controller.field_units.append(w)
        
        game.log("MAKE_X_WURM", {"x": x})
    return fn

def eff_x_counters_all_x_life_swing():
    def fn(game, source, controller, **kwargs):
        # "Put X power counters on each ally then put X weak counters on each enemy. Gain X life, opponent loses X life."
        # What is X?
        # Likely Coins again? Or maybe it's a variable cost ability?
        # If it's a card text "Pay X coins...", we handled that.
        # If it's just "Put X...", X must be defined.
        # Maybe X is the number of units?
        # Let's assume X = Coins for now as it's the main resource.
        x = controller.coins
        
        # Allies
        for u in controller.field_units:
            u.counters['power'] = u.counters.get('power', 0) + x
            
        # Enemies
        opponent = game.players[1 - _pidx(game, controller)]
        for u in opponent.field_units:
            u.counters['weak'] = u.counters.get('weak', 0) + x
            
        controller.life_points += x
        opponent.life_points -= x
        
        game.log("X_COUNTERS_SWING", {"x": x})
    return fn

def eff_gifts_ungiven_reserve():
    def fn(game, source, controller, **kwargs):
        # "Select 3 from reserve. Opponent picks 1 to discard. Add other 2 to hand."
        if len(controller.reserve) < 3: return
        
        candidates = random.sample(controller.reserve, 3)
        # Opponent picks 1 to discard (Random for AI)
        to_discard = random.choice(candidates)
        
        candidates.remove(to_discard)
        # Discard the one (move to graveyard?) - Reserve usually doesn't go to graveyard easily, but "discard" implies graveyard.
        if to_discard in controller.reserve:
            controller.reserve.remove(to_discard)
            controller.graveyard.append(to_discard)
            
        for c in candidates:
            if c in controller.reserve:
                controller.reserve.remove(c)
                controller.hand.append(c)
                
        game.log("GIFTS_RESERVE", {"discarded": to_discard.name, "added": [c.name for c in candidates]})
    return fn

def eff_sacrifice_subtype_reward(subtype, count, reward_type, amount):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u.subtype == subtype]
        if len(candidates) >= count:
            to_sac = random.sample(candidates, count)
            for u in to_sac:
                if u in controller.field_units:
                    controller.field_units.remove(u)
                    controller.graveyard.append(u)
            
            # Reward
            if reward_type == 'coins':
                controller.coins += amount
            elif reward_type == 'counters':
                # Assume on self if source on field, else random ally?
                # Usually source is the one with the effect.
                if source in controller.field_units:
                    source.counters['power'] = source.counters.get('power', 0) + amount
                else:
                    # Fallback to random ally
                    if controller.field_units:
                        t = random.choice(controller.field_units)
                        t.counters['power'] = t.counters.get('power', 0) + amount
            elif reward_type == 'life_swing':
                controller.life_points += amount
                pidx = 0 if game.players[0] is controller else 1
                game.players[1 - pidx].life_points -= amount
            elif reward_type == 'draw':
                for _ in range(amount):
                    if controller.deck: controller.hand.append(controller.deck.pop(0))
            elif reward_type == 'deploy_graveyard':
                # Deploy 'amount' units from graveyard (amount usually 1)
                eff_deploy_from_graveyard()(game, source, controller, **kwargs)
                
            game.log("SACRIFICE_REWARD", {"subtype": subtype.name, "count": count, "reward": reward_type})
    return fn

def eff_opp_discard_sac_lose(d_count=1, s_count=1, l_count=1):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        
        # Discard
        if len(opponent.hand) > 0:
            actual_d = min(len(opponent.hand), d_count)
            discards = random.sample(opponent.hand, actual_d)
            for c in discards:
                opponent.hand.remove(c)
                opponent.graveyard.append(c)
                
        # Sacrifice
        eff_force_sacrifice(s_count)(game, source, controller, **kwargs)
        
        # Lose Life
        opponent.life_points -= l_count
        
        game.log("OPP_DISCARD_SAC_LOSE", {"discard": d_count, "sac": s_count, "lose": l_count})
    return fn

def eff_erase_all_enemies():
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        # Erase usually means exile (remove from game). 
        # Here we'll just remove them from field (and maybe not graveyard? "Erase" usually implies gone forever)
        # But for simplicity, let's just clear the field.
        # If "Erase" means Exile, we shouldn't put in graveyard.
        # Let's assume removed from game.
        count = len(opponent.field_units)
        opponent.field_units.clear()
        game.log("ERASE_ALL_ENEMIES", {"count": count})
    return fn

def eff_wrath_and_reanimate():
    def fn(game, source, controller, **kwargs):
        # Destroy all units
        all_units = controller.field_units + game.players[1 - _pidx(game, controller)].field_units
        for u in all_units:
            if u in controller.field_units:
                controller.field_units.remove(u)
                controller.graveyard.append(u)
            elif u in game.players[1 - _pidx(game, controller)].field_units:
                game.players[1 - _pidx(game, controller)].field_units.remove(u)
                game.players[1 - _pidx(game, controller)].graveyard.append(u)
        
        # Deploy from each graveyard
        eff_deploy_from_graveyard()(game, source, controller, **kwargs)
        # Opponent reanimate? "from each graveyard". Usually means each player deploys one.
        # We need to trigger opponent deploy too.
        opponent = game.players[1 - _pidx(game, controller)]
        opp_cands = [c for c in opponent.graveyard if c.card_type == CardType.UNIT]
        if opp_cands:
            c = random.choice(opp_cands)
            opponent.graveyard.remove(c)
            opponent.field_units.append(c)
            
        game.log("WRATH_REANIMATE", {})
    return fn

def eff_deploy_reserve_pay_kicker():
    def fn(game, source, controller, **kwargs):
        # Deploy from reserve
        cands = [c for c in controller.reserve if c.card_type == CardType.UNIT]
        if cands:
            c = random.choice(cands)
            controller.reserve.remove(c)
            controller.field_units.append(c)
            
            # Option to pay extra for 2nd (Kicker)
            # Simple AI: if have enough coins, pay it.
            # Assuming cost is like 3 coins? Or "pay extra" implies specific cost.
            # Let's assume cost is c.cost.
            if controller.coins >= c.cost and cands:
                # Find another
                c2 = random.choice([x for x in controller.reserve if x != c and x.card_type == CardType.UNIT])
                if c2:
                    controller.coins -= c.cost # Pay cost
                    controller.reserve.remove(c2)
                    controller.field_units.append(c2)
                    game.log("DEPLOY_RESERVE_KICKER", {"first": c.name, "second": c2.name})
            else:
                game.log("DEPLOY_RESERVE", {"card": c.name})
    return fn

def eff_closure_low_resources_reward():
    def fn(game, source, controller, **kwargs):
        # "Closure checks for low hand/units/attacks to give draw/angel/counters."
        # Low Hand (<2?) -> Draw 1
        if len(controller.hand) < 2:
            if controller.deck: controller.hand.append(controller.deck.pop(0))
            
        # Low Units (<2?) -> Make Angel (Guardian Angel?) or Counter
        if len(controller.field_units) < 2:
             eff_make_token('Guardian Angel', CardSubtype.ANGEL, 4, 4, [PassiveEffect.FLY])(game, source, controller, **kwargs)
        
        # Low Attacks? (Hard to track without state)
        # Assuming just the above two.
        game.log("CLOSURE_REWARD", {})
    return fn

def eff_cleanse_enemies_life_swing():
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        count = 0
        for u in opponent.field_units:
            # Remove counters
            u.counters.clear()
            # Remove status
            u.status_effects.clear()
            count += 1
            
        if count > 0:
            controller.life_points += count
            opponent.life_points -= count
        game.log("CLEANSE_SWING", {"count": count})
    return fn

def eff_status_multi_target(count=1, statuses=None):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        targets = opponent.field_units
        if not targets: return
        
        # Pick up to 'count' targets
        actual_count = min(len(targets), count)
        chosen = random.sample(targets, actual_count)
        
        opts = statuses or [StatusEffect.POISONED] # Default
        
        for u in chosen:
            s = random.choice(opts)
            if s not in u.status_effects:
                u.status_effects.append(s)
            game.log("STATUS_MULTI", {"card": u.name, "status": s.name})
    return fn

def eff_graveyard_to_hand(target_type="unit"):
    def fn(game, source, controller, **kwargs):
        cands = [c for c in controller.graveyard]
        if target_type == "unit":
            cands = [c for c in cands if c.card_type == CardType.UNIT]
            
        if cands:
            c = random.choice(cands)
            controller.graveyard.remove(c)
            controller.hand.append(c)
            game.log("GRAVEYARD_TO_HAND", {"card": c.name})
    return fn

def eff_make_tokens_conditional(token_name, subtype, atk, def_val, passives, count_normal, count_cond, condition_type):
    def fn(game, source, controller, **kwargs):
        # Placeholder condition check - default to normal count
        count = count_normal
        if condition_type == 'not_hired':
            # Logic for "if not hired" (e.g. if cost paid == 0)
            pass 
        
        for _ in range(count):
            eff_make_token(token_name, subtype, atk, def_val, passives)(game, source, controller, **kwargs)
    return fn

def eff_add_counters_conditional(count_normal, count_cond, condition_type):
    def fn(game, source, controller, **kwargs):
        count = count_normal
        eff_add_counter('power', count, target='self')(game, source, controller, **kwargs)
    return fn

def eff_check_unit_count_action(action_type):
    def fn(game, source, controller, **kwargs):
        n = len(controller.field_units)
        if n >= 10 and 'win' in action_type:
            game.winner = _pidx(game, controller)
            game.log("WIN_CONDITION_MET", {"reason": "unit_count_10"})
        elif n >= 5 and 'destroy' in action_type:
            eff_destroy_target('enemy_unit')(game, source, controller, **kwargs)
        elif n >= 3 and 'draw' in action_type:
             eff_draw(1)(game, source, controller, **kwargs)
    return fn

def eff_search_top_deck(n, criteria):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        available = min(len(controller.deck), n)
        top = controller.deck[:available]
        candidates = []
        for c in top:
            if criteria == 'attack_effect' and any(e.trigger == TriggerType.ATTACK for e in c.effects):
                candidates.append(c)
            elif criteria == 'enter_effect' and any(e.trigger == TriggerType.ENTER for e in c.effects):
                candidates.append(c)
        
        if candidates:
            chosen = random.choice(candidates)
            if chosen in controller.deck:
                controller.deck.remove(chosen)
                controller.hand.append(chosen)
            game.log("SEARCH_TOP_DECK", {"criteria": criteria, "found": chosen.name})
            random.shuffle(controller.deck)
    return fn

def eff_graveyard_to_deck_bottom():
    def fn(game, source, controller, **kwargs):
        if controller.graveyard:
            c = random.choice(controller.graveyard)
            controller.graveyard.remove(c)
            controller.deck.append(c)
            game.log("GRAVEYARD_TO_BOTTOM", {"card": c.name})
    return fn

def eff_opp_discard_lose(n_discard, n_life):
    def fn(game, source, controller, **kwargs):
        opp = game.players[1 - _pidx(game, controller)]
        if opp.hand:
            actual = min(len(opp.hand), n_discard)
            discards = random.sample(opp.hand, actual)
            for c in discards:
                opp.hand.remove(c)
                opp.graveyard.append(c)
        opp.life_points -= n_life
        game.log("OPP_DISCARD_LOSE", {"discard": n_discard, "lose": n_life})
    return fn

def eff_opp_sacrifice_lose(n_sac, n_life):
    def fn(game, source, controller, **kwargs):
        opp = game.players[1 - _pidx(game, controller)]
        eff_force_sacrifice(n_sac)(game, source, controller, **kwargs)
        opp.life_points -= n_life
        game.log("OPP_SACRIFICE_LOSE", {"sac": n_sac, "lose": n_life})
    return fn

def eff_each_player_discard(n):
    def fn(game, source, controller, **kwargs):
        for p in game.players:
            if p.hand:
                actual = min(len(p.hand), n)
                discards = random.sample(p.hand, actual)
                for c in discards:
                    p.hand.remove(c)
                    p.graveyard.append(c)
        game.log("EACH_PLAYER_DISCARD", {"count": n})
    return fn

def eff_status_all_enemies(status):
    def fn(game, source, controller, **kwargs):
        opp = game.players[1 - _pidx(game, controller)]
        for u in opp.field_units:
            if status not in u.status_effects:
                u.status_effects.append(status)
        game.log("STATUS_ALL_ENEMIES", {"status": status.name})
    return fn

def eff_gain_resource_per_enemy_destroyed(resource):
    def fn(game, source, controller, **kwargs):
        count = 0 # Placeholder for turn_stats
        if resource == 'coins':
            controller.coins += count
        game.log("GAIN_RESOURCE_PER_DESTROYED", {"count": count})
    return fn

def eff_deploy_from_hand_free():
    def fn(game, source, controller, **kwargs):
        units = [c for c in controller.hand if c.card_type == CardType.UNIT]
        if units:
            c = random.choice(units)
            controller.hand.remove(c)
            controller.field_units.append(c)
            game.log("DEPLOY_HAND_FREE", {"card": c.name})
    return fn

def eff_sacrifice_to_deploy_reserve():
    def fn(game, source, controller, **kwargs):
        if controller.field_units:
            sac = random.choice(controller.field_units)
            controller.field_units.remove(sac)
            controller.graveyard.append(sac)
            res_units = [c for c in controller.reserve if c.card_type == CardType.UNIT]
            if res_units:
                d = random.choice(res_units)
                controller.reserve.remove(d)
                controller.field_units.append(d)
                game.log("SAC_DEPLOY_RESERVE", {"sac": sac.name, "deploy": d.name})
    return fn

def eff_reveal_deploy_cost_x():
    def fn(game, source, controller, **kwargs):
        x = source.cost
        if controller.deck:
            available = min(len(controller.deck), x)
            top = controller.deck[:available]
            deployed = []
            for c in top:
                controller.deck.remove(c)
                if c.card_type == CardType.UNIT and c.cost <= x:
                    controller.field_units.append(c)
                    deployed.append(c)
                else:
                    controller.graveyard.append(c)
            game.log("REVEAL_X_DEPLOY", {"x": x, "deployed": [c.name for c in deployed]})
    return fn

def eff_if_attack_count(min_count, effect):
    def fn(game, source, controller, **kwargs):
        attacks = game.turn_stats.get('attacks', 0)
        if attacks >= min_count:
             effect(game, source, controller, **kwargs)
    return fn

def eff_reserve_to_hand(count):
    def fn(game, source, controller, **kwargs):
        if controller.reserve:
            cands = random.sample(controller.reserve, min(len(controller.reserve), count))
            for c in cands:
                controller.reserve.remove(c)
                controller.hand.append(c)
            game.log("RESERVE_TO_HAND", {"cards": [c.name for c in cands]})
    return fn

def eff_generic(desc: str):
    def fn(game, source, controller, **kwargs):
        game.log("GENERIC_EFFECT", {"description": desc, "source": source.name})
    return fn

def eff_repeat(n: int, factory_fn):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            factory_fn(game, source, controller, **kwargs)
    return fn

def eff_draw(n: int):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            controller.draw()
            game.log("DRAW", {"player": controller.name, "amount": 1})
    return fn

def eff_draw_until(n: int):
    def fn(game, source, controller, **kwargs):
        while len(controller.hand) < n:
            if not controller.deck: break
            controller.draw()
        game.log("DRAW_UNTIL", {"player": controller.name, "target": n})
    return fn

def eff_gain_coins(n: int):
    def fn(game, source, controller, **kwargs):
        controller.coins += n
        game.log("GAIN_COINS", {"player": controller.name, "amount": n})
    return fn

def eff_mill(n: int):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            if controller.deck:
                card = controller.deck.pop(0)
                controller.graveyard.append(card)
                game.log("MILL", {"player": controller.name, "card": card.name})
    return fn

def eff_discard_target(n: int = 1, target: str = "self", random_discard: bool = False):
    def fn(game, source, controller, **kwargs):
        players = []
        if target == "self":
            players = [controller]
        elif target == "opponent":
            players = [game.players[1 - _pidx(game, controller)]]
        elif target == "both":
            players = game.players
        
        for p in players:
            if not p.hand: continue
            is_random = random_discard or (p is not controller)
            
            if is_random:
                count = min(len(p.hand), n)
                to_discard = random.sample(p.hand, count)
                for card in to_discard:
                    p.hand.remove(card)
                    p.graveyard.append(card)
                    game.log("DISCARD", {"player": p.name, "card": card.name, "random": True})
            else:
                count = min(len(p.hand), n)
                to_discard = random.sample(p.hand, count) # Simplified to random for now
                for card in to_discard:
                    p.hand.remove(card)
                    p.graveyard.append(card)
                    game.log("DISCARD", {"player": p.name, "card": card.name, "random": True})
    return fn

def eff_damage_target(amount: int):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        opponent.life_points -= amount
        opponent.life_lost_this_turn += amount
        game.log("DAMAGE", {"player": opponent.name, "amount": amount, "source": source.name})
    return fn

def eff_damage_target_unit(amount: int):
    def fn(game, source, controller, **kwargs):
        # Simplify: Random enemy unit
        opponent = game.players[1 - _pidx(game, controller)]
        if opponent.field_units:
            target = random.choice(opponent.field_units)
            target.damage_taken += amount
            game.log("DAMAGE_UNIT", {"target": target.name, "amount": amount})
    return fn

def eff_damage_self(amount: int):
    def fn(game, source, controller, **kwargs):
        controller.life_points -= amount
        controller.life_lost_this_turn += amount
        game.log("DAMAGE", {"player": controller.name, "amount": amount})
    return fn

def eff_damage_all_players(amount: int):
    def fn(game, source, controller, **kwargs):
        for p in game.players:
            p.life_points -= amount
            p.life_lost_this_turn += amount
            game.log("DAMAGE", {"player": p.name, "amount": amount})
    return fn

def eff_reserve_to_top_deck(count: int = 1):
    def fn(game, source, controller, **kwargs):
        for _ in range(count):
            if controller.reserve:
                # Random choice for simplicity as user interaction is complex
                card = random.choice(controller.reserve)
                controller.reserve.remove(card)
                controller.deck.insert(0, card)
                game.log("RESERVE_TO_TOP", {"player": controller.name, "card": card.name})
    return fn

def eff_send_enemy_top_deck():
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        if opponent.field_units:
            target = random.choice(opponent.field_units)
            opponent.field_units.remove(target)
            # If it's a token, it vanishes (standard TCG rule), but here we might just not put it in deck
            if not target.is_token:
                opponent.deck.insert(0, target)
                game.log("BOUNCE_TOP", {"target": target.name})
            else:
                game.log("BOUNCE_TOKEN_DESTROY", {"target": target.name})
    return fn

def eff_heal_self(amount: int):
    def fn(game, source, controller, **kwargs):
        controller.life_points += amount
        game.log("HEAL", {"player": controller.name, "amount": amount})
    return fn
    
def eff_make_token(name, subtype, atk, def_val, passives=None):
    def fn(game, source, controller, **kwargs):
        p_list = passives or []
        token = CardInstance(
            name=name,
            card_type=CardType.UNIT,
            subtype=subtype,
            cost=0,
            base_attack=atk,
            base_defense=def_val,
            passives=p_list,
            effects=[],
            is_token=True,
            is_unique=False
        )
        controller.field_units.append(token)
        game.log("MAKE_TOKEN", {"player": controller.name, "token": name})
    return fn

def eff_buff_target(atk, def_val, keywords=None, target="self"):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target == "self":
            targets = [source]
        elif target == "another":
            targets = [u for u in controller.field_units if u != source]
        elif target == "all_allies":
            targets = controller.field_units
        elif target == "all_allies_except_self":
            targets = [u for u in controller.field_units if u != source]
        elif target == "all_tokens":
            targets = [u for u in controller.field_units if u.is_token]
        
        # Simplify: if target is "another" and multiple exist, choose random
        if target == "another" and len(targets) > 0:
            targets = [random.choice(targets)]

        for t in targets:
            t.current_attack += atk
            t.current_defense += def_val
            if keywords:
                for k in keywords:
                    if k not in t.passives:
                        t.passives.append(k)
            game.log("BUFF", {"card": t.name, "atk": atk, "def": def_val})
    return fn

def eff_add_status_target(status, target_type="enemy_unit"):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        targets = []
        if target_type == "enemy_unit":
            targets = opponent.field_units
        elif target_type == "all_enemies":
            targets = opponent.field_units
        
        if targets:
            if target_type == "enemy_unit":
                t = random.choice(targets)
                if status not in t.status_effects:
                    t.status_effects.append(status)
                game.log("STATUS", {"card": t.name, "status": status.name})
            else:
                for t in targets:
                    if status not in t.status_effects:
                        t.status_effects.append(status)
                    game.log("STATUS", {"card": t.name, "status": status.name})
    return fn

def eff_add_counter(counter_type: str, amount: int, target: str = "self", subtype=None):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target == "self":
            targets = [source]
        elif target == "another":
            targets = [u for u in controller.field_units if u != source]
        elif target == "all_allies":
            targets = controller.field_units
        elif target == "all_allies_except_self":
            targets = [u for u in controller.field_units if u != source]
        elif target == "enemy":
            opponent = game.players[1 - _pidx(game, controller)]
            if opponent.field_units:
                targets = [random.choice(opponent.field_units)] 
        
        if subtype:
            targets = [t for t in targets if t.subtype == subtype]
            
        if target == "another" and len(targets) > 0:
            targets = [random.choice(targets)]
            
        for t in targets:
            t.counters[counter_type] = t.counters.get(counter_type, 0) + amount
            if counter_type == "power":
                t.current_attack += amount
                t.current_defense += amount
            elif counter_type == "weak":
                t.current_attack = max(0, t.current_attack - amount)
                t.current_defense = max(0, t.current_defense - amount)
            game.log("ADD_COUNTER", {"card": t.name, "type": counter_type, "amount": amount})
    return fn

def eff_immune_status_weak():
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            u.immune_status = True
            u.immune_weak = True
        game.log("IMMUNE_STATUS_WEAK", {"player": controller.name})
    return fn

def eff_no_max_hand_win_empty():
    def fn(game, source, controller, **kwargs):
        controller.no_max_hand = True
        controller.win_on_empty_deck = True
        game.log("NO_MAX_HAND_WIN_EMPTY", {"player": controller.name})
    return fn

def eff_buff_equipped_per_hand(atk_base, def_base):
    def fn(game, source, controller, **kwargs):
        bonus = len(controller.hand)
        source.current_attack += bonus
        source.current_defense += bonus
        game.log("BUFF_PER_HAND", {"card": source.name, "amount": bonus})
    return fn


def eff_sacrifice_unit_cost(count=1, min_cost=0):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source and u.cost >= min_cost]
        if len(candidates) >= count:
            to_sac = random.sample(candidates, count)
            for u in to_sac:
                if u in controller.field_units:
                    controller.field_units.remove(u)
                    controller.graveyard.append(u)
                    game.log("SACRIFICE_COST", {"player": controller.name, "card": u.name, "min_cost": min_cost})
        else:
            # Failed to sacrifice - punishment? or just fizzle?
            # Usually strict requirement implies negative consequence if failed or unable to cast.
            pass
    return fn

def eff_grant_passive_subtype(subtype, passives_list):
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            if u.subtype == subtype:
                for p in passives_list:
                    if p not in u.passives:
                        u.passives.append(p)
        game.log("GRANT_PASSIVE_SUBTYPE", {"subtype": subtype.name, "passives": [p.name for p in passives_list]})
    return fn

def eff_add_counter_may_sacrifice(counter_type, resource, amount):
    def fn(game, source, controller, **kwargs):
        # Add counter
        source.counters[counter_type] = source.counters.get(counter_type, 0) + 1
        game.log("ADD_COUNTER", {"card": source.name, "type": counter_type, "amount": 1})
        
        # May sacrifice
        # AI Logic: Randomly decide 50/50? Or always if resource needed?
        if random.choice([True, False]):
            if source in controller.field_units:
                controller.field_units.remove(source)
                controller.graveyard.append(source)
                if resource == 'coins':
                    controller.coins += amount
                game.log("SACRIFICE_REWARD", {"card": source.name, "resource": resource, "amount": amount})
    return fn

def eff_sacrifice_unit(count: int = 1, target: str = "self_choice"):
    def fn(game, source, controller, **kwargs):
        candidates = []
        if target == "self_choice":
            candidates = controller.field_units
        elif target == "another":
            candidates = [u for u in controller.field_units if u != source]
        
        if len(candidates) >= count:
            to_sac = random.sample(candidates, count)
            for u in to_sac:
                if u in controller.field_units:
                    controller.field_units.remove(u)
                    controller.graveyard.append(u)
                    game.log("SACRIFICE", {"player": controller.name, "card": u.name})
    return fn

def eff_force_sacrifice_target(target="opponent"):
    def fn(game, source, controller, **kwargs):
        p = game.players[1 - _pidx(game, controller)] if target == "opponent" else controller
        if p.field_units:
            u = random.choice(p.field_units)
            p.field_units.remove(u)
            p.graveyard.append(u)
            game.log("FORCE_SACRIFICE", {"player": p.name, "card": u.name})
    return fn

def eff_destroy_target(type_str):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        targets = []
        
        # Determine potential targets based on type_str
        if type_str == 'enemy_unit':
            targets = list(opponent.field_units)
        elif type_str == 'ally_unit':
            targets = [u for u in controller.field_units if u != source]
        elif type_str == 'any_unit':
            targets = list(opponent.field_units) + [u for u in controller.field_units if u != source]
        elif type_str == 'all_enemies':
            targets = list(opponent.field_units)
        elif type_str == 'all_allies':
            targets = [u for u in controller.field_units if u != source]
        elif type_str == 'all_units':
            targets = list(opponent.field_units) + [u for u in controller.field_units if u != source]
        elif type_str == 'relic' or type_str == 'target_relic':
             pass # Relic logic placeholder
        elif type_str == 'unit': # Fallback for legacy calls
             targets = list(opponent.field_units)

        # Execute destruction
        if "all" in type_str:
            # Destroy all found
            count = 0
            for t in targets:
                if t in controller.field_units:
                     controller.field_units.remove(t)
                     controller.graveyard.append(t)
                     count += 1
                elif t in opponent.field_units:
                     opponent.field_units.remove(t)
                     opponent.graveyard.append(t)
                     count += 1
            game.log("DESTROY_ALL", {"type": type_str, "count": count})
        else:
            # Destroy one target (random for now)
            if targets:
                t = random.choice(targets)
                if t in controller.field_units:
                     controller.field_units.remove(t)
                     controller.graveyard.append(t)
                elif t in opponent.field_units:
                     opponent.field_units.remove(t)
                     opponent.graveyard.append(t)
                game.log("DESTROY", {"card": t.name})
    return fn


def eff_scry(n: int):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        game.log("SCRY", {"player": controller.name, "amount": n})
    return fn

def eff_gain_control_target(target_type: str, max_cost: int = 100):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        valid_targets = []
        if target_type == "enemy_unit":
            valid_targets = [u for u in opponent.field_units if u.cost <= max_cost]
        
        if valid_targets:
            # Simplify: Steal random valid target
            target = random.choice(valid_targets)
            opponent.field_units.remove(target)
            controller.field_units.append(target)
            target.owner_index = _pidx(game, controller) # Effectively change control
            game.log("CONTROL_CHANGE", {"unit": target.name, "new_controller": controller.name})
    return fn

def eff_buff_all_allies(subtype, atk, def_val, passives):
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            # Apply to all matching allies (including self if matches)
            if subtype is None or u.subtype == subtype or (isinstance(subtype, str) and subtype == "None"):
                u.current_attack += atk
                u.current_defense += def_val
                for p in passives:
                    if p not in u.passives:
                        u.passives.append(p)
        game.log("BUFF_ALLIES", {"player": controller.name, "atk": atk, "def": def_val})
    return fn

def eff_deck_to_reserve(n: int):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            if controller.deck:
                card = controller.deck.pop(0)
                controller.reserve.append(card)
                game.log("DECK_TO_RESERVE", {"player": controller.name, "card": card.name})
    return fn

def eff_return_self_hand():
    def fn(game, source, controller, **kwargs):
        zone = None
        if source in controller.field_units:
            controller.field_units.remove(source)
            zone = "field"
        elif source in controller.graveyard:
            controller.graveyard.remove(source)
            zone = "graveyard"
        
        if zone:
            controller.hand.append(source)
            game.log("RETURN_HAND", {"card": source.name})
    return fn

def eff_if_control_subtype(subtype, min_count, effect_if_true):
    def fn(game, source, controller, **kwargs):
        count = sum(1 for u in controller.field_units if u.subtype == subtype)
        if count >= min_count:
            effect_if_true(game, source, controller, **kwargs)
    return fn

def eff_deploy_graveyard_pay_life(subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        
        if candidates:
            card = random.choice(candidates)
            cost = card.cost
            controller.graveyard.remove(card)
            controller.field_units.append(card)
            controller.life_points -= cost
            game.log("DEPLOY_GRAVEYARD_PAY_LIFE", {"player": controller.name, "card": card.name, "life_loss": cost})
    return fn

def eff_deploy_from_graveyard(cost_max=100, subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        
        if candidates:
            card = random.choice(candidates)
            controller.graveyard.remove(card)
            controller.field_units.append(card)
            game.log("DEPLOY_GRAVEYARD", {"player": controller.name, "card": card.name})
    return fn

def eff_deploy_from_hand(cost_max=100):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.hand if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if candidates:
            card = random.choice(candidates)
            controller.hand.remove(card)
            controller.field_units.append(card)
            game.log("DEPLOY_HAND", {"player": controller.name, "card": card.name})
    return fn

def eff_search_reserve_hand(subtype=None, cost_max=100):
    def fn(game, source, controller, **kwargs):
        candidates = controller.reserve
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        if cost_max < 100:
            candidates = [c for c in candidates if c.cost <= cost_max]
        
        if candidates:
            card = random.choice(candidates)
            controller.reserve.remove(card)
            controller.hand.append(card)
            game.log("SEARCH_RESERVE", {"player": controller.name, "card": card.name})
    return fn

def eff_deploy_from_reserve(cost_max=100, subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.reserve if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        
        if candidates:
            card = random.choice(candidates)
            controller.reserve.remove(card)
            controller.field_units.append(card)
            game.log("DEPLOY_RESERVE", {"player": controller.name, "card": card.name})
    return fn

def eff_erase_graveyard(n: int, subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = controller.graveyard
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        
        count = min(len(candidates), n)
        if count > 0:
            to_erase = random.sample(candidates, count)
            for c in to_erase:
                controller.graveyard.remove(c)
                game.log("ERASE_GRAVEYARD", {"player": controller.name, "card": c.name})
    return fn

def eff_return_target_hand_enemy():
    def fn(game, source, controller, **kwargs):
        pidx = 0 if game.players[0] is controller else 1
        opponent = game.players[1 - pidx]
        if opponent.field_units:
            t = random.choice(opponent.field_units)
            opponent.field_units.remove(t)
            opponent.hand.append(t)
            game._add_combat_msg(f"{t.name} bounced to hand")
    return fn

def eff_if_lost_life_turn(effect_true):
    def fn(game, source, controller, **kwargs):
        # Assuming game tracks this or we check history
        if getattr(controller, "life_lost_this_turn", False):
             effect_true(game, source, controller, **kwargs)
    return fn

def eff_foreach_graveyard(subtype, effect_per_card):
    def fn(game, source, controller, **kwargs):
        count = 0
        for c in controller.graveyard:
            if c.subtype == subtype:
                count += 1
        
        for _ in range(count):
            effect_per_card(game, source, controller, **kwargs)
    return fn

def eff_deploy_self():
    def fn(game, source, controller, **kwargs):
        # Determine current zone
        zone = None
        if source in controller.hand:
            controller.hand.remove(source)
            zone = "hand"
        elif source in controller.graveyard:
            controller.graveyard.remove(source)
            zone = "graveyard"
        elif source in controller.reserve:
            controller.reserve.remove(source)
            zone = "reserve"
            
        if zone:
            controller.field_units.append(source)
            game.log("DEPLOY_SELF", {"player": controller.name, "card": source.name, "from": zone})
    return fn

def eff_erase_top_deck(n: int):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            if controller.deck:
                card = controller.deck.pop(0)
                # Erase means remove from game, so not adding to graveyard
                game.log("ERASE_DECK", {"player": controller.name, "card": card.name})
    return fn

def eff_foreach_ally(subtype, effect_per_card):
    def fn(game, source, controller, **kwargs):
        count = 0
        for u in controller.field_units:
            if u.subtype == subtype:
                count += 1
        
        for _ in range(count):
            effect_per_card(game, source, controller, **kwargs)
    return fn

def eff_scry_complex(n: int):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        # Logic to look at top N and move to top/bottom
        # Simplified: just log for now, or move top to bottom randomly?
        # A real implementation would ask user.
        # For AI/Auto: 50% chance to keep, 50% to bottom?
        # Let's just log "Scry" and maybe move 1 to bottom if it's bad?
        # We don't have "bad" definition.
        # Just Log.
        game.log("SCRY", {"player": controller.name, "amount": n})
    return fn

def eff_pay_life_draw(life_cost: int, draw_count: int):
    def fn(game, source, controller, **kwargs):
        if controller.life_points > life_cost:
            controller.life_points -= life_cost
            controller.life_lost_this_turn += life_cost
            for _ in range(draw_count):
                controller.draw()
            game.log("PAY_LIFE_DRAW", {"player": controller.name, "cost": life_cost, "draw": draw_count})
    return fn

def eff_exhaust_target(target_type: str = "another"):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target_type == "another":
            targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        
        if targets:
            t = random.choice(targets)
            t.activated_this_turn = True
            game.log("EXHAUST", {"card": t.name})
            return True # Success
        return False
    return fn

def eff_exhaust_gain_resource(target_type: str, resource: str, amount: int):
    def fn(game, source, controller, **kwargs):
        targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        if targets:
            t = random.choice(targets)
            t.activated_this_turn = True
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                 for _ in range(amount): controller.draw()
            game.log("EXHAUST_GAIN", {"card": t.name, "resource": resource, "amount": amount})
    return fn

def eff_sacrifice_gain_resource(amount: int, resource: str):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source]
        if candidates:
            u = random.choice(candidates)
            controller.field_units.remove(u)
            controller.graveyard.append(u)
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                 for _ in range(amount): controller.draw()
            game.log("SACRIFICE_GAIN", {"card": u.name, "resource": resource, "amount": amount})
    return fn

def eff_static_debuff_enemies(atk_penalty, def_penalty):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        for u in opponent.field_units:
             u.current_attack = max(0, u.current_attack - atk_penalty)
             u.current_defense = max(0, u.current_defense - def_penalty)
        game.log("DEBUFF_ENEMIES", {"atk": atk_penalty, "def": def_penalty})
    return fn

def eff_while_control_buff_self(subtype_str, atk, def_val):
    def fn(game, source, controller, **kwargs):
        has_subtype = any(u.subtype.value == subtype_str and u != source for u in controller.field_units)
        if has_subtype:
            source.current_attack += atk
            source.current_defense += def_val
            game.log("CONDITIONAL_BUFF", {"card": source.name})
    return fn

def eff_give_subtype_passive(subtype, passive_enum):
    def fn(game, source, controller, **kwargs):
        targets = [u for u in controller.field_units if u.subtype == subtype]
        for t in targets:
            if passive_enum not in t.passives:
                t.passives.append(passive_enum)
    return fn

def eff_damage_scaling(base_amount, scaling_factor, source_type, target_type):
    def fn(game, source, controller, **kwargs):
        count = 0
        if source_type == 'all_units':
            # Count all units on board
            count = len(game.players[0].field_units) + len(game.players[1].field_units)
        elif source_type == 'all_allies':
            count = len(controller.field_units)
        
        damage = base_amount + (count * scaling_factor)
        
        targets = []
        if target_type == 'enemy_unit':
             opponent = game.players[1 - _pidx(game, controller)]
             if opponent.field_units:
                 targets = [random.choice(opponent.field_units)]
        
        for t in targets:
            t.damage_taken += damage
            game.log("DAMAGE_SCALING", {"target": t.name, "amount": damage, "count": count})
    return fn

def eff_reveal_top_and_add_to_hand(count=1):
    def fn(game, source, controller, **kwargs):
        for _ in range(count):
            if controller.deck:
                card = controller.deck.pop(0)
                controller.hand.append(card)
                game.log("REVEAL_ADD", {"player": controller.name, "card": card.name})
    return fn

def eff_draw_per_coins_spent(amount=1, per_coins=3):
    def fn(game, source, controller, **kwargs):
        # Placeholder as tracking coins spent is not implemented
        # Assume 0 or implement simple tracking if possible
        spent = getattr(controller, 'coins_spent_this_turn', 0)
        draws = (spent // per_coins) * amount
        if draws > 0:
            for _ in range(draws):
                controller.draw()
            game.log("DRAW_COINS", {"player": controller.name, "amount": draws, "spent": spent})
    return fn

# --- Card Definitions ---

ALL_CARDS = []

ALL_CARDS.append(CardTemplate(
    name="Grey Digger Rat",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_mill(3), description='Dig 3'), Effect(trigger=TriggerType.DEATH, behavior=eff_mill(3), description='Dig 3')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Black Digger Rat",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_mill(3), description='Dig 3')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Forager Rat",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEFEND, behavior=eff_composite([eff_draw(1), eff_discard_target(1, target='self')]), description='Discard 1 card in order to draw 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Looting Rat",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.LOOT, behavior=eff_draw(1), description='Draw 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Plague Spawn",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.LOOT, behavior=eff_discard_target(1, target='opponent', random_discard=True), description='Opponent discards 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Sewer Scout",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.LOOT, behavior=eff_search_reserve_hand(CardSubtype.RAT, 100), description='reveal a rat from your reserve and add it to hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Graveyard Vermin",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_foreach_graveyard(CardSubtype.RAT, eff_add_counter('power', 1, 'self')), description='Put a power counter on this unit for each rat in your graveyard')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Tomb-Hardened Rodent",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_foreach_graveyard(CardSubtype.RAT, eff_damage_target(1)), description='opponent loses 1 life for each rat in your graveyard')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Carrion Stitcher",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.GRUDGE, behavior=eff_composite([eff_erase_graveyard(1, CardSubtype.RAT), eff_deploy_self()]), description='Erase another rat from your graveyard to deploy this unit and it can\'t be activated this turn')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Echo of the Warrens",
    card_type=CardType.UNIT,
    subtype=CardSubtype.RAT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.GRUDGE, behavior=eff_damage_self(1), description='Add this card to your hand and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Messenger Falcon",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_search_reserve_hand(None, 1), description='Reveal a card with cost 1 or less from your reserve and add it to hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Omen Owl",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_reserve_to_top_deck(1), description='Send a card from your reserve to the top of your deck')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Visionary Eagle",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_draw(1), description='Draw 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="High-Sky Sentinel",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_scry_complex(1), description='Look at the top card of your deck. You may send it to the top or bottom of the deck')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Scavenging Vulture",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_composite([eff_draw(1), eff_discard_target(1, target='self')]), description='Draw 1 card then discard 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Blood Phoenix",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=1,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_composite([eff_heal_self(3), eff_deck_to_reserve(1)]), description='gain 3 life, then send the top card of your deck to your reserve')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Cloud-Peak Heron",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_search_reserve_hand(CardSubtype.BIRD, 100), description='Reveal a bird from your reserve and add it to hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Pack Devourer",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=5,
    base_defense=4,
    passives=[PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_sacrifice_unit(1, target='self_choice'), description='Sacrifice a unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Shadow Serpent",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_add_status_target(StatusEffect.POISONED, 'enemy_unit'), description='Poison an enemy')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Lone Survivor",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.SURVIVOR, behavior=eff_add_counter('power', 1, target='self'), description='Put a power counter on this unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Enraged Tusker",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=4,
    base_defense=1,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_damage_self(2), description='Lose 2 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Sprouting Hydra",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_make_token('Beast Token', CardSubtype.BEAST, 1, 1, []), description='Make a 1/1 beast token')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Oblivion Behemoth",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=3,
    passives=[PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_discard_target(1, target='self'), description='Discard a card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dead Demon of Knowledge",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_draw(1), eff_damage_self(1)]), description='Draw 1 card and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dead Demon of Greed",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_gain_coins(1), eff_damage_self(1)]), description='Gain 1 coin and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dead Demon Scavenger",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_damage_self(1), description='Add up to 2 demons from your graveyard to hand and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dead Demon of Summoning",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_damage_self(1), eff_search_reserve_hand(CardSubtype.DEMON, 100)]), description='Reveal a demon from your reserve, then add it to hand and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dead Demon of Undeath",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_damage_self(1), description='Deploy another demon with cost 1 from your graveyard and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dead Demon of Destruction",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_damage_self(1), eff_destroy_target('target_relic')]), description='Destroy a relic and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dead Demon of Violence",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_damage_self(1), eff_damage_target_unit(2)]), description='Deal 2 damage and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dealer Demon of Curiosity",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_if_lost_life_turn(eff_draw(1)), description='If you lost life this turn: draw 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dealer Demon of Blood",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_if_lost_life_turn(eff_force_sacrifice_target('opponent')), description='If you lost life this turn: each opponent sacrifices a unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dealer Demon of Abundance",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_if_lost_life_turn(eff_gain_coins(1)), description='If you lost life this turn: gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Black Market Barterer",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_gain_coins(1), eff_discard_target(1, target='self')]), description='discard 1 card: gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Relic Hoarder",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_gain_coins(2), description='send a relic from your field to the reserve then you gain 2 coins')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Caravan Master",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_heal_self(3), eff_damage_target(3)]), description='gain 3 life and opponent loses 3 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Traveling Scribe",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_draw(1), eff_discard_target(1, target='self')]), description='draw 1 card then discard 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Secret Gravedigger",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_gain_coins(1), description='erase 2 cards from your graveyard: gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Flesh Trader",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_gain_coins(2), description='send another unit you control to the reserve: gain 2 coins')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Corrupt Alchemist",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_add_status_target(StatusEffect.POISONED, 'enemy_unit'), description='poison an enemy')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Sergeant at Arms",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEFEND, behavior=eff_add_counter('power', 1, target='another'), description='put 1 power counter on another unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Wall Guardian",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.DEFEND, behavior=eff_heal_self(3), description='gain 3 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Academy Veteran",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_add_counter('power', 1, target='self'), description='For each support you played this turn put a power counter on this unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Ambitious Recruit",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_add_counter('power', 1, target='self'), description='put a power counter on this unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Battalion Captain",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), description='make a 1/1 soldier token'), Effect(trigger=TriggerType.DEATH, behavior=eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), description='make a 1/1 soldier token')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Loyal Squire",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=1,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_add_counter('power', 1, target='another'), description='put 1 power counter on another ally unit'), Effect(trigger=TriggerType.ATTACK, behavior=eff_add_counter('power', 1, target='another'), description='put 1 power counter on another ally unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Poison Mage",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MAGE,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=1,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_add_status_target(StatusEffect.POISONED, 'enemy_unit'), description='Poison an enemy'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_composite([eff_add_status_target(StatusEffect.POISONED, 'enemy_unit'), eff_add_counter('weak', 1, target='enemy')]), description='Put a weak counter on each poisoned enemy')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Venomous Beast",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=4,
    base_defense=2,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_add_status_target(StatusEffect.POISONED, 'all_enemies'), eff_add_status_target(StatusEffect.PARALYZED, 'all_enemies')]), description='Poison and paralyze each enemy')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Frontier Scout",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=1,
    base_defense=5,
    passives=[PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.DEFEND, behavior=eff_scry_complex(1), description='Look at the top card of the deck. You may send it to the bottom')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Hasty Noble",
    card_type=CardType.UNIT,
    subtype=CardSubtype.NOBLE,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_deploy_from_hand(1), description='Deploy a unit with cost 1 from your hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Arrogant Noble",
    card_type=CardType.UNIT,
    subtype=CardSubtype.NOBLE,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_gain_coins(1), eff_damage_self(2)]), description='Gain 1 coin and lose 2 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Mystical Botanist",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MAGE,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=4,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_make_token('Plant Token', CardSubtype.PLANT, 1, 1, []), description='Make a 1/1 plant token'), Effect(trigger=TriggerType.ABILITY, behavior=eff_make_token('Plant Token', CardSubtype.PLANT, 1, 1, []), description='Make a 1/1 plant token'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_composite([eff_foreach_ally(CardSubtype.PLANT, eff_heal_self(1)), eff_draw(1)]), description='For each ally plant: gain 1 life. Then if you gained 2 or more life this way: draw 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Aetherial Chimera",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_erase_top_deck(1), description='Erase the top card of your deck. You may play cards erased by this unit'), Effect(trigger=TriggerType.ATTACK, behavior=eff_erase_top_deck(1), description='Erase the top card of your deck. You may play cards erased by this unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Bird Merchant",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=2,
    base_defense=1,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_search_reserve_hand(CardSubtype.MERCHANT, 100), description='add a merchant from your reserve to your hand'), Effect(trigger=TriggerType.HARVEST, behavior=eff_if_control_subtype(CardSubtype.MERCHANT, 2, eff_gain_coins(1)), description='If you control 2 or more merchants gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Bird Make",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_make_token('Bird  with fly Token', CardSubtype.BIRD, 1, 1, [PassiveEffect.FLY]), description='Make a 1/1 bird token with fly')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Bird Fly",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BIRD,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=1,
    passives=[PassiveEffect.FLY, PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.RUSH, behavior=eff_composite([eff_discard_target(1, target='self'), eff_deploy_self()]), description='Discard a card: Deploy this unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Merchant Life",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_gain_coins(1), eff_damage_self(1)]), description='pay 1 life to gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Merchant Benefactor",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_gain_coins(1), description='If you have 2 or fewer coins: gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Life Trader",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_draw(1), eff_damage_self(2)]), description='pay 2 life to draw 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Siege Commander",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), description='for each card you played this turn: make a 1/1 soldier token')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Lieutenant of the Guard",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_give_subtype_passive(CardSubtype.SOLDIER, PassiveEffect.TENACITY), description='Ally soldiers have tenacity'), Effect(trigger=TriggerType.ENTER, behavior=eff_search_reserve_hand(CardSubtype.SOLDIER, 100), description='reveal a soldier with cost 2 or less from your reserve and add it to your hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Soldier of the Guard",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.LOOT, behavior=eff_add_counter('power', 1, target='all_allies'), description='Put a power counter on each ally soldier')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Merchant Reveal",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=2,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_give_subtype_passive(CardSubtype.BEAST, PassiveEffect.OVERRUN), description='Ally Beasts have overrun'), Effect(trigger=TriggerType.ABILITY, behavior=eff_search_reserve_hand(CardSubtype.BEAST, 100), description='reveal a beast from your reserve and add it to your hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Silver Knight",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=3,
    passives=[PassiveEffect.TENACITY, PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.SURVIVOR, behavior=eff_add_counter('power', 1, target='self'), description='put a power counter on this unit then draw a card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Greedy Soldier",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.SURVIVOR, behavior=eff_gain_coins(1), description='gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Defender Soldier",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.SURVIVOR, behavior=eff_become_defender(), description='you may have this unit become a defender')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Special Unit",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.SURVIVOR, behavior=eff_composite([eff_heal_self(3), eff_damage_target(3)]), description='opponent loses 3 life and you gain 3 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Supporter Soldier",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=3,
    passives=[PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.DEFEND, behavior=eff_buff_target(0, 0, [PassiveEffect.TENACITY], target='another'), description='another unit gains tenacity this turn')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Helpful Soldier",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_buff_target(0, 0, [PassiveEffect.OVERRUN], target='another'), eff_add_counter('power', 2, target='another')]), description='put 2 power counters on another unit and it gains overrun this turn')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Sargent of the Guard",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), description='make a 1/1 soldier token')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Respected Captain",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=2,
    base_defense=2,
    passives=[PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), eff_draw(2), eff_discard_target(2, target='self')]), description='draw 2 cards then discard 2 cards. For each unit discarded this way: make a 1/1 soldier token')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Cripple-Claw Drake",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=2,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_add_counter('weak', 2, target='enemy'), description='put 2 weak counters on an enemy'), Effect(trigger=TriggerType.ATTACK, behavior=eff_damage_target(2), description='opponent loses 2 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Growing Beast",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=1,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.SURVIVOR, behavior=eff_add_counter('power', 1, target='self'), description='put a power counter on this unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Haunted Beast",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.SURVIVOR, behavior=eff_add_counter('weak', 1, target='enemy'), description='put a weak counter on an enemy unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Devourer Demon of Greed",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=2,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_draw(1), eff_damage_self(1)]), description='Sacrifice another unit: draw 1 card and lose 1 life'), Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_draw(1), eff_damage_self(1)]), description='Sacrifice another unit: draw 1 card and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Devourer Demon of Guilt",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=2,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_sacrifice_unit(1, target='another'), eff_force_sacrifice_target('opponent'), eff_damage_all_players(1)]), description='Sacrifice another unit: each opponent sacrifices a unit and each player loses 1 life'), Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_sacrifice_unit(1, target='another'), eff_force_sacrifice_target('opponent'), eff_damage_all_players(1)]), description='Sacrifice another unit: each opponent sacrifices a unit and each player loses 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Herdos, Demon Invoker",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MAGE,
    cost=2,
    rarity=Rarity.EPIC,
    base_attack=1,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_damage_self(1), eff_deploy_from_reserve(1, CardSubtype.DEMON)]), description='Deploy a cost 1 demon from your reserve: then you lose 1 life'), Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_damage_self(1), eff_deploy_from_reserve(1, CardSubtype.DEMON)]), description='Deploy a cost 1 demon from your reserve: then you lose 1 life'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_if_lost_life_turn(eff_discard_target(1, target='opponent')), description='If you lost 3 or more life this turn: your opponent discards 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Fabled Mercenary",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=2,
    rarity=Rarity.EPIC,
    base_attack=3,
    base_defense=1,
    passives=[PassiveEffect.DASH, PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_composite([eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), eff_draw(1), eff_damage_target(2), eff_discard_target(1, target='opponent', random_discard=True)]), description='Opponent discards 1 card then apply the effect: Unit: make 1/1 soldier. Support: deal 2 damage. Relic: draw 1 card. Closure: return to hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Merchant Nomad",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=2,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_gain_coins(4), eff_draw(2), eff_discard_target(1, target='self')]), description='Discard a card: Choose one: Draw 2 cards. Gain 4 coins'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_return_self_hand(), description='Return this unit to the hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Demon of Doom",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=3,
    passives=[PassiveEffect.FLY, PassiveEffect.DASH, PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.RUSH, behavior=eff_sacrifice_to_deploy(subtype='demon', cost_min=0), description='Sacrifice a demon to deploy'), Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_each_player_discard(1), eff_damage_self(3)]), description='Each player discards a card and loses 3 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Demon of Knowledge",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=3,
    passives=[PassiveEffect.FLY, PassiveEffect.DASH, PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_draw(3), eff_damage_self(3)]), description='Draw 3 cards and lose 3 life'), Effect(trigger=TriggerType.DEATH, behavior=eff_discard_target(3, target='self'), description='Discard 3 cards')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Shemet, the Reanimator",
    card_type=CardType.UNIT,
    subtype=CardSubtype.DEMON,
    cost=3,
    rarity=Rarity.EPIC,
    base_attack=3,
    base_defense=6,
    passives=[PassiveEffect.FLY, PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_deploy_graveyard_pay_life(CardSubtype.DEMON), description='Deploy a demon from your graveyard then you lose life equal to its cost'), Effect(trigger=TriggerType.ABILITY, behavior=eff_deploy_graveyard_pay_life(CardSubtype.DEMON), description='Deploy a demon from your graveyard then you lose life equal to its cost')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Protector Beast",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=3,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_add_counter('power', 1, target='self'), description='put a power counter on this unit'), Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_make_token('Beast Token', CardSubtype.BEAST, 1, 1, []), eff_damage_target(1)]), description='for each power counter make a 1/1 beast token and opponent loses 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Wild Ravager",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=1,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_draw(1), eff_damage_target_unit(3)]), description='draw 1 card then deal 3 damage')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Merchant Discard 3",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_gain_coins(3), eff_discard_target(1, target='self')]), description='Discard a card: gain 3 coins')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Hammer Knight",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=4,
    base_defense=4,
    passives=[PassiveEffect.OVERRUN, PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_damage_target_unit(3), eff_destroy_target('target_relic')]), description='you may destroy a relic and deal 3 damage'), Effect(trigger=TriggerType.ATTACK, behavior=eff_buff_target(3, 3, [PassiveEffect.OVERRUN, PassiveEffect.TENACITY], target='self'), description='another ally unit gains +3/+3 overrun and tenacity this turn')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Sword for Hire",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=3,
    passives=[PassiveEffect.HIRE],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_add_counter('power', 1, target='another'), description='put a power counter on another ally unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Hill Noble",
    card_type=CardType.UNIT,
    subtype=CardSubtype.NOBLE,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=4,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), description='Make a 1/1 soldier token'), Effect(trigger=TriggerType.ATTACK, behavior=eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), description='Make a 1/1 soldier token'), Effect(trigger=TriggerType.HARVEST, behavior=eff_gain_coins(1), description='Gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Mountain Noble",
    card_type=CardType.UNIT,
    subtype=CardSubtype.NOBLE,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(1, 1, [PassiveEffect.DASH], target='all_allies'), description='Other ally units gain +1/+1 and dash'), Effect(trigger=TriggerType.ENTER, behavior=eff_repeat(2, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), description='Make two 1/1 soldier tokens'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_gain_coins(1), description='gain 1 coin if damage dealt')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Venomous Unit",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=2,
    base_defense=4,
    passives=[PassiveEffect.HIRE],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_add_status_target(StatusEffect.POISONED, 'enemy_unit'), description='Poison an enemy'), Effect(trigger=TriggerType.ABILITY, behavior=eff_add_status_target(StatusEffect.POISONED, 'all_enemies'), description='Poison each enemy')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Hasty Gambler",
    card_type=CardType.UNIT,
    subtype=CardSubtype.MERCHANT,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=4,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_gain_coins(1), eff_reveal_top_and_add_to_hand(1)]), description='reveal the top card and add it to hand then gain 1 coin if it has cost 3 or more'), Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_gain_coins(1), eff_reveal_top_and_add_to_hand(1)]), description='reveal the top card and add it to hand then gain 1 coin if it has cost 3 or more')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Primal Healer",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=3,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_draw(1), eff_heal_self(3)]), description='draw 1 card and gain 3 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Hiu, Honored Swordsman",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=3,
    rarity=Rarity.EPIC,
    base_attack=5,
    base_defense=4,
    passives=[PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.SURVIVOR, behavior=eff_extra_attack(1), description='This unit can make a second attack this turn'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_draw(2), description='If this unit destroyed two or more enemies: draw 2 cards')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Remek, Fabled Rebel",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=3,
    rarity=Rarity.EPIC,
    base_attack=4,
    base_defense=3,
    passives=[PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_composite([eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), eff_damage_scaling(1, 1, 'all_units', 'enemy_unit')]), description='Make 1/1 soldier and deal 1 damage for each unit'), Effect(trigger=TriggerType.SURVIVOR, behavior=eff_composite([eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), eff_add_counter('power', 1, target='all_allies')]), description='Make 1/1 soldier and put power counter on all allies')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Fast Scout",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=4,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=4,
    passives=[PassiveEffect.HIRE],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_composite([eff_draw(1), eff_heal_self(2)]), description='draw 1 card and gain 2 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Experienced Tactician",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=4,
    rarity=Rarity.EPIC,
    base_attack=2,
    base_defense=5,
    passives=[PassiveEffect.HIRE],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_repeat(2, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), description='Make two 1/1 soldier tokens'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_composite([eff_draw(1), eff_heal_self(3), eff_damage_target(3), eff_add_counter('power', 1, target='self'), eff_discard_target(1, target='opponent', random_discard=True)]), description='Apply the following effects according to the number of ally units that attacked this turn: 1+: put 1 power counter on an ally. 2+: you gain 3 life and the opponent loses 3 life. 3+: draw 1 card and the opponent discards 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Big Soldier",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=4,
    rarity=Rarity.COMMON,
    base_attack=4,
    base_defense=4,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_add_counter('power', 1, target='all_allies_except_self'), description='put a power counter on each other ally unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Fire Unit",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=4,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=5,
    passives=[PassiveEffect.HIRE],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_add_status_target(StatusEffect.BURNED, 'enemy_unit'), description='Burn the target')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Lord of Roses",
    card_type=CardType.UNIT,
    subtype=CardSubtype.NOBLE,
    cost=4,
    rarity=Rarity.RARE,
    base_attack=4,
    base_defense=5,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_repeat(2, eff_make_token('Plant Token', CardSubtype.PLANT, 1, 1, [])), description='Make two 1/1 plant tokens'), Effect(trigger=TriggerType.ABILITY, behavior=eff_reveal_card_hand('rose garden'), description='Reveal a Rose Garden relic')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Yellow Aristocrat",
    card_type=CardType.UNIT,
    subtype=CardSubtype.NOBLE,
    cost=4,
    rarity=Rarity.RARE,
    base_attack=4,
    base_defense=4,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_repeat(2, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), description='Make two 1/1 soldier tokens'), Effect(trigger=TriggerType.ATTACK, behavior=eff_repeat(2, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), description='Make two 1/1 soldier tokens'), Effect(trigger=TriggerType.HARVEST, behavior=eff_sacrifice_units_for_resource('coins', 1), description='Sacrifice units for coins (1 for 1)'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_composite([eff_draw(2), eff_if_sacrificed_count(2, eff_draw(2))]), description='If 2+ sacrificed draw 2')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Scary Beast",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=4,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=4,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_send_enemy_top_deck(), description='Send an enemy to the top of the deck')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Violent Beast",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=4,
    rarity=Rarity.COMMON,
    base_attack=4,
    base_defense=4,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_composite([eff_damage_target(4), eff_discard_target(1, target='opponent', random_discard=True)]), description='your opponent discards 1 card and loses 4 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Protector of the Meek",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=1,
    base_defense=3,
    passives=[PassiveEffect.HIRE],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_draw(1), description='draw 1 card then discard'), Effect(trigger=TriggerType.HARVEST, behavior=eff_deploy_from_graveyard(subtype=CardSubtype.SOLDIER), description='deploy a cost 1 soldier from graveyard')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Mountain Terror",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=5,
    rarity=Rarity.RARE,
    base_attack=5,
    base_defense=5,
    passives=[PassiveEffect.DASH, PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.RUSH, behavior=eff_sacrifice_unit_cost(1, 5), description='sacrifice cost 5+ to deploy'), Effect(trigger=TriggerType.ENTER, behavior=eff_composite([eff_damage_target(5), eff_force_sacrifice(1)]), description='Opponent loses 5 life and sacrifices a unit'), Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_damage_target(5), eff_force_sacrifice(1)]), description='Opponent loses 5 life and sacrifices a unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Skilled Swordsman",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=5,
    rarity=Rarity.COMMON,
    base_attack=3,
    base_defense=5,
    passives=[PassiveEffect.HIRE],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_damage_target(3), description='opponent loses 3 life'), Effect(trigger=TriggerType.DEATH, behavior=eff_composite([eff_damage_target(5), eff_damage_target_unit(5)]), description='deal 5 damage to an enemy unit and opponent loses 5 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Rebel Captain",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=5,
    rarity=Rarity.RARE,
    base_attack=3,
    base_defense=3,
    passives=[PassiveEffect.HIRE, PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_make_tokens_conditional('Soldier Token', CardSubtype.SOLDIER, 1, 1, [], 1, 3, 'not_hired'), description='make tokens (1 or 3 if not hired)'), Effect(trigger=TriggerType.ATTACK, behavior=eff_add_counters_conditional(1, 3, 'not_hired'), description='put counters (1 unit or 3 if not hired)')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Hodon, Champion of the Meek",
    card_type=CardType.UNIT,
    subtype=CardSubtype.NOBLE,
    cost=5,
    rarity=Rarity.EPIC,
    base_attack=4,
    base_defense=4,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(2, 2, [], target='all_tokens'), description='Ally tokens gain +2/+2'), Effect(trigger=TriggerType.ENTER, behavior=eff_repeat(2, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), description='Make two 1/1 soldier tokens'), Effect(trigger=TriggerType.ATTACK, behavior=eff_repeat(2, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), description='Make two 1/1 soldier tokens'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_destroy_target('enemy_unit'), description='if you control 5 or more units, destroy an enemy')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Friendly Beast",
    card_type=CardType.UNIT,
    subtype=CardSubtype.BEAST,
    cost=5,
    rarity=Rarity.COMMON,
    base_attack=5,
    base_defense=4,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_buff_target(1, 0, [PassiveEffect.OVERRUN], target='all_allies_except_self'), description='each other ally unit gains +1 atk and overrun this turn')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Guardian Angel of Destroyers",
    card_type=CardType.UNIT,
    subtype=CardSubtype.ANGEL,
    cost=5,
    rarity=Rarity.RARE,
    base_attack=5,
    base_defense=5,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_copy_activated_effect(TriggerType.ATTACK), description='Whenever you activate an Attack effect you may copy it'), Effect(trigger=TriggerType.ENTER, behavior=eff_search_top_deck(5, 'attack_effect'), description='Find unit with Attack effect in top 5')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Guardian Angel of Builders",
    card_type=CardType.UNIT,
    subtype=CardSubtype.ANGEL,
    cost=5,
    rarity=Rarity.RARE,
    base_attack=5,
    base_defense=5,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_copy_activated_effect(TriggerType.ENTER), description='Whenever you activate an Enter effect you may copy it'), Effect(trigger=TriggerType.ATTACK, behavior=eff_search_top_deck(5, 'enter_effect'), description='Find unit with Enter effect in top 5')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Isfarael, Angel of Protection",
    card_type=CardType.UNIT,
    subtype=CardSubtype.ANGEL,
    cost=5,
    rarity=Rarity.EPIC,
    base_attack=5,
    base_defense=6,
    passives=[PassiveEffect.FLY, PassiveEffect.DASH, PassiveEffect.TENACITY, PassiveEffect.TAUNT],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_protect_allies_while_defending(), description='While defending other ally units can\'t be attacked'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_become_defender(), description='You may become a defender')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Angel Gain",
    card_type=CardType.UNIT,
    subtype=CardSubtype.ANGEL,
    cost=6,
    rarity=Rarity.RARE,
    base_attack=7,
    base_defense=6,
    passives=[PassiveEffect.FLY, PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_composite([eff_heal_self(7), eff_damage_target_unit(7)]), description='Gain 7 life then if 40+ life deal 7 damage')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Sef, Unstoppable Swordsman",
    card_type=CardType.UNIT,
    subtype=CardSubtype.SOLDIER,
    cost=6,
    rarity=Rarity.EPIC,
    base_attack=5,
    base_defense=5,
    passives=[PassiveEffect.HIRE, PassiveEffect.TENACITY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_draw_per_coins_spent(1, 3), description='draw card for every 3 coins spent'), Effect(trigger=TriggerType.SURVIVOR, behavior=eff_extra_attack(1), description='attack again'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_gain_resource_per_enemy_destroyed('coins'), description='gain coins per enemy destroyed')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Hungry Wurm",
    card_type=CardType.UNIT,
    subtype=CardSubtype.WURM,
    cost=6,
    rarity=Rarity.RARE,
    base_attack=6,
    base_defense=6,
    passives=[PassiveEffect.OVERRUN, PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_opp_discard_lose(1, 3), description='opponent discards and loses 3'), Effect(trigger=TriggerType.DEFEND, behavior=eff_opp_sacrifice_lose(1, 3), description='opponent sacrifices and loses 3')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Duality Wurm",
    card_type=CardType.UNIT,
    subtype=CardSubtype.WURM,
    cost=6,
    rarity=Rarity.RARE,
    base_attack=6,
    base_defense=6,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_heal_self(6), description='gain 6 life'), Effect(trigger=TriggerType.DEATH, behavior=eff_repeat(2, eff_make_token('Wurm Token', CardSubtype.WURM, 3, 3, [])), description='make two 3/3 wurm tokens')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Wise Wurm",
    card_type=CardType.UNIT,
    subtype=CardSubtype.WURM,
    cost=6,
    rarity=Rarity.RARE,
    base_attack=6,
    base_defense=6,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_draw_until(6), description='draw until 6 cards'), Effect(trigger=TriggerType.ATTACK, behavior=eff_each_player_discard(1), description='Each player discards a card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Angry Wurm",
    card_type=CardType.UNIT,
    subtype=CardSubtype.WURM,
    cost=7,
    rarity=Rarity.RARE,
    base_attack=7,
    base_defense=7,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_extra_attack(1), description='Can make an additional attack each turn'), Effect(trigger=TriggerType.DEATH, behavior=eff_deploy_from_reserve(100, None), description='deploy a wurm with cost 6 from reserve')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Refael, the Angel of Cure",
    card_type=CardType.UNIT,
    subtype=CardSubtype.ANGEL,
    cost=7,
    rarity=Rarity.EPIC,
    base_attack=6,
    base_defense=8,
    passives=[PassiveEffect.FLY],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_heal_self(8), description='Cure each ally and gain 8 life per unit'), Effect(trigger=TriggerType.ATTACK, behavior=eff_heal_self(2), description='gain 2 life per card in hand'), Effect(trigger=TriggerType.DEFEND, behavior=eff_heal_self(2), description='gain 2 life per card in hand'), Effect(trigger=TriggerType.HARVEST, behavior=eff_draw(2), description='draw 2 cards then if at 70+ life: win')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Reviving Angel",
    card_type=CardType.UNIT,
    subtype=CardSubtype.ANGEL,
    cost=8,
    rarity=Rarity.RARE,
    base_attack=8,
    base_defense=8,
    passives=[PassiveEffect.FLY, PassiveEffect.TENACITY, PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_composite([eff_deploy_graveyard_with_buffs(passives=[PassiveEffect.FLY, PassiveEffect.TENACITY, PassiveEffect.DASH]), eff_deploy_from_graveyard(cost_max=100)]), description='Deploy unit from graveyard and give it Fly and Tenacity and Dash'), Effect(trigger=TriggerType.DEFEND, behavior=eff_composite([eff_deploy_graveyard_with_buffs(passives=[PassiveEffect.FLY, PassiveEffect.TENACITY, PassiveEffect.DASH]), eff_deploy_from_graveyard(cost_max=100)]), description='Deploy unit from graveyard and give it Fly and Tenacity and Dash')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Wurm of the Desert",
    card_type=CardType.UNIT,
    subtype=CardSubtype.WURM,
    cost=8,
    rarity=Rarity.RARE,
    base_attack=8,
    base_defense=8,
    passives=[PassiveEffect.OVERRUN],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_draw(2), description='Draw 2 cards'), Effect(trigger=TriggerType.ATTACK, behavior=eff_draw(2), description='Draw 2 cards'), Effect(trigger=TriggerType.DEATH, behavior=eff_play_from_hand_free(subtype_name='wurm blade', card_type=CardType.RELIC), description='play a Wurm Blade relic for free')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Wurm Tyrant",
    card_type=CardType.UNIT,
    subtype=CardSubtype.WURM,
    cost=9,
    rarity=Rarity.EPIC,
    base_attack=12,
    base_defense=12,
    passives=[PassiveEffect.OVERRUN, PassiveEffect.DASH],
    effects=[Effect(trigger=TriggerType.ATTACK, behavior=eff_play_top_deck_free(), description='erase top card of deck and you may play it for free'), Effect(trigger=TriggerType.DEFEND, behavior=eff_play_top_deck_free(), description='erase top card of deck and you may play it for free'), Effect(trigger=TriggerType.DEATH, behavior=eff_play_top_deck_free(), description='erase top card of deck and you may play it for free')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="The Great Wurm Queen",
    card_type=CardType.UNIT,
    subtype=CardSubtype.WURM,
    cost=10,
    rarity=Rarity.EPIC,
    base_attack=15,
    base_defense=15,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_passive_subtype(CardSubtype.WURM, [PassiveEffect.OVERRUN, PassiveEffect.TENACITY, PassiveEffect.DASH]), description='Ally Wurms have Overrun and Tenacity and Dash'), Effect(trigger=TriggerType.HARVEST, behavior=eff_repeat(3, eff_make_token('Wurm Token', CardSubtype.WURM, 3, 3, [])), description='make three tokens'), Effect(trigger=TriggerType.ATTACK, behavior=eff_add_counter('power', 3, target='all_allies', subtype=CardSubtype.WURM), description='put 3 counters on all ally Wurms')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Wurm Blade",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=4,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_grant_passive_to_equipped(PassiveEffect.TENACITY), eff_buff_equipped_per_hand(1, 1)]), description='Equipped unit has tenacity and +1/+1 per card in hand'), Effect(trigger=TriggerType.ATTACK, behavior=eff_draw(1), description='draw 1')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Coin of Destiny",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_add_counter_may_sacrifice('value', 'coins', 1), description='put value counter then may sacrifice for coins')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Infinite Pouch",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_gain_coins(1), description='if you have no coins gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Chalice of Exchange",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_gain_coins(1), eff_discard_target(1, target='self')]), description='Discard a card to gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Banner of Victory",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_add_counter('power', 1, target='self'), description='put a power counter on each unit that attacked this turn')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Hero's Monument",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(3, 3, [], target='self'), description='Ally soldiers gain +3/+3 while this card is in play')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Sacrificial Altar",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_composite([eff_gain_coins(2), eff_sacrifice_unit(1, target='self_choice')]), description='sacrifice a unit to gain 2 coins')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Grave-Caller's Bell",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_graveyard_to_deck_bottom(), description='send a card from a graveyard to deck bottom')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Recruiter's Drum",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []), description='if you discarded 1 or more cards: make a 1/1 soldier')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Reinforced Bracers",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_stats_to_equipped(1, 1), description='Equipped unit gains +1/+1.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Wings of Icarus",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_passive_to_equipped(PassiveEffect.FLY), description='Equipped unit has fly.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Juggernaut Plating",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_passive_to_equipped(PassiveEffect.OVERRUN), description='Equipped unit has overrun.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Steadfast Greaves",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_passive_to_equipped(PassiveEffect.TENACITY), description='Equipped unit has tenacity.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Whetstone of Power",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_add_counter('power', 1, target='self'), description='put a power counter on equipped unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Ancestral Totem",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(3, 3, [], target='all_allies'), description='Ally units gain +3/+3.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Slayer's Mantle",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_damage_target_unit(2), eff_buff_target(2, 0, [], target='self')]), description='Equipped unit gains +2 atk and survivor - deal 2 damage.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Knight's Vow",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_stats_to_equipped(2, 2), description='Equipped unit gains +2/+2 and survivor - can become defender.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Viper's Fang",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_grant_stats_to_equipped(1, 1), eff_add_status_target(StatusEffect.PARALYZED, 'enemy_unit')]), description='Equipped unit gains +1/+1 and survivor - paralyze an enemy.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Taxation Ledger",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_gain_coins(1), eff_damage_self(1)]), description='gain 1 coin and lose 1 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Tactician's Map",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_draw(1), description='if you attacked with 2+ units draw 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Amulet of Transmutation",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_pod(cost_increase=1), description='sacrifice unit to deploy one with cost +1')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Grimoire of Sacrifice",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_draw(1), eff_damage_self(2)]), description='draw 1 card and lose 2 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Blade of Haste",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_extra_attack(1), eff_buff_target(3, 0, [], target='self')]), description='Equipped unit gains +3 atk and additional attack.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Champion's Mail",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_stats_to_equipped(3, 3), description='Equipped unit gains +3/+3.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Scepter of Judgment",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_stats_to_equipped(2, 2), description='Equipped unit +2/+2 overrun and Attack effect (poison/discard/draw).')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Scepter of Mercy",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_stats_to_equipped(2, 2), description='Equipped unit +2/+2 fly and Attack effect (paralyze/life swing).')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Scepter of Victory",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_stats_to_equipped(2, 2), description='Equipped unit +2/+2 tenacity and Attack effect (burn/beast/sacrifice).')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Golden Harvest",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_gain_coins(1), eff_heal_self(1)]), description='Gain 1 coin and gain 3 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Blood-Gold Contract",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_gain_coins(1), eff_draw(1), eff_damage_self(3)]), description='draw 1 card gain 1 coin and lose 3 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="War Horn",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_add_counter('power', 1, target='all_allies'), description='put a power counter on each ally unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Cursed Gateway",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.ABILITY, behavior=eff_pod(cost_increase=1), description='Sacrifice unit to deploy one with cost +1')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Beacon of the Alliance",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_composite([eff_gain_coins(1), eff_draw(1)]), description='if 2+ units deployed draw 1 and gain 1 coin')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Chronicle of Ages",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.CLOSURE, behavior=eff_draw(1), description='send 3 cards from graveyard to deck bottom: draw 1 card')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Yellow Rose Garden",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_make_token('Plant Token', CardSubtype.PLANT, 0, 1, [PassiveEffect.DEFENDER]), description='make plant'), Effect(trigger=TriggerType.ABILITY, behavior=eff_sacrifice_subtype_reward(CardSubtype.PLANT, 2, 'coins', 2), description='sacrifice 2 plants for 2 coins')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Green Rose Garden",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_make_token('Plant Token', CardSubtype.PLANT, 0, 1, [PassiveEffect.DEFENDER]), description='make plant'), Effect(trigger=TriggerType.ABILITY, behavior=eff_sacrifice_subtype_reward(CardSubtype.PLANT, 2, 'counters', 4), description='sacrifice 2 plants for 4 counters')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Red Rose Garden",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_make_token('Plant Token', CardSubtype.PLANT, 0, 1, [PassiveEffect.DEFENDER]), description='make plant'), Effect(trigger=TriggerType.ABILITY, behavior=eff_sacrifice_subtype_reward(CardSubtype.PLANT, 2, 'life_swing', 4), description='sacrifice 2 plants for 4 life swing')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Blue Rose Garden",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_make_token('Plant Token', CardSubtype.PLANT, 0, 1, [PassiveEffect.DEFENDER]), eff_heal_self(1)]), description='make plant/gain 1 life'), Effect(trigger=TriggerType.ABILITY, behavior=eff_sacrifice_subtype_reward(CardSubtype.PLANT, 2, 'draw', 2), description='sacrifice 2 plants for 2 cards')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Black Rose Garden",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_make_token('Plant Token', CardSubtype.PLANT, 0, 1, [PassiveEffect.DEFENDER]), eff_heal_self(1)]), description='make plant/gain 1 life'), Effect(trigger=TriggerType.ABILITY, behavior=eff_destroy_target('enemy_unit'), description='sacrifice 2 plants to destroy enemy')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="White Rose Garden",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=4,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_heal_self(2), description='make two plants/gain 2 life'), Effect(trigger=TriggerType.ABILITY, behavior=eff_sacrifice_subtype_reward(CardSubtype.PLANT, 2, 'deploy_graveyard', 1), description='sacrifice 2 plants to deploy from graveyard')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Mirror of Foretelling",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_look_top_add_hand(2, 1), description='look at top 2 add 1 to hand')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Organic Battle Armor",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=4,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_buff_target(4, 4, [PassiveEffect.OVERRUN, PassiveEffect.TENACITY], target='self'), description='make soldier and attach. Unit gains +4/+4 overrun tenacity and defender option')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Crown of Unity",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=4,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(1, 1, [], target='all_allies'), description='Ally units gain +1/+1 for each relic you control.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Imperial Toll",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=4,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_gain_coins(2), eff_damage_self(2)]), description='gain 2 coins and lose 2 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Saphire Armor",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=5,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_stats_to_equipped(3, 3), description='Equipped unit gains +3/+3 and immunity to opponent effects.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dragon Armor",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=5,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_grant_stats_to_equipped(4, 4), description='Equipped unit +4/+4 fly and Attack deal 4.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="The Tower of Light",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=6,
    rarity=Rarity.UNIQUE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(3, 3, [PassiveEffect.TENACITY, PassiveEffect.OVERRUN, PassiveEffect.FLY], target='all_allies'), description='Ally units have tenacity overrun fly and +3/+3'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_if_attack_count(3, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), description='attack 3+ times to make soldier')],
    is_token=False,
    is_unique=True
))

ALL_CARDS.append(CardTemplate(
    name="Sovereign's Treasure",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=6,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_gain_coins(2), eff_draw(1), eff_heal_self(2)]), description='draw 1 gain 2 coins gain 3 life')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="The Ark of Victory",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=6,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_closure_low_resources_reward(), description='Closure checks for low hand/units/attacks to give draw/angel/counters.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="The Spinning Sword of Fire",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=7,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.ENTER, behavior=eff_make_token('Angel Token', CardSubtype.ANGEL, 4, 4, []), description='make 4/4 Angel and attach. Unit +3/+3 and Attack/Defend life swing')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="The Crown of Glory",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=8,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(3, 3, [], target='all_allies'), description='Ally units +3/+3'), Effect(trigger=TriggerType.ENTER, behavior=eff_repeat(3, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), description='make 3 soldiers'), Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_gain_coins(4), eff_draw(2)]), description='draw 2 gain 4 coins')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="The Throne of Sapphire",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=9,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[PassiveEffect.STATUS_IMMUNITY],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_immune_status_weak(), description='Allies immune to status/weak'), Effect(trigger=TriggerType.ENTER, behavior=eff_status_all_enemies(StatusEffect.POISONED), description='status all enemies'), Effect(trigger=TriggerType.HARVEST, behavior=eff_destroy_target('enemy_unit'), description='destroy enemy/deploy unit')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="The Holy Book of Law",
    card_type=CardType.RELIC,
    subtype=CardSubtype.NULL,
    cost=10,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_no_max_hand_win_empty(), description='No max hand size. Win on empty draw'), Effect(trigger=TriggerType.HARVEST, behavior=eff_composite([eff_repeat(3, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, [])), eff_heal_self(7)]), description='3 soldiers/7 life'), Effect(trigger=TriggerType.CLOSURE, behavior=eff_closure_low_resources_reward(), description='rewards for low activity')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Royal Tribute",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_gain_coins(1), description='Gain 1 coin.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dark Bargain",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_gain_coins(2), eff_sacrifice_unit(1, target='self_choice')]), description='Sacrifice a unit to gain 2 coins.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Blood Ritual",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_draw(2), eff_sacrifice_unit(1, target='self_choice')]), description='Sacrifice a unit to draw 2 cards.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Haggler's Gamble",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_gain_coins(2), eff_discard_target(2, target='self')]), description='Discard 2 cards to gain 2 coins.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Seeker's Quest",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_look_top_add_hand(4, 1), description='Look at top 4 add 1 to hand.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Resurrection Call",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_graveyard_to_hand('unit'), description='Add unit from graveyard to hand.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Flame Bolt",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_damage_target_unit(3), description='Deal 3 damage.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Elemental Curse",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_add_status_target(StatusEffect.POISONED, 'enemy_unit'), eff_add_status_target(StatusEffect.PARALYZED, 'enemy_unit'), eff_add_status_target(StatusEffect.BURNED, 'enemy_unit')]), description='Select an enemy. Either paralyze or burn or poison it.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Curious Insight",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_draw(1), eff_damage_target_unit(1)]), description='Deal 1 damage and draw 1 card.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dragon's Breath",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_damage_target_unit(1), eff_add_status_target(StatusEffect.BURNED, 'enemy_unit')]), description='Deal 1 damage and burn the enemy.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Iron Will",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_draw(1), description='Put power counter and give fly this turn then draw 1 card.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Soaring Spirit",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_draw(1), description='Put power counter and give tenacitythis turn then draw 1 card.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Crushing Charge",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_draw(1), description='Put power counter and give overrun this turn then draw 1 card.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Merchant's Investment",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_gain_coins(3), description='Gain 3 coins at end of turn.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Blessing of Might",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_add_counter('power', 3, target='self'), description='Put 3 power counters on a unit.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Static Burst",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_damage_target_unit(1), description='Deal 1 damage to each enemy unit.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Relic Hunt",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_reveal_card_hand('a'), eff_search_reserve_hand(None, 100)]), description='Reveal a relic from reserve. Add it to hand.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Soul Exchange",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_pod(cost_increase=1), description='Sacrifice unit to deploy one with cost +1 from reserve')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Divine Inspiration",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_draw(2), description='Draw 2 cards.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Golden Slumber",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_gain_coins(4), description='Gain 4 coins. Your turn ends.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Bellowing Roar",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_add_counter('power', 1, target='all_allies'), description='Put a power counter on each ally unit.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Cataclysm",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_damage_target_unit(3), description='Deal 3 damage to each unit.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Library Visit",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_reserve_to_hand(1), description='Add card from reserve to hand.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Executioner's Blade",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_destroy_target('enemy_unit'), description='Destroy an enemy.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Ascension",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(3, 3, [PassiveEffect.FLY, PassiveEffect.OVERRUN, PassiveEffect.TENACITY], target='self'), description='Put 3 power counters and give Fly/Overrun/Tenacity.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Arcane Blast",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_draw(1), eff_damage_target_unit(3)]), description='Deal 3 damage and draw 1.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Twin Lightning",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_damage_target_unit(2), description='Deal 2 damage to up to two enemies.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Triple Affliction",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_status_multi_target(3, [StatusEffect.PARALYZED, StatusEffect.BURNED, StatusEffect.POISONED]), description='Paralyze, burn or poison up to 3 enemies.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Versatile Sorcery",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_damage_target(2), eff_destroy_target('enemy_unit')]), description='Choose 2: Deal 2 damage/Opponent Discards 1/Destroy enemy Relic/Erase 3 from enemy Graveyard.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="General's Command",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_draw(1), eff_heal_self(7), eff_add_counter('power', 1, target='all_allies')]), description='Choose 2: Gain 7 life/Draw 1/Make 2 soldiers/Put a power Counter on each ally.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Mind Control",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_gain_control_target('enemy_unit', max_cost=2), description='Gain control over enemy cost 2 or less.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Splitting Arrow",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_damage_target_unit(3), description='Deal 3 damage divided.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Empowerment",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_add_counter('power', 2, target='self'), description='Put 2 power counters on up to 2 units.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Call from Beyond",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_deploy_from_graveyard(cost_max=2), description='Deploy unit cost 2 or less from graveyard.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Purge of Officials",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_force_sacrifice(2), description='Opponent sacrifices 2 units.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Divination Flare",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_draw(1), eff_damage_target_unit(3)]), description='Look at top 3/draw 1/deal 3 damage.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Best Possible Time",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_cleanse_enemies_life_swing(), description='Remove counters status each enemy life swing.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Judgment Day",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_destroy_target('all_units'), description='Destroy all units.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Dominate Mind",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_gain_control_target('enemy_unit', max_cost=100), description='Gain control over an enemy.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Final Breath",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_deploy_from_graveyard(subtype=None), eff_deploy_from_graveyard(cost_max=100)]), description='Deploy a unit from graveyard.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Mental Collapse",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_discard_target(2, target='opponent', random_discard=True), description='Opponent discards 2 cards.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Reinforcements",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_reveal_top_deploy(6, 2, 2), description='Reveal top 6 deploy up to 2 cost 2 or less.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Mass Flight",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_add_counter('power', 2, target='all_allies'), description='Put 2 power counters on each ally and give fly this turn.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Sudden Deployment",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_deploy_from_hand_free(), description='Deploy unit from hand for free.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Surveyor's Gaze",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=4,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_draw(4), eff_damage_target_unit(4)]), description='draw 4 discard 2 deal 4 damage.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Plague Cloud",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_add_counter('weak', 4, target='enemy'), description='Put 4 weak counters on each enemy.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Echoing Mastery",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_refresh_activation_all_allies(), description='Ally units can activate twice this turn.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Total Ruin",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=6,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_damage_target(6), eff_opp_discard_sac_lose(3, 3, 6)]), description='Opponent discard 3 sacrifice 3 lose 6 life.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Titanic Strength",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=5,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_buff_target(7, 7, [PassiveEffect.OVERRUN], target='all_allies'), description='Ally units gain +7/+7 and overrun this turn.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Ultimate Knowledge",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=7,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_draw(7), eff_play_from_hand_free()]), description='Draw 7 then play card for free from hand.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Absolute Void",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=5,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_erase_all_enemies(), description='Erase all enemy units.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Mass Resurrection",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=5,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_wrath_and_reanimate(), description='Destroy all then deploy from each graveyard.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Secret Portal",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=5,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_deploy_reserve_pay_kicker(), description='Deploy from reserve (option to pay extra for 2nd).')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Runic Sacrifice",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=3,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_sacrifice_to_deploy_reserve(), description='Sacrifice unit to deploy from reserve.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Merchant's Dilemma",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=2,
    rarity=Rarity.RARE,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_gifts_ungiven_reserve(), description='Select 3 from reserve. Opponent picks 1 to discard. Add other 2 to hand.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Pact of Wisdom",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=1,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_pay_x_coins_draw_x_gain_2x_life(), description='Pay X coins to draw X and gain 2X life.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Pact of War",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_reveal_deploy_cost_x(), description='Reveal X from top of deck then deploy each unit with cost X or less and discard the rest.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Destiny's Call",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_x_counters_all_x_life_swing(), description='Put X power counters on each ally then put X weak counters on each enemy. You gain X life and your opponent loses X life.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Wurm Call",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.EPIC,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_make_x_x_wurm_conditional_deploy(10), description='Make X/X Wurm token. If X=10+ deploy Wurm from reserve.')],
    is_token=False,
    is_unique=False
))

ALL_CARDS.append(CardTemplate(
    name="Cycle of Fate",
    card_type=CardType.SUPPORT,
    subtype=CardSubtype.NULL,
    cost=0,
    rarity=Rarity.COMMON,
    base_attack=0,
    base_defense=0,
    passives=[],
    effects=[Effect(trigger=TriggerType.NONE, behavior=eff_composite([eff_draw(1), eff_discard_to_draw(1, 1)]), description='Discard 1 to draw 1.')],
    is_token=False,
    is_unique=False
))


CARD_TEMPLATES = ALL_CARDS
