from __future__ import annotations
import csv
import os
import random
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple, Callable, Any
from enums import CardType, CardSubtype, Rarity, Phase, StatusEffect, TriggerType, PassiveEffect, ActionType, Zone
from actions import ChooseOptionAction, Action


def _request_choice(game, kind, candidates, count, prompt, callback, prefer="best", revealed=None, min_count=None):
    """Post a ChoiceRequest onto the engine, or immediately auto-resolve for AI.

    revealed: optional full list of cards to display in the gallery (candidates is
    the selectable subset). If None, revealed == candidates.
    """
    # Lazy import to avoid circular dependency
    from systems.match_engine import ChoiceRequest
    if not candidates:
        return
    max_count = max(0, min(count, len(candidates)))
    req_min = max_count if min_count is None else max(0, min(min_count, max_count))
    game.pending_choice = ChoiceRequest(
        kind=kind,
        candidates=list(candidates),
        count=max_count,
        min_count=req_min,
        prompt=prompt,
        callback=callback,
        prefer=prefer,
        revealed=list(revealed) if revealed is not None else None,
    )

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
        if self.has_passive(PassiveEffect.CANNOT_DEFEND): return False
        return True

    def can_activate(self) -> bool:
        if self.is_paralyzed(): return False
        if self.activated_this_turn: return False
        if self.deployed_this_turn and not self.has_passive(PassiveEffect.DASH): return False
        return True

# --- Effect Factories ---

def eff_composite(effects_list):
    """Run a sequence of effects, properly chaining through any pending choices.

    When an intermediate effect posts a pending_choice, the remaining effects are
    wrapped into the choice callback so they fire after the player resolves the
    choice — rather than being silently abandoned.
    """
    def _run(game, source, controller, remaining, **kwargs):
        while remaining:
            eff = remaining.pop(0)
            eff(game, source, controller, **kwargs)
            if game.pending_choice is not None and remaining:
                # Wrap the posted callback so remaining effects fire after resolution
                orig_cb = game.pending_choice.callback
                rest = list(remaining)
                remaining.clear()
                def _wrap(chosen, _orig=orig_cb, _rest=rest,
                          _g=game, _s=source, _c=controller, _kw=kwargs):
                    _orig(chosen)
                    _run(_g, _s, _c, list(_rest), **_kw)
                game.pending_choice.callback = _wrap

    def fn(game, source, controller, **kwargs):
        _run(game, source, controller, list(effects_list), **kwargs)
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
        if not targets:
            return False
        pidx = _pidx(game, controller)
        def _apply(chosen):
            t = chosen[0]
            t.activated_this_turn = True
            game.log("EXHAUST", {"card": t.name})
        if pidx == 0:
            _request_choice(game, "target_own_field", targets, 1, "Choose an ally to exhaust", _apply, prefer="worst")
        else:
            _apply([random.choice(targets)])
        return True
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
        if not candidates:
            return
        pidx = _pidx(game, controller)
        def _apply(chosen):
            u = chosen[0]
            if u in controller.field_units:
                game.sacrifice_unit(u, controller)

            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                for _ in range(amount): controller.draw()
            game.log("SACRIFICE_GAIN", {"card": u.name, "resource": resource, "amount": amount})
        if pidx == 0:
            _request_choice(game, "target_own_field", candidates, 1, "Choose an ally to sacrifice", _apply, prefer="worst")
        else:
            _apply([random.choice(candidates)])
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
        pidx = _pidx(game, controller)
        candidates = [u for u in controller.field_units if u != source]
        if subtype:
            candidates = [u for u in candidates if u.subtype.name == subtype]
        if cost_min > 0:
            candidates = [u for u in candidates if u.cost >= cost_min]
        if not candidates:
            return

        def _apply(chosen):
            sac = chosen[0]
            if sac in controller.field_units:
                game.sacrifice_unit(sac, controller)
                game.log("SACRIFICE_TO_DEPLOY", {"sacrificed": sac.name, "deployed": source.name})

        if pidx == 0:
            _request_choice(game, "target_own_field", candidates, 1,
                            "Choose an ally to sacrifice", _apply, prefer="worst")
        else:
            _apply([random.choice(candidates)])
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
                game.sacrifice_unit(u, controller)
                count += 1
        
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
        pidx = _pidx(game, controller)
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        if not candidates:
            return

        def _apply(chosen):
            card = chosen[0]
            if card in controller.graveyard:
                controller.graveyard.remove(card)
                controller.field_units.append(card)
                for p in passives:
                    if p not in card.passives:
                        card.passives.append(p)
                game.log("DEPLOY_GRAVEYARD_BUFF", {"card": card.name, "passives": [p.name for p in passives]})

        if pidx == 0:
            _request_choice(game, "target_graveyard", candidates, 1,
                            "Choose a unit from your graveyard to deploy with buffs", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn

def eff_play_from_hand_free(subtype_name=None, card_type=None):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        candidates = [c for c in controller.hand]
        if card_type:
            candidates = [c for c in candidates if c.card_type == card_type]
        if subtype_name:
            candidates = [c for c in candidates if subtype_name.lower() in c.subtype.value.lower() or subtype_name.lower() in c.name.lower()]
        candidates = [c for c in candidates if c.card_type in (CardType.UNIT, CardType.SUPPORT)]
        if not candidates:
            return

        def _apply(chosen):
            card = chosen[0]
            if card in controller.hand:
                controller.hand.remove(card)
                if card.card_type == CardType.UNIT:
                    controller.field_units.append(card)
                elif card.card_type == CardType.SUPPORT:
                    game._fire_trigger_card(controller, card, TriggerType.ENTER)
                    controller.graveyard.append(card)
                game.log("PLAY_FREE", {"card": card.name})

        if pidx == 0:
            _request_choice(game, "target_hand", candidates, 1,
                            "Choose a card from your hand to play for free", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn

def eff_protect_allies_while_defending():
    def fn(game, source, controller, **kwargs):
        game.log("PROTECT_ALLIES", {"source": source.name})
    return fn

def eff_force_sacrifice(count: int):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - _pidx(game, controller)]
        candidates = sorted(list(opponent.field_units), key=lambda u: u.cost)
        sacrificed = 0
        for u in candidates:
            if sacrificed >= count: break
            if u in opponent.field_units:
                game.sacrifice_unit(u, opponent)
                sacrificed += 1
        game.log("FORCE_SACRIFICE", {"player": opponent.name, "count": sacrificed})
    return fn

def eff_return_target_hand(target_type="enemy_unit"):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opp = game.players[1 - pidx]
        if target_type == "enemy_unit":
            targets = list(opp.field_units)
        elif target_type == "ally_unit":
            targets = [u for u in controller.field_units if u != source]
        else:
            targets = []
        if not targets:
            return
        def _apply(chosen):
            t = chosen[0]
            if t in opp.field_units:
                opp.field_units.remove(t)
                opp.hand.append(t)
            elif t in controller.field_units:
                controller.field_units.remove(t)
                controller.hand.append(t)
            game.log("RETURN_HAND", {"card": t.name})
        if pidx == 0:
            kind = "target_opp_field" if target_type == "enemy_unit" else "target_own_field"
            _prefer = "best" if target_type == "enemy_unit" else "worst"
            _request_choice(game, kind, targets, 1, "Choose a unit to return to hand", _apply, prefer=_prefer)
        else:
            _apply([random.choice(targets)])
    return fn

def eff_discard_to_draw(discard_count=1, draw_count=1):
    def fn(game, source, controller, **kwargs):
        if len(controller.hand) < discard_count:
            return
        pidx = _pidx(game, controller)
        def _apply(chosen):
            for c in chosen:
                if c in controller.hand:
                    controller.hand.remove(c)
                    controller.graveyard.append(c)
            for _ in range(draw_count):
                if controller.deck:
                    controller.hand.append(controller.deck.pop(0))
            game.log("DISCARD_DRAW", {"discard": discard_count, "draw": draw_count})
        if pidx == 0:
            _request_choice(game, "target_hand", list(controller.hand), discard_count,
                            f"Choose {discard_count} card(s) to discard", _apply, prefer="worst")
        else:
            _apply(random.sample(list(controller.hand), discard_count))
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
        top_cards = list(controller.deck[:available])
        if not top_cards: return
        pidx = _pidx(game, controller)
        def _apply(chosen):
            added = []
            for c in chosen:
                if c in controller.deck:
                    controller.deck.remove(c)
                    controller.hand.append(c)
                    added.append(c)
            # Remaining top cards go to the bottom
            rest = [c for c in top_cards if c not in added and c in controller.deck]
            for c in rest:
                controller.deck.remove(c)
                controller.deck.append(c)
            game.log("LOOK_ADD", {"look": look, "add": add, "added": [c.name for c in added]})
        if pidx == 0:
            _request_choice(game, "target_deck", top_cards, add,
                            f"Look at top {look}: choose {add} to add to hand", _apply, prefer="best")
        else:
            to_add = random.sample(top_cards, min(len(top_cards), add))
            _apply(to_add)
    return fn

def eff_pod(cost_increase=1):
    def fn(game, source, controller, **kwargs):
        sac_cands = [u for u in controller.field_units if u != source]
        if not sac_cands: return
        pidx = _pidx(game, controller)

        def _after_sac(sac_chosen):
            sac = sac_chosen[0]
            if sac not in controller.field_units: return
            game.sacrifice_unit(sac, controller)

            target_cost = sac.cost + cost_increase
            targets = [c for c in controller.deck if c.card_type == CardType.UNIT and c.cost == target_cost]
            if not targets:
                targets = [c for c in controller.reserve if c.card_type == CardType.UNIT and c.cost == target_cost]
            if not targets: return

            def _deploy(deploy_chosen):
                deploy = deploy_chosen[0]
                if deploy in controller.deck: controller.deck.remove(deploy)
                elif deploy in controller.reserve: controller.reserve.remove(deploy)
                controller.field_units.append(deploy)
                game.log("POD_EFFECT", {"sacrificed": sac.name, "deployed": deploy.name})

            if pidx == 0:
                # Show reserve/deck gallery for the deploy target
                zone = "target_reserve" if any(t in controller.reserve for t in targets) else "target_deck"
                _request_choice(game, zone, targets, 1, f"Deploy a {target_cost}-cost unit", _deploy, prefer="best")
            else:
                _deploy([random.choice(targets)])

        if pidx == 0:
            _request_choice(game, "target_own_field", sac_cands, 1, "Choose a unit to sacrifice", _after_sac, prefer="worst")
        else:
            _after_sac([random.choice(sac_cands)])
    return fn

def eff_reveal_top_deploy(look=1, deploy_count=1, cost_max=100):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        available = min(len(controller.deck), look)
        top_cards = controller.deck[:available]
        
        valid_targets = [c for c in top_cards if c.card_type == CardType.UNIT and c.cost <= cost_max]
        
        pidx = _pidx(game, controller)
        
        def _apply(chosen):
            deployed = []
            for c in chosen:
                if c in top_cards and c in controller.deck:
                    controller.deck.remove(c)
                    controller.field_units.append(c)
                    deployed.append(c)
                    
            remaining = [c for c in top_cards if c not in deployed]
            for c in remaining:
                if c in controller.deck: controller.deck.remove(c)
                controller.graveyard.append(c)
                
            game.log("REVEAL_DEPLOY", {"looked": available, "deployed": [c.name for c in deployed]})

        if not valid_targets:
            _apply([])
        elif pidx == 0:
            max_sel = min(len(valid_targets), deploy_count)
            cost_str = f" (cost ≤{cost_max})" if cost_max < 100 else ""
            prompt = f"Reveal top {available}: deploy up to {max_sel} unit{cost_str} — greyed cards can't be deployed"
            _request_choice(
                game, "target_deck", valid_targets, max_sel, prompt, _apply,
                prefer="best", revealed=list(top_cards), min_count=0
            )
        else:
            _apply(random.sample(valid_targets, min(len(valid_targets), deploy_count)))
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
        elif card.card_type == CardType.SUPPORT:
            game._fire_trigger_card(controller, card, TriggerType.ENTER)
            controller.graveyard.append(card)
        game.log("PLAY_TOP_FREE", {"card": card.name})
    return fn

def eff_make_x_x_wurm_conditional_deploy(threshold=10):
    def fn(game, source, controller, **kwargs):
        x = controller.coins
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
            wurms = [c for c in controller.reserve if c.subtype == CardSubtype.WURM]
            if wurms:
                pidx = _pidx(game, controller)
                def _deploy(chosen):
                    w = chosen[0]
                    if w in controller.reserve:
                        controller.reserve.remove(w)
                    controller.field_units.append(w)
                    game.log("MAKE_X_WURM", {"x": x})
                if pidx == 0:
                    _request_choice(game, "target_reserve", wurms, 1,
                                    "Choose a Wurm to deploy from reserve", _deploy, prefer="best")
                else:
                    _deploy([random.choice(wurms)])
                return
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
        pidx = _pidx(game, controller)

        # Step 1: player picks 3 from reserve
        all_res = list(controller.reserve)
        def _after_select(chosen_3):
            # chosen_3 is what the player selected to reveal
            remaining = [c for c in chosen_3]
            # Step 2: opponent discards one (always random — opponent has no UI here)
            to_discard = random.choice(remaining)
            remaining.remove(to_discard)
            if to_discard in controller.reserve:
                controller.reserve.remove(to_discard)
                controller.graveyard.append(to_discard)
            for c in remaining:
                if c in controller.reserve:
                    controller.reserve.remove(c)
                    controller.hand.append(c)
            game.log("GIFTS_RESERVE", {"discarded": to_discard.name,
                                        "added": [c.name for c in remaining]})

        if pidx == 0:
            _request_choice(game, "target_reserve", all_res, 3,
                            "Choose 3 cards from your reserve to reveal", _after_select, prefer="best")
        else:
            _after_select(random.sample(all_res, 3))
    return fn

def eff_sacrifice_subtype_reward(subtype, count, reward_type, amount):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u.subtype == subtype]
        if len(candidates) >= count:
            to_sac = random.sample(candidates, count)
            for u in to_sac:
                if u in controller.field_units:
                    game.sacrifice_unit(u, controller)

            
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
        opp = game.players[1 - _pidx(game, controller)]
        for u in list(controller.field_units):
            game.destroy_unit(controller, u)
        for u in list(opp.field_units):
            game.destroy_unit(opp, u)

        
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
        cands = [c for c in controller.reserve if c.card_type == CardType.UNIT]
        if not cands: return
        pidx = _pidx(game, controller)

        def _deploy_first(chosen):
            c = chosen[0]
            if c in controller.reserve:
                controller.reserve.remove(c)
            controller.field_units.append(c)
            # Kicker: optionally pay c.cost to also deploy a second unit
            second_cands = [x for x in controller.reserve if x != c and x.card_type == CardType.UNIT]
            if second_cands and controller.coins >= c.cost:
                def _deploy_second(chosen2):
                    c2 = chosen2[0]
                    if c2 in controller.reserve:
                        controller.reserve.remove(c2)
                    controller.coins -= c.cost
                    controller.field_units.append(c2)
                    game.log("DEPLOY_RESERVE_KICKER", {"first": c.name, "second": c2.name})
                if pidx == 0:
                    _request_choice(game, "target_reserve", second_cands, 1,
                                    f"Pay {c.cost} coins to also deploy a second unit?", _deploy_second, prefer="best")
                else:
                    _deploy_second([random.choice(second_cands)])
            else:
                game.log("DEPLOY_RESERVE", {"card": c.name})

        if pidx == 0:
            _request_choice(game, "target_reserve", cands, 1,
                            "Choose a unit to deploy from your reserve", _deploy_first, prefer="best")
        else:
            _deploy_first([random.choice(cands)])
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
        pidx = _pidx(game, controller)
        cands = [c for c in controller.graveyard]
        if target_type == "unit":
            cands = [c for c in cands if c.card_type == CardType.UNIT]
        if not cands:
            return

        def _apply(chosen):
            c = chosen[0]
            if c in controller.graveyard:
                controller.graveyard.remove(c)
                controller.hand.append(c)
            game.log("GRAVEYARD_TO_HAND", {"card": c.name})

        if pidx == 0:
            _request_choice(game, "target_graveyard", cands, 1,
                            "Choose a card from your graveyard to return to hand", _apply, prefer="best")
        else:
            _apply([random.choice(cands)])
    return fn

def eff_opponent_chooses_discard(n: int = 1):
    """Opponent chooses n cards from their own hand to discard."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opp = game.players[1 - pidx]
        if not opp.hand or len(opp.hand) < n:
            return
        count = min(n, len(opp.hand))

        def _apply(chosen):
            for c in chosen:
                if c in opp.hand:
                    opp.hand.remove(c)
                    opp.graveyard.append(c)
                    game.log("DISCARD", {"player": opp.name, "card": c.name})

        if pidx == 0:
            _request_choice(game, "target_hand", list(opp.hand), count,
                            "Choose card(s) to discard (opponent's effect)", _apply, prefer="worst")
        else:
            _apply(random.sample(list(opp.hand), count))
    return fn

def eff_pay_coins_draw_discard(pay: int, draw_n: int, discard_n: int):
    """Pay coins, draw draw_n, then controller chooses discard_n to discard."""
    def fn(game, source, controller, **kwargs):
        if controller.coins < pay:
            return
        controller.coins -= pay
        for _ in range(draw_n):
            controller.draw()
        if len(controller.hand) < discard_n:
            return
        eff_discard_target(discard_n, target="self")(game, source, controller, **kwargs)
        game.log("PAY_DRAW_DISCARD", {"pay": pay, "draw": draw_n, "discard": discard_n})
    return fn

def eff_weak_ally_gain_coin():
    """Put a weak counter on an ally of controller's choice; gain 1 coin."""
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source]
        if not candidates:
            return
        pidx = _pidx(game, controller)

        def _apply(chosen):
            t = chosen[0]
            t.add_weak(1)
            controller.coins += 1
            game.log("WEAK_ALLY_GAIN_COIN", {"target": t.name})

        if pidx == 0:
            _request_choice(game, "target_own_field", candidates, 1,
                            "Choose an ally to put a weak counter on (gain 1 coin)", _apply, prefer="worst")
        else:
            _apply([random.choice(candidates)])
    return fn

def eff_graveyard_subtype_to_hand(subtype, count: int):
    """Add up to count cards of subtype from graveyard to hand."""
    def fn(game, source, controller, **kwargs):
        cands = [c for c in controller.graveyard if c.subtype == subtype]
        if not cands:
            return
        take = min(count, len(cands))
        pidx = _pidx(game, controller)

        def _apply(chosen):
            for c in chosen:
                if c in controller.graveyard:
                    controller.graveyard.remove(c)
                    controller.hand.append(c)
                    game.log("GRAVEYARD_TO_HAND", {"card": c.name})

        if pidx == 0:
            _request_choice(
                game, "target_graveyard", cands, take,
                f"Choose up to {take} {subtype.name}(s) to add to hand",
                _apply, prefer="best", min_count=0
            )
        else:
            _apply(random.sample(cands, take))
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
        pidx = _pidx(game, controller)
        candidates = list(controller.graveyard)
        if not candidates:
            return

        def _apply(chosen):
            c = chosen[0]
            if c in controller.graveyard:
                controller.graveyard.remove(c)
                controller.deck.append(c)
            game.log("GRAVEYARD_TO_BOTTOM", {"card": c.name})

        if pidx == 0:
            _request_choice(game, "target_graveyard", candidates, 1,
                            "Choose a card from your graveyard to put on the bottom of your deck", _apply, prefer="worst")
        else:
            _apply([random.choice(candidates)])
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
        pidx = _pidx(game, controller)
        candidates = [c for c in controller.hand if c.card_type == CardType.UNIT]
        if not candidates:
            return

        def _apply(chosen):
            c = chosen[0]
            if c in controller.hand:
                controller.hand.remove(c)
                controller.field_units.append(c)
            game.log("DEPLOY_HAND_FREE", {"card": c.name})

        if pidx == 0:
            _request_choice(game, "target_hand", candidates, 1,
                            "Choose a unit from your hand to deploy for free", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn

def eff_sacrifice_to_deploy_reserve():
    def fn(game, source, controller, **kwargs):
        sac_cands = list(controller.field_units)
        if not sac_cands: return
        res_units = [c for c in controller.reserve if c.card_type == CardType.UNIT]
        if not res_units: return
        pidx = _pidx(game, controller)

        def _after_sac(sac_chosen):
            sac = sac_chosen[0]
            if sac in controller.field_units:
                game.sacrifice_unit(sac, controller)

            def _deploy(deploy_chosen):
                d = deploy_chosen[0]
                if d in controller.reserve:
                    controller.reserve.remove(d)
                controller.field_units.append(d)
                game.log("SAC_DEPLOY_RESERVE", {"sac": sac.name, "deploy": d.name})
            if pidx == 0:
                _request_choice(game, "target_reserve", res_units, 1,
                                "Choose a unit to deploy from your reserve", _deploy, prefer="best")
            else:
                _deploy([random.choice(res_units)])

        if pidx == 0:
            _request_choice(game, "target_own_field", sac_cands, 1,
                            "Choose a unit to sacrifice", _after_sac, prefer="worst")
        else:
            _after_sac([random.choice(sac_cands)])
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
        if not controller.reserve: return
        cands = list(controller.reserve)
        pidx = _pidx(game, controller)
        def _apply(chosen):
            added = []
            for c in chosen:
                if c in controller.reserve:
                    controller.reserve.remove(c)
                    controller.hand.append(c)
                    added.append(c)
            game.log("RESERVE_TO_HAND", {"cards": [c.name for c in added]})
        if pidx == 0:
            _request_choice(game, "target_reserve", cands, count,
                            f"Choose {count} card(s) from your reserve to add to hand", _apply, prefer="best")
        else:
            _apply(random.sample(cands, min(len(cands), count)))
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
        pidx = _pidx(game, controller)

        def _discard_random(p, count):
            count = min(len(p.hand), count)
            for card in random.sample(p.hand, count):
                p.hand.remove(card)
                p.graveyard.append(card)
                game.log("DISCARD", {"player": p.name, "card": card.name})

        if target == "opponent" or target == "both":
            opp = game.players[1 - pidx]
            if opp.hand:
                _discard_random(opp, n)

        if target == "self" or target == "both":
            if not controller.hand:
                return
            if random_discard or pidx != 0:
                _discard_random(controller, n)
            else:
                def _apply(chosen):
                    for card in chosen:
                        if card in controller.hand:
                            controller.hand.remove(card)
                            controller.graveyard.append(card)
                            game.log("DISCARD", {"player": controller.name, "card": card.name})
                _request_choice(game, "target_hand", list(controller.hand), n,
                                f"Choose {n} card(s) to discard", _apply, prefer="worst")
    return fn

def eff_damage_target(amount: int):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]

        def _apply(chosen):
            target = chosen[0]
            if isinstance(target, CardInstance):
                target.damage_taken += amount
                game.log("DAMAGE_UNIT", {"target": target.name, "amount": amount})
                game._cleanup_dead_units()
            else:
                target.life_points -= amount
                target.life_lost_this_turn += amount
                game.log("DAMAGE", {"player": target.name, "amount": amount, "source": source.name})

        if pidx == 0:
            candidates = list(opponent.field_units) + [opponent]
            _request_choice(game, "target_damage", candidates, 1,
                            f"Deal {amount} damage — choose a target", _apply, prefer="best")
        else:
            _apply([random.choice(list(opponent.field_units) + [opponent])])
    return fn

def eff_damage_target_unit(amount: int):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        candidates = list(opponent.field_units)
        if not candidates:
            return

        def _apply(chosen):
            t = chosen[0]
            t.damage_taken += amount
            game.log("DAMAGE_UNIT", {"target": t.name, "amount": amount})
            game._cleanup_dead_units()

        if pidx == 0:
            _request_choice(game, "target_opp_field", candidates, 1,
                            f"Choose an enemy unit to deal {amount} damage to", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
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

def eff_damage_all_enemies(amount: int):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        for u in list(opponent.field_units):
            u.damage_taken += amount
            game.log("DAMAGE_UNIT", {"target": u.name, "amount": amount})
        game._cleanup_dead_units()
    return fn

def eff_damage_opponent_direct(amount: int):
    """Deal amount damage directly to opponent LP — no unit targeting."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        opponent.life_points -= amount
        opponent.life_lost_this_turn += amount
        game.log("DAMAGE", {"player": opponent.name, "amount": amount, "source": source.name})
    return fn

def eff_gain_life_per_ally_power_counter():
    """Gain 1 life for each power counter on ALL friendly units (including self)."""
    def fn(game, source, controller, **kwargs):
        total = sum(u.counters.get("power", 0) for u in controller.field_units)
        if total > 0:
            controller.life_points += total
            game.log("HEAL", {"player": controller.name, "amount": total})
    return fn

def eff_damage_all_other_units(amount: int):
    """Deal amount damage to every unit on the field except the source."""
    def fn(game, source, controller, **kwargs):
        targets = []
        for p in game.players:
            targets.extend(u for u in p.field_units if u != source)
        for u in targets:
            u.damage_taken += amount
            game.log("DAMAGE_UNIT", {"target": u.name, "amount": amount})
        game._cleanup_dead_units()
    return fn

def eff_grant_overrun_allies_this_turn():
    """Grant Overrun to all other allied units until end of turn."""
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            if u != source and PassiveEffect.OVERRUN not in u.passives:
                u.passives.append(PassiveEffect.OVERRUN)
                game.log("BUFF", {"card": u.name, "effect": "overrun"})
    return fn

def eff_reserve_to_top_deck(count: int = 1):
    def fn(game, source, controller, **kwargs):
        if not controller.reserve: return
        cands = list(controller.reserve)
        pidx = _pidx(game, controller)
        def _apply(chosen):
            for card in chosen:
                if card in controller.reserve:
                    controller.reserve.remove(card)
                    controller.deck.insert(0, card)
            game.log("RESERVE_TO_TOP", {"player": controller.name,
                                         "cards": [c.name for c in chosen]})
        if pidx == 0:
            _request_choice(game, "target_reserve", cands, count,
                            f"Choose {count} card(s) from reserve to put on top of deck", _apply, prefer="best")
        else:
            _apply(random.sample(cands, min(len(cands), count)))
    return fn

def eff_send_enemy_top_deck():
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        candidates = list(opponent.field_units)
        if not candidates:
            return

        def _apply(chosen):
            t = chosen[0]
            if t in opponent.field_units:
                opponent.field_units.remove(t)
                if not t.is_token:
                    opponent.deck.insert(0, t)
                    game.log("BOUNCE_TOP", {"target": t.name})
                else:
                    game.log("BOUNCE_TOKEN_DESTROY", {"target": t.name})

        if pidx == 0:
            _request_choice(game, "target_opp_field", candidates, 1,
                            "Choose an enemy unit to send to the top of their deck", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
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
        pidx = _pidx(game, controller)

        def _apply_buff(targets):
            for t in targets:
                t.current_attack += atk
                t.current_defense += def_val
                if keywords:
                    for k in keywords:
                        if k not in t.passives:
                            t.passives.append(k)
                game.log("BUFF", {"card": t.name, "atk": atk, "def": def_val})

        if target == "self":
            _apply_buff([source])
        elif target == "another":
            candidates = [u for u in controller.field_units if u != source]
            if not candidates:
                return
            if pidx == 0:
                def _cb(chosen): _apply_buff(chosen)
                _request_choice(game, "target_own_field", candidates, 1,
                                f"Choose an ally to buff (+{atk}/+{def_val})", _cb, prefer="best")
            else:
                _apply_buff([random.choice(candidates)])
        elif target in ("all_allies", "all_allies_except_self"):
            pool = controller.field_units if target == "all_allies" else [u for u in controller.field_units if u != source]
            _apply_buff(list(pool))
        elif target == "all_tokens":
            _apply_buff([u for u in controller.field_units if u.is_token])
    return fn

def eff_add_status_target(status, target_type="enemy_unit"):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]

        if target_type == "all_enemies":
            for t in opponent.field_units:
                if status not in t.status_effects:
                    t.status_effects.append(status)
                game.log("STATUS", {"card": t.name, "status": status.name})
            return

        # Single enemy — ask player
        candidates = list(opponent.field_units)
        if not candidates:
            return

        def _apply(chosen):
            t = chosen[0]
            if status not in t.status_effects:
                t.status_effects.append(status)
            game.log("STATUS", {"card": t.name, "status": status.name})

        if pidx == 0:
            _request_choice(game, "target_opp_field", candidates, 1,
                            f"Choose an enemy to inflict {status.name}", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn

def eff_add_counter(counter_type: str, amount: int, target: str = "self", subtype=None):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]

        def _apply_counters(chosen):
            for t in chosen:
                t.counters[counter_type] = t.counters.get(counter_type, 0) + amount
                if counter_type == "power":
                    t.current_attack += amount
                    t.current_defense += amount
                elif counter_type == "weak":
                    t.current_attack = max(0, t.current_attack - amount)
                    t.current_defense = max(0, t.current_defense - amount)
                game.log("ADD_COUNTER", {"card": t.name, "type": counter_type, "amount": amount})

        if target == "self":
            _apply_counters([source])
        elif target in ("all_allies", "all_allies_except_self"):
            pool = list(controller.field_units) if target == "all_allies" else [u for u in controller.field_units if u != source]
            if subtype:
                pool = [u for u in pool if u.subtype == subtype]
            _apply_counters(pool)
        elif target == "another":
            candidates = [u for u in controller.field_units if u != source]
            if subtype:
                candidates = [u for u in candidates if u.subtype == subtype]
            if not candidates:
                return
            if pidx == 0:
                _request_choice(game, "target_own_field", candidates, 1,
                                f"Choose an ally to place a {counter_type} counter on", _apply_counters, prefer="best")
            else:
                _apply_counters([random.choice(candidates)])
        elif target == "enemy":
            candidates = list(opponent.field_units)
            if subtype:
                candidates = [u for u in candidates if u.subtype == subtype]
            if not candidates:
                return
            if pidx == 0:
                _request_choice(game, "target_opp_field", candidates, 1,
                                f"Choose an enemy to place a {counter_type} counter on", _apply_counters, prefer="best")
            else:
                _apply_counters([random.choice(candidates)])
        elif target == "all_enemies":
            for t in opponent.field_units:
                _apply_counters([t])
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
        pidx = _pidx(game, controller)
        candidates = [u for u in controller.field_units if u != source and u.cost >= min_cost]
        if len(candidates) < count:
            return

        def _apply(chosen):
            for u in chosen:
                if u in controller.field_units:
                    game.sacrifice_unit(u, controller)
                    game.log("SACRIFICE_COST", {"player": controller.name, "card": u.name, "min_cost": min_cost})

        if pidx == 0:
            prompt = f"Sacrifice {count} unit(s)" + (f" costing {min_cost}+ coins" if min_cost else "")
            _request_choice(game, "target_own_field", candidates, count, prompt, _apply, prefer="worst")
        else:
            _apply(random.sample(candidates, count))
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
                game.sacrifice_unit(source, controller)

                if resource == 'coins':
                    controller.coins += amount
                game.log("SACRIFICE_REWARD", {"card": source.name, "resource": resource, "amount": amount})
    return fn

def eff_sacrifice_unit(count: int = 1, target: str = "self_choice"):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        if target == "self_choice":
            candidates = list(controller.field_units)
        elif target == "another":
            candidates = [u for u in controller.field_units if u != source]
        else:
            candidates = []

        if len(candidates) < count:
            return

        def _apply(chosen):
            for u in chosen:
                if u in controller.field_units:
                    game.sacrifice_unit(u, controller)
                    game.log("SACRIFICE", {"player": controller.name, "card": u.name})

        if pidx == 0:
            _request_choice(game, "target_own_field", candidates, count,
                            "Choose a unit to sacrifice", _apply, prefer="worst")
        else:
            _apply(random.sample(candidates, count))
    return fn

def eff_force_sacrifice_target(target="opponent"):
    def fn(game, source, controller, **kwargs):
        p = game.players[1 - _pidx(game, controller)] if target == "opponent" else controller
        if p.field_units:
            u = random.choice(p.field_units)
            game.sacrifice_unit(u, p)

            game.log("FORCE_SACRIFICE", {"player": p.name, "card": u.name})
    return fn

def eff_destroy_target(type_str):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]

        # AoE types — no choice needed
        if "all" in type_str:
            targets = []
            if type_str == 'all_enemies':
                targets = list(opponent.field_units)
            elif type_str == 'all_allies':
                targets = [u for u in controller.field_units if u != source]
            elif type_str == 'all_units':
                targets = list(opponent.field_units) + [u for u in controller.field_units if u != source]
            count = 0
            for t in targets:
                owner = controller if t in controller.field_units else opponent
                if t in owner.field_units:
                    game.destroy_unit(owner, t)
                    count += 1
            game.log("DESTROY_ALL", {"type": type_str, "count": count})
            return

        # Single-target types — ask player
        if type_str in ('enemy_unit', 'unit'):
            candidates = list(opponent.field_units)
            kind = "target_opp_field"
        elif type_str == 'ally_unit':
            candidates = [u for u in controller.field_units if u != source]
            kind = "target_own_field"
        elif type_str == 'any_unit':
            candidates = list(opponent.field_units)  # prefer enemy
            kind = "target_opp_field"
        else:
            return

        if not candidates:
            return

        def _apply(chosen):
            t = chosen[0]
            owner = controller if t in controller.field_units else opponent
            if t in owner.field_units:
                game.destroy_unit(owner, t)
            game.log("DESTROY", {"card": t.name})

        if pidx == 0:
            _prefer = "best" if kind == "target_opp_field" else "worst"
            _request_choice(game, kind, candidates, 1, "Choose a unit to destroy", _apply, prefer=_prefer)
        else:
            _apply([random.choice(candidates)])
    return fn


def eff_scry(n: int):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        available = min(len(controller.deck), n)
        top_cards = list(controller.deck[:available])
        pidx = _pidx(game, controller)

        def _apply(to_bottom):
            for c in top_cards:
                if c in controller.deck:
                    controller.deck.remove(c)
            keep = [c for c in top_cards if c not in to_bottom]
            for c in reversed(keep):
                controller.deck.insert(0, c)
            for c in to_bottom:
                controller.deck.append(c)
            game.log("SCRY", {"player": controller.name, "amount": n, "sent_to_bottom": [c.name for c in to_bottom]})

        if pidx == 0:
            _request_choice(game, "target_deck", top_cards, len(top_cards),
                            f"Scry {n}: select cards to put on bottom, then [B] to confirm",
                            _apply, prefer="neutral")
        else:
            # AI: send worst cards (high cost with low ATK) to bottom
            worst = sorted(top_cards, key=lambda c: (c.current_attack or 0) - (c.cost or 0))
            _apply(worst[:max(0, len(top_cards) // 2)])
    return fn

def eff_gain_control_target(target_type: str, max_cost: int = 100):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        if target_type == "enemy_unit":
            candidates = [u for u in opponent.field_units if u.cost <= max_cost]
        else:
            candidates = []
        if not candidates:
            return

        def _apply(chosen):
            t = chosen[0]
            if t in opponent.field_units:
                opponent.field_units.remove(t)
                controller.field_units.append(t)
                t.owner_index = pidx
                game.log("CONTROL_CHANGE", {"unit": t.name, "new_controller": controller.name})

        if pidx == 0:
            cost_str = f" (cost ≤{max_cost})" if max_cost < 100 else ""
            _request_choice(game, "target_opp_field", candidates, 1,
                            f"Choose an enemy unit to take control of{cost_str}", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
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
        pidx = _pidx(game, controller)
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        if not candidates:
            return

        def _apply(chosen):
            card = chosen[0]
            if card in controller.graveyard:
                controller.graveyard.remove(card)
                controller.field_units.append(card)
                controller.life_points -= card.cost
                game.log("DEPLOY_GRAVEYARD_PAY_LIFE", {"player": controller.name, "card": card.name, "life_loss": card.cost})

        if pidx == 0:
            _request_choice(game, "target_graveyard", candidates, 1,
                            "Choose a unit from your graveyard to deploy (pay its cost in LP)", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn

def eff_deploy_from_graveyard(cost_max=100, subtype=None):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        if not candidates:
            return

        def _apply(chosen):
            card = chosen[0]
            if card in controller.graveyard:
                controller.graveyard.remove(card)
                controller.field_units.append(card)
            game.log("DEPLOY_GRAVEYARD", {"player": controller.name, "card": card.name})

        if pidx == 0:
            _request_choice(game, "target_graveyard", candidates, 1,
                            "Choose a unit from your graveyard to deploy", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn

def eff_deploy_from_graveyard_up_to(max_count=1, cost_max=100, subtype=None):
    """Deploy up to max_count units from graveyard."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        if not candidates:
            return

        pick_count = min(max_count, len(candidates))

        def _apply(chosen):
            for card in chosen:
                if card in controller.graveyard:
                    controller.graveyard.remove(card)
                    controller.field_units.append(card)
                    game.log("DEPLOY_GRAVEYARD", {"player": controller.name, "card": card.name})

        if pidx == 0:
            cost_str = f" (cost <= {cost_max})" if cost_max < 100 else ""
            _request_choice(
                game, "target_graveyard", candidates, pick_count,
                f"Choose up to {pick_count} unit(s) from your graveyard to deploy{cost_str}",
                _apply, prefer="best", min_count=0
            )
        else:
            k = random.randint(0, pick_count)
            if k > 0:
                _apply(random.sample(candidates, k))
    return fn

def eff_deploy_from_hand(cost_max=100):
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        candidates = [c for c in controller.hand if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if not candidates:
            return

        def _apply(chosen):
            c = chosen[0]
            if c in controller.hand:
                controller.hand.remove(c)
                controller.field_units.append(c)
            game.log("DEPLOY_HAND", {"player": controller.name, "card": c.name})

        if pidx == 0:
            cost_str = f" (cost ≤{cost_max})" if cost_max < 100 else ""
            _request_choice(game, "target_hand", candidates, 1,
                            f"Choose a unit to deploy{cost_str}", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn

def eff_search_reserve_hand(subtype=None, cost_max=100):
    def fn(game, source, controller, **kwargs):
        cands = list(controller.reserve)
        if subtype:
            cands = [c for c in cands if c.subtype == subtype]
        if cost_max < 100:
            cands = [c for c in cands if c.cost <= cost_max]
        if not cands: return
        pidx = _pidx(game, controller)
        def _apply(chosen):
            card = chosen[0]
            if card in controller.reserve:
                controller.reserve.remove(card)
                controller.hand.append(card)
            game.log("SEARCH_RESERVE", {"player": controller.name, "card": card.name})
        if pidx == 0:
            sub_label = subtype.name.title() if subtype else "any"
            _request_choice(game, "target_reserve", cands, 1,
                            f"Reveal a {sub_label} from your reserve — add to hand", _apply, prefer="best")
        else:
            _apply([random.choice(cands)])
    return fn

def eff_deploy_from_reserve(cost_max=100, subtype=None):
    def fn(game, source, controller, **kwargs):
        cands = [c for c in controller.reserve if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if subtype:
            cands = [c for c in cands if c.subtype == subtype]
        if not cands: return
        pidx = _pidx(game, controller)
        def _deploy(chosen):
            card = chosen[0]
            if card in controller.reserve:
                controller.reserve.remove(card)
            controller.field_units.append(card)
            game.log("DEPLOY_RESERVE", {"player": controller.name, "card": card.name})
        if pidx == 0:
            sub_label = subtype.name.title() if subtype else "unit"
            _request_choice(game, "target_reserve", cands, 1,
                            f"Deploy a {sub_label} from your reserve", _deploy, prefer="best")
        else:
            _deploy([random.choice(cands)])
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
    """Same as eff_scry — reveal top N, player picks which to send to bottom."""
    return eff_scry(n)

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
        if not targets:
            return False
        pidx = _pidx(game, controller)

        def _apply(chosen):
            t = chosen[0]
            t.activated_this_turn = True
            game.log("EXHAUST", {"card": t.name})

        if pidx == 0:
            _request_choice(game, "target_own_field", targets, 1, "Choose an ally to exhaust", _apply, prefer="worst")
        else:
            _apply([random.choice(targets)])
        return True
    return fn


def eff_exhaust_gain_resource(target_type: str, resource: str, amount: int):
    def fn(game, source, controller, **kwargs):
        targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        if not targets:
            return

        def _apply(chosen):
            t = chosen[0]
            t.activated_this_turn = True
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                for _ in range(amount):
                    controller.draw()
            game.log("EXHAUST_GAIN", {"card": t.name, "resource": resource, "amount": amount})

        pidx = _pidx(game, controller)
        if pidx == 0:
            _request_choice(game, "target_own_field", targets, 1, "Choose an ally to exhaust", _apply, prefer="worst")
        else:
            _apply([random.choice(targets)])
    return fn


def eff_sacrifice_gain_resource(amount: int, resource: str):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source]
        if not candidates:
            return

        def _apply(chosen):
            u = chosen[0]
            game.sacrifice_unit(u, controller)
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                for _ in range(amount):
                    controller.draw()
            game.log("SACRIFICE_GAIN", {"card": u.name, "resource": resource, "amount": amount})

        pidx = _pidx(game, controller)
        if pidx == 0:
            _request_choice(game, "target_own_field", candidates, 1, "Choose an ally to sacrifice", _apply, prefer="worst")
        else:
            _apply([random.choice(candidates)])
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


def eff_make_tokens(count, name, subtype, atk, def_val, passives=None):
    def fn(game, source, controller, **kwargs):
        p_list = passives or []
        for _ in range(count):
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
        game.log("MAKE_TOKENS", {"player": controller.name, "token": name, "count": count})
    return fn

def eff_rush_sacrifice(sac_name, draw_count=1):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u.name.lower() == sac_name.lower() and u != source]
        
        def _do_sac(chosen):
            game.sacrifice_unit(chosen[0], controller)
            for _ in range(draw_count):
                controller.draw()
            game.log("RUSH_SACRIFICE", {"player": controller.name, "sacrificed": sac_name})

        if candidates:
            if _pidx(game, controller) == 0:
                _request_choice(
                    game, "target_own_field", candidates, 1,
                    f"Rush: Sacrifice {sac_name} to draw {draw_count}?",
                    _do_sac, prefer="worst"
                )
            else:
                _do_sac([candidates[0]])
    return fn

def eff_harvest_sacrifice_gain(draw=0, coins=0, damage_opp_discard=False):
    def fn(game, source, controller, **kwargs):
        candidates = controller.field_units
        if not candidates: return

        def _do_effect(chosen):
            sacrificed = chosen[0]
            game.sacrifice_unit(sacrificed, controller)
            
            if draw > 0:
                for _ in range(draw): controller.draw()
            if coins > 0:
                controller.coins += coins
            
            if damage_opp_discard:
                opp = game.players[1 - _pidx(game, controller)]
                if opp.hand:
                    if _pidx(game, opp) == 0:
                        def _discard_choice(chosen_cards):
                            for x in chosen_cards:
                                if x in opp.hand:
                                    opp.hand.remove(x)
                                    opp.graveyard.append(x)
                                    game.log("DISCARD", {"player": opp.name, "card": x.name})
                        _request_choice(
                            game, "target_hand", list(opp.hand), 1,
                            "Choose a card to discard", _discard_choice, prefer="worst"
                        )
                    else:
                        picked = opp.hand.pop(random.randint(0, len(opp.hand) - 1))
                        opp.graveyard.append(picked)
                        game.log("DISCARD", {"player": opp.name, "card": picked.name})
                opp.life_points -= 3
                game.log("HARVEST_ATTACK", {"player": controller.name})
            else:
                game.log("HARVEST_GAIN", {"player": controller.name, "draw": draw, "coins": coins})

        if _pidx(game, controller) == 0:
            _request_choice(
                game, "target_own_field", candidates, 1,
                "Harvest: Sacrifice a unit", _do_effect, prefer="worst"
            )
        else:
             _do_effect([random.choice(candidates)])
    return fn

def eff_gain_coin_damage_self(coins: int, damage: int):
    def fn(game, source, controller, **kwargs):
        controller.coins += coins
        controller.life_points -= damage
        game.log("GAIN_COIN_DAMAGE_SELF", {"player": controller.name, "coins": coins, "damage": damage})
    return fn

def eff_discard_for_coins(max_cards: int):
    def fn(game, source, controller, **kwargs):
        if not controller.hand: return
        pidx = _pidx(game, controller)
        
        def _apply(chosen):
            count = len(chosen)
            for c in chosen:
                if c in controller.hand:
                    controller.hand.remove(c)
                    controller.graveyard.append(c)
            controller.coins += count
            game.log("DISCARD_FOR_COINS", {"player": controller.name, "count": count})

        if pidx == 0:
            _request_choice(
                game, "target_hand", list(controller.hand), max_cards,
                f"Discard up to {max_cards} cards to gain coins",
                _apply, prefer="worst", min_count=0
            )
        else:
            n = random.randint(0, min(len(controller.hand), max_cards))
            if n > 0:
                _apply(random.sample(controller.hand, n))
    return fn

def eff_graveyard_support_to_hand():
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.graveyard if c.card_type == CardType.SUPPORT]
        if not candidates: return
        
        def _apply(chosen):
            c = chosen[0]
            if c in controller.graveyard:
                controller.graveyard.remove(c)
                controller.hand.append(c)
                game.log("RETURN_SUPPORT", {"card": c.name})
        
        if _pidx(game, controller) == 0:
            _request_choice(game, "target_graveyard", candidates, 1, "Choose support to return", _apply)
        else:
            _apply([random.choice(candidates)])
    return fn


def eff_discard_n_gain_coins(discard_count: int, coins: int):
    """Discard discard_count cards from hand, then gain coins. Callback chains gain."""
    def fn(game, source, controller, **kwargs):
        if len(controller.hand) < discard_count:
            return
        pidx = _pidx(game, controller)
        def _apply(chosen):
            for c in chosen:
                if c in controller.hand:
                    controller.hand.remove(c)
                    controller.graveyard.append(c)
                    game.log("DISCARD", {"player": controller.name, "card": c.name})
            controller.coins += coins
            game.log("GAIN_COINS", {"player": controller.name, "amount": coins})
        if pidx == 0:
            _request_choice(game, "target_hand", list(controller.hand), discard_count,
                            f"Choose {discard_count} card(s) to discard, gain {coins} coins", _apply, prefer="worst")
        else:
            _apply(random.sample(list(controller.hand), min(len(controller.hand), discard_count)))
    return fn


def eff_damage_then_draw(damage: int, draw_n: int):
    """Deal damage to a chosen target then draw draw_n cards. Callback chains draw."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        candidates = list(opponent.field_units) + [opponent]
        def _apply(chosen):
            target = chosen[0]
            if isinstance(target, CardInstance):
                target.damage_taken += damage
                game.log("DAMAGE_UNIT", {"target": target.name, "amount": damage})
                game._cleanup_dead_units()
            else:
                target.life_points -= damage
                target.life_lost_this_turn += damage
                game.log("DAMAGE", {"player": target.name, "amount": damage, "source": source.name})
            for _ in range(draw_n):
                controller.draw()
                game.log("DRAW", {"player": controller.name, "amount": 1})
        if pidx == 0:
            _request_choice(game, "target_damage", candidates, 1,
                            f"Deal {damage} damage — choose a target", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn


def eff_buff_ally_then_draw(counter_amt: int, draw_n: int):
    """Put counter_amt power counters on a chosen ally, then draw draw_n cards. Callback chains draw."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        candidates = list(controller.field_units)
        def _after_draw():
            for _ in range(draw_n):
                controller.draw()
                game.log("DRAW", {"player": controller.name, "amount": 1})
        if not candidates:
            _after_draw()
            return
        def _apply(chosen):
            t = chosen[0]
            t.counters["power"] = t.counters.get("power", 0) + counter_amt
            t.current_attack += counter_amt
            t.current_defense += counter_amt
            game.log("ADD_COUNTER", {"card": t.name, "type": "power", "amount": counter_amt})
            _after_draw()
        if pidx == 0:
            _request_choice(game, "target_own_field", candidates, 1,
                            f"Choose an ally to put {counter_amt} power counter(s) on, then draw {draw_n}",
                            _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn


def eff_destroy_then_draw(draw_n: int):
    """Destroy a chosen enemy unit, then draw draw_n cards. Callback chains draw."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        candidates = list(opponent.field_units)
        def _after_draw():
            for _ in range(draw_n):
                controller.draw()
                game.log("DRAW", {"player": controller.name, "amount": 1})
        if not candidates:
            _after_draw()
            return
        def _apply(chosen):
            t = chosen[0]
            if t in opponent.field_units:
                game.destroy_unit(opponent, t)
            game.log("DESTROY", {"card": t.name})
            _after_draw()
        if pidx == 0:
            _request_choice(game, "target_opp_field", candidates, 1,
                            "Choose an enemy to destroy", _apply, prefer="best")
        else:
            _apply([random.choice(candidates)])
    return fn


def eff_damage_multi_target(amount: int, max_targets: int):
    """Deal amount damage to up to max_targets chosen targets (enemy units or opponent)."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        candidates = list(opponent.field_units) + [opponent]
        count = min(max_targets, len(candidates))
        if count == 0:
            return

        def _apply(chosen):
            for target in chosen:
                if isinstance(target, CardInstance):
                    target.damage_taken += amount
                    game.log("DAMAGE_UNIT", {"target": target.name, "amount": amount})
                else:
                    target.life_points -= amount
                    target.life_lost_this_turn += amount
                    game.log("DAMAGE", {"player": target.name, "amount": amount, "source": source.name})
            game._cleanup_dead_units()

        if pidx == 0:
            _request_choice(
                game, "target_damage", candidates, count,
                f"Deal {amount} damage - choose up to {count} target(s)",
                _apply, prefer="best", min_count=1
            )
        else:
            _apply(random.sample(candidates, count))
    return fn


def eff_grant_passive_all_allies(passive: PassiveEffect):
    """Grant a passive keyword to all allied field units."""
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            if passive not in u.passives:
                u.passives.append(passive)
        game.log("BUFF", {"player": controller.name, "effect": passive.name.lower()})
    return fn


def eff_discard_hand():
    """Discard all cards in controller's hand (no choice — whole hand goes to GY)."""
    def fn(game, source, controller, **kwargs):
        if not controller.hand:
            return
        for card in list(controller.hand):
            controller.graveyard.append(card)
            game.log("DISCARD", {"player": controller.name, "card": card.name})
        controller.hand.clear()
    return fn


def eff_destroy_multi_enemy(max_count: int):
    """Destroy up to max_count enemy units (player chooses which ones)."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        candidates = list(opponent.field_units)
        if not candidates:
            return
        actual = min(len(candidates), max_count)

        def _apply(chosen):
            for u in chosen:
                if u in opponent.field_units:
                    game.destroy_unit(opponent, u)
                    game.log("DESTROY", {"target": u.name})

        if pidx == 0:
            _request_choice(
                game, "target_opp_field", candidates, actual,
                f"Choose up to {max_count} enemies to destroy",
                _apply, prefer="best", min_count=0
            )
        else:
            targets = random.sample(candidates, actual)
            _apply(targets)
    return fn


def eff_damage_all_enemies_draw_per_kill(damage: int, draw_n: int):
    """Deal damage to all enemies; draw draw_n cards for each enemy destroyed."""
    def fn(game, source, controller, **kwargs):
        pidx = _pidx(game, controller)
        opponent = game.players[1 - pidx]
        before = set(id(u) for u in opponent.field_units)
        for u in list(opponent.field_units):
            u.damage_taken += damage
            game.log("DAMAGE_UNIT", {"target": u.name, "amount": damage})
        game._cleanup_dead_units()
        after = set(id(u) for u in opponent.field_units)
        killed = len(before) - len(after)
        if killed > 0:
            for _ in range(killed * draw_n):
                controller.draw()
            game.log("DRAW", {"player": controller.name, "count": killed * draw_n})
    return fn


def _effects_from_csv(effect_text: str) -> List[Effect]:
    """Build list of Effect from CSV effect column. Returns empty list if no effect or unknown."""
    if not effect_text or not effect_text.strip():
        return []
    e = effect_text.strip()
    effects_out = []

    def add(trigger: TriggerType, behavior, desc: str):
        effects_out.append(Effect(trigger=trigger, behavior=behavior, description=desc))

    # Enter - Opponent chooses and discards 1 card from hand.
    if "Opponent chooses and discards 1 card from hand" in e and "Enter" in e and "Attack" not in e and "Death" not in e:
        add(TriggerType.ENTER, eff_opponent_chooses_discard(1), e)

    # Death - Make two 0/2 plant tokens, then gain 7 life.
    if "Death" in e and "Make two 0/2 plant tokens" in e:
        beh = eff_composite([
            eff_make_tokens(2, "Plant Token", CardSubtype.PLANT, 0, 2),
            eff_heal_self(7)
        ])
        add(TriggerType.DEATH, beh, e)
        return effects_out
    
    # Defend - Make a 0/2 plant token, then gain 3 life.
    if "Defend" in e and "Make a 0/2 plant token" in e:
        beh = eff_composite([
            eff_make_tokens(1, "Plant Token", CardSubtype.PLANT, 0, 2),
            eff_heal_self(3)
        ])
        add(TriggerType.DEFEND, beh, e)
        return effects_out

    # Death - Add this card to hand, then gain 6 life.
    if "Death" in e and "Add this card to hand" in e and "gain 6 life" in e:
        add(TriggerType.DEATH, eff_composite([eff_return_self_hand(), eff_heal_self(6)]), e)
        return effects_out
    # Death - Add this card to hand.
    if "Death" in e and "Add this card to hand" in e:
        add(TriggerType.DEATH, eff_return_self_hand(), e)
        return effects_out

    # Rush - Sacrifice Dark Caterpillar to deploy this unit. If you do, draw 1 card.
    if "Rush" in e and "Sacrifice Dark Caterpillar" in e:
        # Mapping Rush to Enter for now
        add(TriggerType.ENTER, eff_rush_sacrifice("Dark Caterpillar", 1), e)
        return effects_out

    # Attack/Defend - Make a 2/2 bug token.
    if "Attack/Defend" in e and "Make a 2/2 bug token" in e:
        beh = eff_make_tokens(1, "Bug Token", CardSubtype.BUG, 2, 2)
        add(TriggerType.ATTACK, beh, e)
        add(TriggerType.DEFEND, beh, e)
        return effects_out

    # Enter - Choose and discard 2 cards, then you lose 2 life.
    if "Enter" in e and "discard 2 cards" in e and "lose 2 life" in e:
        beh = eff_composite([eff_discard_target(2, "self"), eff_damage_self(2)])
        add(TriggerType.ENTER, beh, e)
        return effects_out

    # Harvest - Make two 2/2 bug tokens and you lose 2 life.
    if "Harvest" in e and "Make two 2/2 bug tokens" in e:
        add(
            TriggerType.HARVEST,
            eff_composite([
                eff_make_tokens(2, "Bug Token", CardSubtype.BUG, 2, 2),
                eff_damage_self(2),
            ]),
            e,
        )
        return effects_out

    # Enter - Choose support from your graveyard and add it to your hand.
    if "Enter" in e and "Choose support from your graveyard" in e:
        add(TriggerType.ENTER, eff_graveyard_support_to_hand(), e)
        return effects_out

    # Enter/Ability - Deal 3 damage.
    if "Deal 3 damage" in e and "Enter" in e and "Ability" in e:
        beh = eff_damage_target(3)
        add(TriggerType.ENTER, beh, e)
        add(TriggerType.ABILITY, beh, e)
        return effects_out

    # Enter/Ability - Discard up to 3 cards to gain that many coins.
    if "Discard up to 3 cards to gain that many coins" in e:
        beh = eff_discard_for_coins(3)
        add(TriggerType.ENTER, beh, e)
        add(TriggerType.ABILITY, beh, e)
        return effects_out

    # Enter/Ability - Gain 1 coin, then you lose 3 life.
    if "Gain 1 coin, then you lose 3 life" in e:
        beh = eff_gain_coin_damage_self(1, 3)
        add(TriggerType.ENTER, beh, e)
        add(TriggerType.ABILITY, beh, e)
        return effects_out

    # Harvest - Sacrifice a unit, then draw 1 card and gain 1 coin.
    if "Harvest" in e and "draw 1 card and gain 1 coin" in e:
        add(TriggerType.HARVEST, eff_harvest_sacrifice_gain(draw=1, coins=1), e)
        return effects_out

    # Harvest - Sacrifice a unit, then your opponent chooses and discards 1 card, then loses 3 life.
    if "Harvest" in e and "opponent chooses and discards 1 card" in e:
        add(TriggerType.HARVEST, eff_harvest_sacrifice_gain(damage_opp_discard=True), e)
        return effects_out

    
    # Enter/Attack - Opponent loses 3 life.
    if "Enter/Attack" in e and "Opponent loses 3 life" in e:
        add(TriggerType.ENTER, eff_damage_target(3), e)
        add(TriggerType.ATTACK, eff_damage_target(3), e)
        return effects_out
    # Enter/Death - Put a weak counter on each enemy.
    if "Enter/Death" in e and "weak counter on each enemy" in e:
        add(TriggerType.ENTER, eff_add_counter("weak", 1, target="all_enemies"), e)
        add(TriggerType.DEATH, eff_add_counter("weak", 1, target="all_enemies"), e)
        return effects_out
    # Enter/Attack - Dig 3
    if "Enter/Attack" in e and "Dig 3" in e:
        add(TriggerType.ENTER, eff_mill(3), e)
        add(TriggerType.ATTACK, eff_mill(3), e)
        return effects_out
    # Enter/Defend - Gain 4 life.
    if "Enter/Defend" in e and "Gain 4 life" in e:
        add(TriggerType.ENTER, eff_heal_self(4), e)
        add(TriggerType.DEFEND, eff_heal_self(4), e)
        return effects_out
    # Enter/Ability - Choose and discard a card then gain 1 coin.
    if "discard a card then gain 1 coin" in e:
        beh = eff_composite([eff_discard_target(1, "self"), eff_gain_coins(1)])
        if "Enter" in e:
            add(TriggerType.ENTER, beh, e)
        if "Ability" in e:
            add(TriggerType.ABILITY, beh, e)
        return effects_out
    # Enter/Ability - Choose and discard a card then draw 1 card.
    if "discard a card then draw 1" in e or "discard a card then draw 1 card" in e:
        beh = eff_composite([eff_discard_target(1, "self"), eff_draw(1)])
        if "Enter" in e:
            add(TriggerType.ENTER, beh, e)
        if "Ability" in e:
            add(TriggerType.ABILITY, beh, e)
        return effects_out
    # Closure - You may have this unit become a defender.
    if "Closure" in e and "become a defender" in e:
        add(TriggerType.CLOSURE, eff_become_defender(), e)
        return effects_out
    # Defend - Put 2 power counters on this unit.
    if "Defend" in e and "Put 2 power counters on this unit" in e:
        add(TriggerType.DEFEND, eff_add_counter("power", 2, target="self"), e)
        return effects_out
    # Attack - You lose 3 life.
    if "Attack" in e and "You lose 3 life" in e:
        add(TriggerType.ATTACK, eff_damage_self(3), e)
        return effects_out
    # Enter - Put a weak counter on an enemy.
    if "Enter" in e and "weak counter on an enemy" in e and "each" not in e:
        add(TriggerType.ENTER, eff_add_counter("weak", 1, target="enemy"), e)
        return effects_out
    # Closure - You lose 3 life.
    if "Closure" in e and "You lose 3 life" in e:
        add(TriggerType.CLOSURE, eff_damage_self(3), e)
        return effects_out
    # Closure - Choose and discard a card.
    if "Closure" in e and "Choose and discard a card" in e:
        add(TriggerType.CLOSURE, eff_discard_target(1, "self"), e)
        return effects_out
    # Enter/Ability - Deal 1 damage.
    if "Deal 1 damage" in e and "Enter" in e and "Ability" in e:
        add(TriggerType.ENTER, eff_damage_target(1), e)
        add(TriggerType.ABILITY, eff_damage_target(1), e)
        return effects_out
    # Enter/Ability - Draw 1 card then choose and discard 1 card.
    if "Draw 1 card then choose and discard 1" in e:
        beh = eff_composite([eff_draw(1), eff_discard_target(1, "self")])
        add(TriggerType.ENTER, beh, e)
        add(TriggerType.ABILITY, beh, e)
        return effects_out
    # Enter/Ability - Opponent loses 3 life.
    if "Opponent loses 3 life" in e and "Enter" in e and "Ability" in e:
        add(TriggerType.ENTER, eff_damage_target(3), e)
        add(TriggerType.ABILITY, eff_damage_target(3), e)
        return effects_out
    # Enter/Ability - Choose and discard 2 cards then draw 1 and gain 1 coin.
    if "discard 2 cards then draw 1 and gain 1 coin" in e:
        beh = eff_composite([eff_discard_target(2, "self"), eff_draw(1), eff_gain_coins(1)])
        add(TriggerType.ENTER, beh, e)
        add(TriggerType.ABILITY, beh, e)
        return effects_out
    # Enter/Ability - Pay 1 coin to draw 2 then choose and discard 1.
    if "Pay 1 coin to draw 2" in e:
        beh = eff_pay_coins_draw_discard(1, 2, 1)
        add(TriggerType.ENTER, beh, e)
        add(TriggerType.ABILITY, beh, e)
        return effects_out
    # Enter/Attack - Put weak on an ally of your choice to gain 1 coin.
    if "Put weak on an ally" in e or "weak on an ally" in e:
        beh = eff_weak_ally_gain_coin()
        if "Enter" in e:
            add(TriggerType.ENTER, beh, e)
        if "Attack" in e:
            add(TriggerType.ATTACK, beh, e)
        return effects_out
    # Death - Draw 1 card and you lose 3 life.
    if "Death" in e and "Draw 1 card and you lose 3 life" in e:
        add(TriggerType.DEATH, eff_composite([eff_draw(1), eff_damage_self(3)]), e)
        return effects_out
    # Death - Gain 1 coin and you lose 3 life.
    if "Death" in e and "Gain 1 coin and you lose 3 life" in e:
        add(TriggerType.DEATH, eff_composite([eff_gain_coins(1), eff_damage_self(3)]), e)
        return effects_out
    # Death - Opponent chooses and discards 1 then you lose 3 life.
    if "Death" in e and "Opponent chooses and discards 1 then you lose" in e:
        add(TriggerType.DEATH, eff_composite([eff_opponent_chooses_discard(1), eff_damage_self(3)]), e)
        return effects_out
    # Death - Deal 3 damage and you lose 3 life.
    if "Death" in e and "Deal 3 damage and you lose 3 life" in e:
        add(TriggerType.DEATH, eff_composite([eff_damage_target(3), eff_damage_self(3)]), e)
        return effects_out
    # Death - Add 2 demons from graveyard to hand then lose 3 life.
    if "Death" in e and "Add 2 demons from graveyard" in e:
        add(TriggerType.DEATH, eff_composite([eff_graveyard_subtype_to_hand(CardSubtype.DEMON, 2), eff_damage_self(3)]), e)
        return effects_out
    # Enter/Attack/Death - Gain 3 life.
    if "Enter/Attack/Death" in e and "Gain 3 life" in e:
        add(TriggerType.ENTER, eff_heal_self(3), e)
        add(TriggerType.ATTACK, eff_heal_self(3), e)
        add(TriggerType.DEATH, eff_heal_self(3), e)
        return effects_out
    # Enter - Gain 4 life.
    if "Enter" in e and "Gain 4 life" in e and "Defend" not in e:
        add(TriggerType.ENTER, eff_heal_self(4), e)
        return effects_out
    # Attack - Choose and discard a card.
    if "Attack" in e and "Choose and discard a card" in e and "Closure" not in e:
        add(TriggerType.ATTACK, eff_discard_target(1, "self"), e)
        return effects_out
    # Attack - Put 2 power counters on this unit.
    if "Attack" in e and "Put 2 power counters on this unit" in e:
        add(TriggerType.ATTACK, eff_add_counter("power", 2, target="self"), e)
        return effects_out
    # Defend - Put 2 power counters on another ally.
    if "Defend" in e and "Put 2 power counters on another ally" in e:
        add(TriggerType.DEFEND, eff_add_counter("power", 2, target="another"), e)
        return effects_out
    # Attack - Draw 2 then choose and discard 2.
    if "Attack" in e and "Draw 2 then choose and discard 2" in e:
        add(TriggerType.ATTACK, eff_composite([eff_draw(2), eff_discard_target(2, "self")]), e)
        return effects_out
    # Attack - Put 4 power counters on this unit.
    if "Attack" in e and "Put 4 power counters on this unit" in e:
        add(TriggerType.ATTACK, eff_add_counter("power", 4, target="self"), e)
        return effects_out
    # Attack - Opponent chooses and discards 1 then loses 3 life.
    if "Attack" in e and "Opponent chooses and discards 1 then loses" in e:
        add(TriggerType.ATTACK, eff_composite([eff_opponent_chooses_discard(1), eff_damage_target(3)]), e)
        return effects_out
    # Enter - Draw 1 card and gain 4 life.
    if "Enter" in e and "Draw 1 card and gain 4 life" in e:
        add(TriggerType.ENTER, eff_composite([eff_draw(1), eff_heal_self(4)]), e)
        return effects_out
    # Enter - Deal 4 damage to an enemy.
    if "Enter" in e and "Deal 4 damage to an enemy" in e:
        add(TriggerType.ENTER, eff_damage_target_unit(4), e)
        return effects_out
    # Attack - Deal 3 damage to each enemy.
    if "Attack" in e and "Deal 3 damage to each enemy" in e:
        add(TriggerType.ATTACK, eff_damage_all_enemies(3), e)
        return effects_out
    # Enter - Put 4 power counters on another ally.
    if "Enter" in e and "Put 4 power counters on another ally" in e:
        add(TriggerType.ENTER, eff_add_counter("power", 4, target="another"), e)
        return effects_out
    # Attack - Put 2 power counters on each other ally.
    if "Attack" in e and "Put 2 power counters on each other ally" in e:
        add(TriggerType.ATTACK, eff_add_counter("power", 2, target="all_allies_except_self"), e)
        return effects_out
    # Attack - Each player loses 5 life.
    if "Attack" in e and "Each player loses 5 life" in e:
        add(TriggerType.ATTACK, eff_damage_all_players(5), e)
        return effects_out
    # Death - Each player loses 3 life.
    if "Death" in e and "Each player loses 3 life" in e:
        add(TriggerType.DEATH, eff_damage_all_players(3), e)
        return effects_out
    # Attack - Draw 3 cards then choose and discard 2.
    if "Attack" in e and "Draw 3" in e and "discard 2" in e:
        add(TriggerType.ATTACK, eff_composite([eff_draw(3), eff_discard_target(2, "self")]), e)
        return effects_out
    # Harvest - Gain 6 life.
    if "Harvest" in e and "Gain 6 life" in e:
        add(TriggerType.HARVEST, eff_heal_self(6), e)
        return effects_out
    # Harvest - Your opponent loses 4 life.
    if "Harvest" in e and "opponent loses 4 life" in e:
        add(TriggerType.HARVEST, eff_damage_opponent_direct(4), e)
        return effects_out
    # Death - Gain 3 coins.
    if "Death" in e and "Gain 3 coins" in e:
        add(TriggerType.DEATH, eff_gain_coins(3), e)
        return effects_out
    # Attack - Gain 2 coins.
    if "Attack" in e and "Gain 2 coins" in e:
        add(TriggerType.ATTACK, eff_gain_coins(2), e)
        return effects_out
    # Attack - Draw 2 cards.  (no discard — Sneaky Thief)
    if "Attack" in e and "Draw 2 cards" in e and "discard" not in e.lower():
        add(TriggerType.ATTACK, eff_draw(2), e)
        return effects_out
    # Enter/Ability - Put 4 power counters on each other ally, then gain 1 life per power counter on all allies.
    if "Put 4 power counters on each other ally" in e:
        beh = eff_composite([
            eff_add_counter("power", 4, target="all_allies_except_self"),
            eff_gain_life_per_ally_power_counter(),
        ])
        add(TriggerType.ENTER, beh, e)
        add(TriggerType.ABILITY, beh, e)
        return effects_out
    # Attack - Opponent chooses and discards 2 cards.
    if "Attack" in e and "Opponent chooses and discards 2" in e:
        add(TriggerType.ATTACK, eff_opponent_chooses_discard(2), e)
        return effects_out
    # Attack - Sacrifice another ally.
    if "Attack" in e and ("Sacrifice an ally" in e or "Sacrifice another ally" in e):
        add(TriggerType.ATTACK, eff_sacrifice_unit(1, "self_choice"), e)
        return effects_out
    # Enter/Ability - Deal 7 damage.
    if "Deal 7 damage" in e and "Enter" in e and "Ability" in e:
        add(TriggerType.ENTER, eff_damage_target(7), e)
        add(TriggerType.ABILITY, eff_damage_target(7), e)
        return effects_out
    # Attack - Deal 4 damage to each other unit.
    if "Attack" in e and "Deal 4 damage to each other unit" in e:
        add(TriggerType.ATTACK, eff_damage_all_other_units(4), e)
        return effects_out
    # Enter - Gain 14 life.
    if "Enter" in e and "Gain 14 life" in e:
        add(TriggerType.ENTER, eff_heal_self(14), e)
        return effects_out
    # Enter/Ability - Choose and discard a card, then draw 2 cards and gain 2 coins.
    if "discard a card" in e and "draw 2 cards" in e and "gain 2 coins" in e:
        beh = eff_composite([eff_discard_target(1, "self"), eff_draw(2), eff_gain_coins(2)])
        add(TriggerType.ENTER, beh, e)
        add(TriggerType.ABILITY, beh, e)
        return effects_out
    # Enter - Sacrifice a unit then you lose 6 life.
    if "Enter" in e and "Sacrifice a unit then you lose 6 life" in e:
        add(TriggerType.ENTER, eff_composite([eff_sacrifice_unit(1, "self_choice"), eff_damage_self(6)]), e)
        return effects_out
    # Attack - Each other ally gains overrun this turn.
    if "Attack" in e and "gains overrun this turn" in e:
        add(TriggerType.ATTACK, eff_grant_overrun_allies_this_turn(), e)
        return effects_out
    return effects_out


def load_cards_from_csv() -> List[CardTemplate]:
    """Load card definitions from CARTAS.csv; these become the only cards in the game."""
    csv_path = os.path.join(os.path.dirname(__file__), "CARTAS.csv")
    if not os.path.exists(csv_path):
        return []
    keyword_to_passive = {
        "tenacity": PassiveEffect.TENACITY,
        "dash": PassiveEffect.DASH,
        "fly": PassiveEffect.FLY,
        "overrun": PassiveEffect.OVERRUN,
        "trade": PassiveEffect.TRADE,
    }
    subtype_map = {s.value: s for s in CardSubtype}
    cards = []
    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = (row.get("name") or "").strip()
            if not name:
                continue
            cost = int(row.get("cost", 1) or 1)
            card_type_str = (row.get("type") or "unit").strip().lower()
            subtype_str = (row.get("subtype") or "").strip().lower()
            atk = int(row.get("atk", 0) or 0)
            defense = int(row.get("def", 0) or 0)  # CSV column is "def"
            rarity_str = (row.get("rarity") or "common").strip().lower()
            unique_str = (row.get("unique") or "false").strip().lower()
            effect_text = (row.get("effect") or "").strip()
            keywords_str = (row.get("keywords") or "").strip()

            _ct_map = {"unit": CardType.UNIT, "support": CardType.SUPPORT, "relic": CardType.RELIC}
            card_type = _ct_map.get(card_type_str, CardType.UNIT)
            if card_type == CardType.RELIC:
                # Relics are removed from active gameplay.
                continue
            subtype = subtype_map.get(subtype_str, CardSubtype.NULL)
            _rar_map = {"common": Rarity.COMMON, "rare": Rarity.RARE, "epic": Rarity.EPIC, "unique": Rarity.UNIQUE}
            rarity = _rar_map.get(rarity_str, Rarity.COMMON)
            is_unique = unique_str == "true"

            passives = []
            for kw in keywords_str.split(","):
                kw = kw.strip().lower()
                if kw and kw in keyword_to_passive:
                    passives.append(keyword_to_passive[kw])
            # "Passive - Cannot defend." in effect text
            if "Cannot defend" in effect_text:
                passives.append(PassiveEffect.CANNOT_DEFEND)

            effects = _effects_from_csv(effect_text)
            cards.append(CardTemplate(
                name=name,
                card_type=card_type,
                subtype=subtype,
                cost=cost,
                rarity=rarity,
                base_attack=atk,
                base_defense=defense,
                passives=passives,
                effects=effects,
                is_token=False,
                is_unique=is_unique,
            ))
    return cards


# --- Card Definitions ---

ALL_CARDS = load_cards_from_csv()

# ─── Support cards (spells) — appended directly so effect functions can be used ──
_SUPPORT_CARDS: List[CardTemplate] = [

    # ── Cost 0 ──────────────────────────────────────────────────────────────────

    CardTemplate(
        name="Arrow", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=0, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_damage_target(2),
                        "Enter - Deal 2 damage.")],
        flavor_text="Swift and certain.",
    ),
    CardTemplate(
        name="Scatter", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=0, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_damage_all_enemies(1),
                        "Enter - Deal 1 damage to each enemy.")],
        flavor_text="Splinters find every crack.",
    ),
    CardTemplate(
        name="Grow", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=0, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_add_counter("power", 3, target="another"),
                        "Enter - Put 3 power counters on an ally.")],
        flavor_text="A little sun goes a long way.",
    ),
    CardTemplate(
        name="Obsession", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=0, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([eff_draw(1), eff_damage_self(4)]),
                        "Enter - Draw 1 card and you lose 4 life.")],
        flavor_text="Knowledge at any price.",
    ),
    CardTemplate(
        name="Luck", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=0, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_gain_coins(1),
                        "Enter - Gain 1 coin.")],
        flavor_text="Fortune smiles briefly.",
    ),
    CardTemplate(
        name="Work", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=0, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_discard_n_gain_coins(2, 2),
                        "Enter - Discard 2 cards to gain 2 coins.")],
        flavor_text="Everything has its price.",
    ),
    CardTemplate(
        name="Flesh Offering", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=0, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_sacrifice_gain_resource(2, "coins"),
                        "Enter - Sacrifice a unit to gain 2 coins.")],
        flavor_text="The altar is always hungry.",
    ),
    CardTemplate(
        name="Cycle", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=0, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([eff_draw(1), eff_discard_target(1, "self")]),
                        "Enter - Draw 1 card, then discard 1 card.")],
        flavor_text="Out with the old.",
    ),

    # ── Cost 1 ──────────────────────────────────────────────────────────────────

    CardTemplate(
        name="Deep Dig", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=1, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([eff_draw(2), eff_discard_target(1, "self")]),
                        "Enter - Draw 2 cards, then discard 1 card.")],
        flavor_text="Sift through until you find gold.",
    ),
    CardTemplate(
        name="Reclaim", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=1, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_graveyard_to_hand("unit"),
                        "Enter - Add a unit from your graveyard to hand.")],
        flavor_text="The fallen rise again.",
    ),
    CardTemplate(
        name="Bolt", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=1, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_damage_target(4),
                        "Enter - Deal 4 damage.")],
        flavor_text="Storm-forged and merciless.",
    ),
    CardTemplate(
        name="Probe", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=1, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_damage_then_draw(1, 1),
                        "Enter - Deal 1 damage, then draw 1 card.")],
        flavor_text="Strike first, learn second.",
    ),
    CardTemplate(
        name="Empower", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=1, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_buff_ally_then_draw(1, 1),
                        "Enter - Put a power counter on an ally, then draw 1 card.")],
        flavor_text="Strength shared is strength doubled.",
    ),
    CardTemplate(
        name="Wrath", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=1, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_damage_all_other_units(3),
                        "Enter - Deal 3 damage to each unit.")],
        flavor_text="Indiscriminate fury.",
    ),

    # ── Cost 2 ──────────────────────────────────────────────────────────────────

    CardTemplate(
        name="Study", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=2, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_draw(2),
                        "Enter - Draw 2 cards.")],
        flavor_text="In knowledge, power.",
    ),
    CardTemplate(
        name="Windfall", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=2, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_gain_coins(4),
                        "Enter - Gain 4 coins.")],
        flavor_text="The desert trade winds blow rich.",
    ),
    CardTemplate(
        name="Rally", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=2, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_add_counter("power", 4, target="all_allies"),
                        "Enter - Put 4 power counters on each ally.")],
        flavor_text="One voice, a thousand fists.",
    ),
    CardTemplate(
        name="Execute", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=2, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_destroy_target("enemy_unit"),
                        "Enter - Destroy an enemy.")],
        flavor_text="No trial. No mercy.",
    ),
    CardTemplate(
        name="Piercing Shot", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=2, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_damage_then_draw(4, 1),
                        "Enter - Deal 4 damage, then draw 1 card.")],
        flavor_text="The arrow and the insight travel together.",
    ),
    CardTemplate(
        name="Arise", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=2, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_deploy_from_graveyard(),
                        "Enter - Deploy a unit from your graveyard.")],
        flavor_text="Death is merely a pause.",
    ),

    # ── Cost 3 ──────────────────────────────────────────────────────────────────

    CardTemplate(
        name="Conscript", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=3, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_force_sacrifice(2),
                        "Enter - Your opponent sacrifices 2 units.")],
        flavor_text="The levy takes what it needs.",
    ),
    CardTemplate(
        name="Ruin", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=3, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_discard_target(2, "opponent"),
                        "Enter - Your opponent discards 2 cards.")],
        flavor_text="Leave nothing behind.",
    ),
    CardTemplate(
        name="Ascent", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=3, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([
                            eff_add_counter("power", 3, target="all_allies"),
                            eff_grant_passive_all_allies(PassiveEffect.FLY),
                        ]),
                        "Enter - Put 3 power counters on each ally and they gain fly until end of turn.")],
        flavor_text="The battlefield belongs to those above.",
    ),
    CardTemplate(
        name="Plague", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=3, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_add_counter("weak", 5, target="all_enemies"),
                        "Enter - Put 5 weak counters on each enemy.")],
        flavor_text="The sickness spreads without mercy.",
    ),
    CardTemplate(
        name="Torrent", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=3, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([eff_draw(4), eff_discard_target(2, "self")]),
                        "Enter - Draw 4 cards, then discard 2 cards.")],
        flavor_text="Flood the mind, pour out the chaff.",
    ),

    # ── Cost 4 ──────────────────────────────────────────────────────────────────

    CardTemplate(
        name="Verdict", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=4, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_destroy_then_draw(1),
                        "Enter - Destroy an enemy, then draw 1 card.")],
        flavor_text="Judgment is swift and rewarding.",
    ),
    CardTemplate(
        name="Twin Strike", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=4, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER, eff_damage_multi_target(8, 2),
                        "Enter - Deal 8 damage to up to 2 enemies.")],
        flavor_text="Two bolts, one breath.",
    ),
    CardTemplate(
        name="Stampede", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=4, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([
                            eff_add_counter("power", 7, target="all_allies"),
                            eff_grant_passive_all_allies(PassiveEffect.OVERRUN),
                        ]),
                        "Enter - Put 7 power counters on each ally and they gain overrun until end of turn.")],
        flavor_text="Nothing stands before the horde.",
    ),
    CardTemplate(
        name="Desert Wind", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=4, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([eff_discard_hand(), eff_draw(7)]),
                        "Enter - Discard your hand, then draw 7 cards.")],
        flavor_text="The sands sweep everything clean.",
    ),
    CardTemplate(
        name="Risen Sands", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=5, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_deploy_from_graveyard_up_to(max_count=2, cost_max=4),
                        "Enter - Deploy up to 2 units with cost 4 or less from your graveyard.")],
        flavor_text="The desert remembers its warriors.",
    ),
    CardTemplate(
        name="Rich People's Luck", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=5, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_gain_coins(7),
                        "Enter - Gain 7 coins.")],
        flavor_text="Fortune favours those who already have plenty.",
    ),
    CardTemplate(
        name="Triple Judgment", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=5, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_destroy_multi_enemy(3),
                        "Enter - Destroy up to 3 enemies.")],
        flavor_text="Three verdicts, no appeal.",
    ),
    CardTemplate(
        name="Siphon Life", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=6, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([
                            eff_draw(2),
                            eff_heal_self(6),
                            eff_opp_discard_lose(2, 6),
                        ]),
                        "Enter - Draw 2 cards and gain 6 life, then your opponent discards 2 cards and loses 6 life.")],
        flavor_text="Your misfortune is my harvest.",
    ),
    CardTemplate(
        name="Desert Scourge", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=6, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_damage_all_enemies_draw_per_kill(6, 1),
                        "Enter - Deal 6 damage to each enemy, then draw 1 card for each enemy destroyed this way.")],
        flavor_text="The storm claims those too proud to bow.",
    ),
    CardTemplate(
        name="Twin Deployment", card_type=CardType.SUPPORT, subtype=CardSubtype.NULL,
        cost=6, rarity=Rarity.COMMON, base_attack=0, base_defense=0,
        effects=[Effect(TriggerType.ENTER,
                        eff_composite([
                            eff_deploy_from_hand(cost_max=100),
                            eff_deploy_from_graveyard(cost_max=100),
                        ]),
                        "Enter - Deploy a unit from your hand, then deploy a unit from your graveyard.")],
        flavor_text="Two armies emerge where there was one.",
    ),
]

# CSV-loaded support cards have no effect functions (parser doesn't handle them yet).
# Replace those stubs with the code-defined versions that have real effects,
# then add any that weren't in the CSV at all.
_code_names = {c.name for c in _SUPPORT_CARDS}
ALL_CARDS = [c for c in ALL_CARDS if c.name not in _code_names]
ALL_CARDS.extend(_SUPPORT_CARDS)

CARD_TEMPLATES = ALL_CARDS
