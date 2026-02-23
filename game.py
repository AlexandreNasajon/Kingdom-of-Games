"""
Kingdom of Games: Cards & Coins
Game Engine v2 — Extended with new mechanics
"""
from __future__ import annotations
import random
from typing import List, Optional, Dict, Tuple, Callable
from dataclasses import dataclass, field
from enums import CardType, CardSubtype, Phase, StatusEffect, TriggerType, PassiveEffect, ActionType, Zone
from cards import CardInstance, CardTemplate, Effect
from actions import (Action, PlayCardAction, UnitAttackAction, UnitDefendAction,
    UnitAbilityAction, AttachRelicAction, EndPhaseAction,
    ChooseTargetAction, ChooseCardAction, ChooseYesNoAction, ChooseOptionAction)

def make_token_template(name, subtype, attack, defense, passives=None):
    from enums import Rarity
    t = CardTemplate(name=name, card_type=CardType.UNIT, subtype=subtype, cost=0,
        rarity=Rarity.COMMON, base_attack=attack, base_defense=defense,
        passives=passives or [], effects=[], is_token=True)
    return t

TOKEN_SOLDIER_1_1 = make_token_template("Soldier Token", CardSubtype.SOLDIER, 1, 1)
TOKEN_BEAST_1_1   = make_token_template("Beast Token",   CardSubtype.BEAST,   1, 1)
TOKEN_BIRD_1_1    = make_token_template("Bird Token",    CardSubtype.BIRD,    1, 1, [PassiveEffect.FLY])
TOKEN_PLANT_1_1   = make_token_template("Plant Token",   CardSubtype.PLANT,   1, 1)
TOKEN_WURM_3_3    = make_token_template("Wurm Token",    CardSubtype.WURM,    3, 3, [PassiveEffect.OVERRUN])
TOKEN_ANGEL_4_4   = make_token_template("Angel Token",   CardSubtype.ANGEL,   4, 4, [PassiveEffect.FLY])
TOKEN_WURM_7_7    = make_token_template("Wurm Token",    CardSubtype.WURM,    7, 7, [PassiveEffect.OVERRUN])

@dataclass
class GameEvent:
    event_type: str
    data: dict = field(default_factory=dict)
    def __str__(self):
        return f"[{self.event_type}] " + " ".join(f"{k}={v}" for k,v in self.data.items())

@dataclass
class PendingChoice:
    player_index: int
    choice_type: ActionType
    prompt: str
    valid_ids: List[str] = field(default_factory=list)
    options: List[str] = field(default_factory=list)
    callback: Optional[Callable] = None
    optional: bool = False

class Player:
    def __init__(self, name, index, deck_templates, reserve_templates):
        self.name = name
        self.index = index
        self._validate_deck(deck_templates, reserve_templates)
        self.deck = [t.instantiate() for t in deck_templates]
        self.reserve = [t.instantiate() for t in reserve_templates]
        self.hand, self.field_units, self.field_relics = [], [], []
        self.graveyard, self.oblivion = [], []
        self.life_points = 30
        self.coins = 0
        self.no_max_hand_size = False
        self.life_lost_this_turn = 0
        self.cards_played_this_turn = 0
        self.units_attacked_this_turn = 0
        self.supports_played_this_turn = 0
        self.units_deployed_this_turn = 0
        self.units_sacrificed_this_turn = 0
        self.coins_spent_this_turn = 0
        self.combat_damage_dealt_this_turn = False
        random.shuffle(self.deck)

    def _validate_deck(self, deck, reserve):
        all_cards = deck + reserve
        assert 30 <= len(deck) <= 60, f"Deck must be 30-60 cards (got {len(deck)})"
        assert len(reserve) == 10, f"Reserve must be 10 cards (got {len(reserve)})"
        counts = {}
        for t in all_cards:
            if getattr(t, "is_token", False): continue
            counts[t.name] = counts.get(t.name, 0) + 1
        for name, count in counts.items():
            t = next(x for x in all_cards if x.name == name)
            max_copies = 1 if getattr(t, "is_unique", False) else 3
            assert count <= max_copies, f"{name!r} appears {count}x (max {max_copies})"

    def all_zones(self):
        return {Zone.DECK: self.deck, Zone.HAND: self.hand, Zone.FIELD_UNITS: self.field_units,
                Zone.FIELD_RELICS: self.field_relics, Zone.GRAVEYARD: self.graveyard,
                Zone.RESERVE: self.reserve, Zone.OBLIVION: self.oblivion}

    def find_card(self, card_id):
        for zone, cards in self.all_zones().items():
            for card in cards:
                if card.id == card_id:
                    return card, zone
        return None

    def get_defenders(self): return [u for u in self.field_units if u.is_defending]
    def has_defenders(self): return any(u.is_defending for u in self.field_units)

    def draw(self):
        if not self.deck: return None
        card = self.deck.pop(0)
        self.hand.append(card)
        return card

    def discard_random(self):
        if not self.hand: return None
        card = random.choice(self.hand)
        self.hand.remove(card)
        self.graveyard.append(card)
        return card

    def send_to_graveyard(self, card, from_zone):
        self._remove_from_zone(card, from_zone)
        if card.card_type == CardType.UNIT:
            for relic in list(card.equipped_relics):
                card.detach_relic(relic)
                self.field_relics.append(relic)
        self.graveyard.append(card)

    def send_to_oblivion(self, card, from_zone):
        self._remove_from_zone(card, from_zone)
        self.oblivion.append(card)

    def _remove_from_zone(self, card, zone):
        lst = self.all_zones()[zone]
        if card in lst: lst.remove(card)

    def reset_turn_flags(self):
        self.life_lost_this_turn = 0
        self.cards_played_this_turn = 0
        self.units_attacked_this_turn = 0
        self.supports_played_this_turn = 0
        self.units_deployed_this_turn = 0
        self.units_sacrificed_this_turn = 0
        self.coins_spent_this_turn = 0
        self.combat_damage_dealt_this_turn = False

    def to_dict(self, hide_hand=False):
        return {"name": self.name, "life_points": self.life_points, "coins": self.coins,
                "deck_size": len(self.deck), "hand_size": len(self.hand),
                "hand": [] if hide_hand else [self._cd(c) for c in self.hand],
                "field_units": [self._cd(c) for c in self.field_units],
                "field_relics": [self._cd(c) for c in self.field_relics],
                "graveyard_size": len(self.graveyard)}

    def _cd(self, c):
        d = {"id": c.id, "name": c.name, "type": c.card_type.value, "subtype": c.subtype.value,
             "cost": c.cost, "power_tokens": c.power_tokens, "weak_tokens": c.weak_tokens,
             "status": [s.value for s in c.status_effects], "defending": c.is_defending,
             "activated": c.activated_this_turn}
        if c.card_type == CardType.UNIT:
            d["attack"] = c.attack; d["defense"] = c.defense
        return d


class Game:
    def __init__(self, player0, player1):
        self.players = [player0, player1]
        
        # Inject game reference to all cards in initial decks
        for p in self.players:
            for card in p.deck:
                card.game_ref = self
                card.owner_index = p.index
            for card in p.reserve:
                card.game_ref = self
                card.owner_index = p.index
                
        self.active_player_index = 0
        self.turn_number = 1
        self.phase = Phase.COLLECT
        self.winner = None
        self.pending_choice = None
        self.event_log = []
        self._effect_queue = []
        self._attacks_this_turn = {}

    def start(self):
        self.log("GAME_START", {"p0": self.players[0].name, "p1": self.players[1].name})
        for _ in range(5): self._draw(0)
        for _ in range(6): self._draw(1)
        self._start_phase(Phase.START)

    def request_choice(self, player_index, choice_type, prompt, valid_ids, callback):
        self.pending_choice = PendingChoice(player_index=player_index, choice_type=choice_type, prompt=prompt, valid_ids=valid_ids, callback=callback)

    def _start_phase(self, phase):
        self.phase = phase
        ap = self.active_player
        self.log("PHASE_START", {"phase": phase.value, "player": ap.name})
        if phase == Phase.START: self._do_start_turn()
        elif phase == Phase.COLLECT: self._do_collect()
        elif phase == Phase.END: self._do_end_of_turn()

    def _do_start_turn(self):
        ap = self.active_player
        # Reset turn flags for all players
        for p in self.players: p.reset_turn_flags()
        self._attacks_this_turn.clear()
        
        # Reset active player's units/relics (e.g. summoning sickness, paralysis, temp stats)
        for unit in ap.field_units: unit.reset_for_new_turn()
        for relic in ap.field_relics: relic.reset_for_new_turn()
        
        # Fire Start of Turn triggers
        self._fire_triggers(TriggerType.START_TURN, ap, lambda u: u in ap.field_units)
        for relic in list(ap.field_relics):
            self._fire_trigger_on_card(TriggerType.START_TURN, relic, ap)
            
        self._resolve_effect_queue()
        if not self.is_over():
            self._start_phase(Phase.COLLECT)

    def _do_collect(self):
        ap = self.active_player
        ap.coins += 2
        self._draw(self.active_player_index)
        for unit in ap.field_units:
            if unit.is_burned(): unit.add_weak(2)
        self._fire_triggers(TriggerType.HARVEST, ap, lambda u: u in ap.field_units)
        for relic in list(ap.field_relics):
            self._fire_trigger_on_card(TriggerType.HARVEST, relic, ap)
        self._resolve_effect_queue()
        if not self.is_over():
            self._start_phase(Phase.DEVELOP)

    def _do_end_of_turn(self):
        ap = self.active_player
        self._fire_triggers(TriggerType.CLOSURE, ap, lambda u: u in ap.field_units)
        for relic in list(ap.field_relics):
            self._fire_trigger_on_card(TriggerType.CLOSURE, relic, ap)
        self._resolve_effect_queue()
        
        # Poison: Applied to ALL poisoned units at the end of EACH turn
        for player in self.players:
            for unit in list(player.field_units):
                if unit.is_poisoned():
                    unit.add_weak(1)
                    self.log("POISON_TICK", {"unit": unit.name, "player": player.name})
                if StatusEffect.BURNED in unit.status_effects:
                    self.deal_damage_to_unit(unit, player, 1)
                    self.log("BURN_TICK", {"unit": unit.name, "player": player.name})

        # Paralysis: Cured at the end of the CONTROLLER'S turn
        for unit in list(ap.field_units):
            if unit.is_paralyzed():
                if StatusEffect.PARALYZED in unit.status_effects:
                    unit.status_effects.remove(StatusEffect.PARALYZED)
                self.log("PARALYSIS_CURED", {"unit": unit.name, "player": ap.name})
        
        self.active_player_index = 1 - self.active_player_index
        self.turn_number += 1
        if not self.is_over():
            self._start_phase(Phase.START)

    def apply_action(self, action):
        if self.is_over(): raise ValueError("Game over.")
        if self.pending_choice is not None: return self._resolve_pending_choice(action)
        if action.player_index != self.active_player_index: raise ValueError("Not your turn.")
        if isinstance(action, EndPhaseAction): return self._handle_end_phase()
        elif isinstance(action, PlayCardAction): return self._handle_play_card(action)
        elif isinstance(action, UnitAttackAction): return self._handle_attack(action)
        elif isinstance(action, UnitDefendAction): return self._handle_defend(action)
        elif isinstance(action, UnitAbilityAction): return self._handle_ability(action)
        elif isinstance(action, AttachRelicAction): return self._handle_attach_relic(action)
        raise ValueError(f"Unknown action: {type(action)}")

    def _handle_end_phase(self):
        if self.phase == Phase.DEVELOP: self._start_phase(Phase.ACTIVATE)
        elif self.phase == Phase.ACTIVATE: self._start_phase(Phase.END)
        else: raise ValueError(f"Cannot end {self.phase}")
        return True

    def _handle_play_card(self, action):
        if self.phase != Phase.DEVELOP: raise ValueError("Play cards in Develop phase.")
        ap = self.active_player
        card = self._find_card_in_hand(ap, action.card_id)
        if card is None: raise ValueError("Card not in hand.")
        if ap.coins < card.cost: raise ValueError("Not enough coins.")
        ap.coins -= card.cost; ap.coins_spent_this_turn += card.cost; ap.hand.remove(card); ap.cards_played_this_turn += 1
        if card.card_type == CardType.UNIT:
            ap.field_units.append(card)
            card.deployed_this_turn = True
            # Summoning sickness handled by can_activate() check on deployed_this_turn
            ap.units_deployed_this_turn += 1
            self.log("UNIT_PLAYED", {"player": ap.name, "card": card.name})
            self._fire_trigger_on_card(TriggerType.ENTER, card, ap, target_id=action.target_id)
        elif card.card_type == CardType.RELIC:
            if card.subtype == CardSubtype.EQUIP and action.target_id:
                unit = self._find_unit_on_field(ap, action.target_id)
                if unit: unit.attach_relic(card)
            ap.field_relics.append(card)
            self.log("RELIC_PLAYED", {"player": ap.name, "card": card.name})
            self._fire_trigger_on_card(TriggerType.ENTER, card, ap, target_id=action.target_id)
        elif card.card_type == CardType.SUPPORT:
            ap.supports_played_this_turn += 1
            self.log("SUPPORT_PLAYED", {"player": ap.name, "card": card.name})
            self._fire_trigger_on_card(TriggerType.ABILITY, card, ap, target_id=action.target_id)
            ap.graveyard.append(card)
        self._resolve_effect_queue()
        self._check_win_conditions()
        return True

    def _handle_attack(self, action):
        if self.phase != Phase.ACTIVATE: raise ValueError("Attack in Activate phase.")
        ap = self.active_player; op = self.opponent
        attacker = self._find_unit_on_field(ap, action.attacker_id)
        if attacker is None: raise ValueError("Attacker not found.")
        
        # Validation
        if attacker.is_paralyzed(): raise ValueError("Paralyzed.")
        if attacker.is_defending: raise ValueError("Defender cannot attack.")
        if attacker.deployed_this_turn and not attacker.has_passive(PassiveEffect.DASH): raise ValueError("Summoning sickness.")
        
        attacks_done = self._attacks_this_turn.get(attacker.id, 0)
        max_attacks = 1 + getattr(attacker, 'extra_attacks', 0)
        if attacker.has_passive(PassiveEffect.MULTI_ATTACK):
             max_attacks = max(max_attacks, 2)
        
        if attacks_done >= max_attacks: raise ValueError("No attacks remaining.")
        
        if attacker.activated_this_turn:
             if not attacker.has_passive(PassiveEffect.MULTI_ATTACK): raise ValueError("Already activated.")
             if attacks_done == 0: raise ValueError("Already activated (Ability/Defend).")

        flyer = attacker.has_passive(PassiveEffect.FLY)
        defenders = op.get_defenders()
        if flyer: blocking = [d for d in defenders if d.has_passive(PassiveEffect.FLY)]
        else: blocking = defenders

        direct = action.target_id == "opponent"
        if direct:
            if blocking: raise ValueError("Cannot attack directly with blocking defenders present.")
            self._resolve_direct_attack(attacker, ap, op)
        else:
            target = self._find_unit_on_field(op, action.target_id)
            if target is None: raise ValueError("Target not found.")
            
            if blocking:
                if target not in blocking: raise ValueError("Must attack a blocking defender.")
                taunt_units = [b for b in blocking if b.has_passive(PassiveEffect.TAUNT)]
                if taunt_units and target not in taunt_units:
                    raise ValueError("Must attack a Taunt defender.")
            
            target_fly = target.has_passive(PassiveEffect.FLY)
            if target_fly and not flyer and not target.is_defending:
                 raise ValueError("Cannot attack flying unit.")

            self._resolve_unit_combat(attacker, target, ap, op)
            
        self._attacks_this_turn[attacker.id] = attacks_done + 1
        attacker.activated_this_turn = True; ap.units_attacked_this_turn += 1
        self._fire_trigger_on_card(TriggerType.ATTACK, attacker, ap, target_id=action.target_id)
        self._resolve_effect_queue(); self._check_win_conditions()
        return True

    def _resolve_direct_attack(self, attacker, ap, op):
        dmg = attacker.attack; op.life_points -= dmg
        ap.combat_damage_dealt_this_turn = True
        self.log("DIRECT_ATTACK", {"attacker": attacker.name, "damage": dmg, "lp": op.life_points})
        if dmg > 0: self._fire_trigger_on_card(TriggerType.LOOT, attacker, ap)

    def _resolve_unit_combat(self, attacker, defender, ap, op):
        atk, def_ = attacker.attack, defender.defense
        self.log("COMBAT", {"attacker": attacker.name, "atk": atk, "defender": defender.name, "def": def_})
        if atk > def_:
            excess = atk - def_
            self._destroy_unit(defender, op)
            self._fire_trigger_on_card(TriggerType.SURVIVOR, attacker, ap)
            if attacker.has_passive(PassiveEffect.OVERRUN) and excess > 0:
                op.life_points -= excess; ap.combat_damage_dealt_this_turn = True
                self.log("OVERRUN", {"excess": excess})
                self._fire_trigger_on_card(TriggerType.LOOT, attacker, ap)
        elif atk < def_:
            defender.temp_def_reduction += atk; self._destroy_unit(attacker, ap)
        else:
            has_at = attacker.has_passive(PassiveEffect.TENACITY)
            has_dt = defender.has_passive(PassiveEffect.TENACITY)
            if has_at and has_dt: pass
            elif has_at:
                self._destroy_unit(defender, op)
                self._fire_trigger_on_card(TriggerType.SURVIVOR, attacker, ap)
            elif has_dt: self._destroy_unit(attacker, ap)
            else: self._destroy_unit(attacker, ap); self._destroy_unit(defender, op)

    def _handle_defend(self, action):
        if self.phase != Phase.ACTIVATE: raise ValueError("Defend in Activate phase.")
        ap = self.active_player
        unit = self._find_unit_on_field(ap, action.unit_id)
        if unit is None or not unit.can_defend(): raise ValueError("Cannot defend.")
        unit.is_defending = True; unit.activated_this_turn = True
        self.log("DEFEND_DECLARED", {"unit": unit.name, "player": ap.name})
        self._fire_trigger_on_card(TriggerType.DEFEND, unit, ap)
        self._resolve_effect_queue()
        return True

    def _handle_ability(self, action):
        if self.phase != Phase.ACTIVATE: raise ValueError("Use abilities in Activate phase.")
        ap = self.active_player
        unit = self._find_unit_on_field(ap, action.unit_id)
        if unit is None or not unit.can_activate(): raise ValueError("Cannot activate.")
        unit.activated_this_turn = True
        self.log("ABILITY_ACTIVATED", {"unit": unit.name, "player": ap.name})
        self._fire_trigger_on_card(TriggerType.ABILITY, unit, ap, target_id=action.target_id)
        self._resolve_effect_queue()
        return True

    def _handle_attach_relic(self, action):
        if self.phase != Phase.ACTIVATE: raise ValueError("Attach relics in Activate phase.")
        ap = self.active_player
        relic = self._find_relic_on_field(ap, action.relic_id)
        if relic is None or relic.equipped_to is not None: raise ValueError("Relic not available.")
        unit = self._find_unit_on_field(ap, action.unit_id)
        if unit is None: raise ValueError("Unit not found.")
        unit.attach_relic(relic)
        self.log("RELIC_ATTACHED", {"relic": relic.name, "unit": unit.name})
        return True

    def _resolve_pending_choice(self, action):
        pc = self.pending_choice
        if action.player_index != pc.player_index: raise ValueError("Wrong player.")
        if isinstance(action, ChooseTargetAction):
            if pc.choice_type != ActionType.CHOOSE_TARGET: raise ValueError("Expected target.")
            if action.target_id not in pc.valid_ids: raise ValueError("Invalid target.")
            self.pending_choice = None
            if pc.callback: pc.callback(action.target_id)
        elif isinstance(action, ChooseCardAction):
            if pc.choice_type != ActionType.CHOOSE_CARD: raise ValueError("Expected card.")
            if action.card_id not in pc.valid_ids: raise ValueError("Invalid card.")
            self.pending_choice = None
            if pc.callback: pc.callback(action.card_id)
        elif isinstance(action, ChooseOptionAction):
            if pc.choice_type != ActionType.CHOOSE_OPTION: raise ValueError("Expected option.")
            if not (0 <= action.option_index < len(pc.options)): raise ValueError("Invalid option index.")
            self.pending_choice = None
            if pc.callback: pc.callback(action.option_index)
        elif isinstance(action, ChooseYesNoAction):
            if pc.choice_type != ActionType.CHOOSE_YES_NO: raise ValueError("Expected yes/no.")
            self.pending_choice = None
            if pc.callback: pc.callback(action.choice)
        else: raise ValueError("Choice mismatch.")
        self._resolve_effect_queue()
        return True

    def get_legal_actions(self):
        if self.is_over(): return []
        if self.pending_choice is not None: return self._get_choice_actions()
        ap = self.active_player; pi = self.active_player_index; actions = []
        if self.phase == Phase.DEVELOP:
            for card in ap.hand:
                if ap.coins >= card.cost:
                    if card.card_type == CardType.RELIC and card.subtype == CardSubtype.EQUIP:
                        for unit in ap.field_units: actions.append(PlayCardAction(pi, card.id, unit.id))
                        actions.append(PlayCardAction(pi, card.id))
                    else: actions.append(PlayCardAction(pi, card.id))
            actions.append(EndPhaseAction(pi))
        elif self.phase == Phase.ACTIVATE:
            op = self.opponent; defenders = op.get_defenders()
            for unit in ap.field_units:
                done = self._attacks_this_turn.get(unit.id, 0)
                max_atk = 2 if unit.has_passive(PassiveEffect.MULTI_ATTACK) else 1
                
                # Attack Logic
                # Basic check: Not Paralyzed, Not Defending, Summoning Sickness (unless Dash)
                can_atk_basic = (not unit.is_paralyzed() and 
                                 not unit.is_defending and 
                                 (not unit.deployed_this_turn or unit.has_passive(PassiveEffect.DASH)))
                
                # Activation check: Not activated OR (Multi-attack AND attacked previously this turn)
                # If unit attacked, activated=True and done>0. If unit used ability, activated=True and done=0.
                can_atk_activation = (not unit.activated_this_turn or 
                                     (unit.has_passive(PassiveEffect.MULTI_ATTACK) and done > 0))

                if can_atk_basic and can_atk_activation and done < max_atk:
                    valid_targets = []
                    flyer = unit.has_passive(PassiveEffect.FLY)
                    
                    # Blocking Defenders Logic
                    if flyer:
                        blocking = [d for d in defenders if d.has_passive(PassiveEffect.FLY)]
                    else:
                        blocking = defenders
                        
                    if blocking:
                        final_targets = blocking
                    else:
                        # Can attack anyone (defenders or non-defenders or face)
                        final_targets = op.field_units + ["opponent"]
                        
                    for t in final_targets:
                        # Cannot attack Flying Non-Defender if I don't fly
                        if t != "opponent":
                            t_fly = t.has_passive(PassiveEffect.FLY)
                            t_def = t.is_defending
                            if t_fly and not flyer and not t_def: continue
                            tid = t.id
                        else: tid = "opponent"
                        actions.append(UnitAttackAction(pi, unit.id, tid))

                if unit.can_defend() and not unit.is_defending: actions.append(UnitDefendAction(pi, unit.id))
                if unit.can_activate() and any(e.trigger == TriggerType.ABILITY for e in unit.effects):
                    actions.append(UnitAbilityAction(pi, unit.id))
            for relic in ap.field_relics:
                if relic.subtype == CardSubtype.EQUIP and relic.equipped_to is None:
                    for unit in ap.field_units: actions.append(AttachRelicAction(pi, relic.id, unit.id))
            actions.append(EndPhaseAction(pi))
        return actions

    def _get_choice_actions(self):
        pc = self.pending_choice; pi = pc.player_index; actions = []
        if pc.choice_type == ActionType.CHOOSE_TARGET:
            for tid in pc.valid_ids: actions.append(ChooseTargetAction(pi, tid))
        elif pc.choice_type == ActionType.CHOOSE_CARD:
            for cid in pc.valid_ids: actions.append(ChooseCardAction(pi, cid))
        elif pc.choice_type == ActionType.CHOOSE_YES_NO:
            actions.append(ChooseYesNoAction(pi, True))
            if pc.optional: actions.append(ChooseYesNoAction(pi, False))
        return actions

    def _fire_triggers(self, trigger, player, unit_filter=None):
        for card in list(player.field_units) + list(player.field_relics):
            if unit_filter and not unit_filter(card): continue
            self._fire_trigger_on_card(trigger, card, player)

    def _fire_trigger_on_card(self, trigger, card, player, **kwargs):
        is_copy = kwargs.get("is_copy", False)
        
        # Guardian Angel of Builders (110) check
        guardian_angel_enter = False
        if trigger == TriggerType.ENTER and not is_copy:
            guardian_angel_enter = any(u.name == "Guardian Angel of Builders" for u in player.field_units)

        # Guardian Angel of Destroyers (109) check
        guardian_angel_attack = False
        if trigger == TriggerType.ATTACK and not is_copy:
            guardian_angel_attack = any(u.name == "Guardian Angel of Destroyers" for u in player.field_units)

        for effect in card.effects:
            if effect.trigger == trigger:
                self._effect_queue.append((effect, card, player, kwargs))
                
                if guardian_angel_enter:
                     copy_kwargs = kwargs.copy()
                     copy_kwargs["is_copy"] = True
                     self._effect_queue.append((effect, card, player, copy_kwargs))
                     self.log("EFFECT_COPIED", {"source": "Guardian Angel of Builders", "target": card.name})

                if guardian_angel_attack:
                     copy_kwargs = kwargs.copy()
                     copy_kwargs["is_copy"] = True
                     self._effect_queue.append((effect, card, player, copy_kwargs))
                     self.log("EFFECT_COPIED", {"source": "Guardian Angel of Destroyers", "target": card.name})

    def _resolve_effect_queue(self):
        while self._effect_queue and self.pending_choice is None:
            effect, card, player, kwargs = self._effect_queue.pop(0)
            effect.resolve(self, card, player, **kwargs)

    # ── Extended Actions ──────────────────────────

    def create_token(self, template, owner, passives_extra=None):
        token = template.instantiate()
        token.game_ref = self
        token.owner_index = owner.index
        if passives_extra:
            token._temp_passives.extend(passives_extra)
        owner.field_units.append(token)
        token.deployed_this_turn = True
        owner.units_deployed_this_turn += 1
        self.log("TOKEN_CREATED", {"owner": owner.name, "token": token.name})
        return token

    def cure_unit(self, unit):
        unit.status_effects.clear(); unit.weak_tokens = 0
        self.log("CURED", {"unit": unit.name})

    def gain_control(self, unit, from_player, to_player):
        if unit in from_player.field_units:
            from_player.field_units.remove(unit)
            to_player.field_units.append(unit)
            unit.activated_this_turn = True
            self.log("GAIN_CONTROL", {"unit": unit.name, "to": to_player.name})

    def sacrifice_unit(self, unit, owner):
        if unit in owner.field_units:
            owner.units_sacrificed_this_turn += 1
            self._fire_trigger_on_card(TriggerType.DEATH, unit, owner)
            owner.send_to_graveyard(unit, Zone.FIELD_UNITS)
            self.log("SACRIFICED", {"unit": unit.name, "player": owner.name})

    def force_sacrifice(self, op):
        if not op.field_units: return
        unit = min(op.field_units, key=lambda u: u.attack + u.defense)
        self.sacrifice_unit(unit, op)

    def deal_damage_to_unit(self, unit, owner, damage):
        if damage <= 0: return
        unit.temp_def_reduction += damage
        self.log("DAMAGE_TO_UNIT", {"unit": unit.name, "damage": damage})
        if unit.defense <= 0: self._destroy_unit(unit, owner)

    def deal_damage_to_player(self, player, damage, source_player=None):
        player.life_points -= damage
        if source_player: source_player.combat_damage_dealt_this_turn = True
        self.log("PLAYER_DAMAGED", {"player": player.name, "damage": damage, "lp": player.life_points})
        self._check_win_conditions()

    def force_discard(self, player, count=1):
        if count <= 0 or not player.hand:
            return
        def prompt_next(remaining):
            if remaining <= 0 or not player.hand:
                return
            valid_ids = [c.id for c in player.hand]
            def callback(chosen_id):
                card = next((c for c in player.hand if c.id == chosen_id), None)
                if card:
                    player.hand.remove(card)
                    player.graveyard.append(card)
                    self.log("FORCED_DISCARD", {"player": player.name, "card": card.name})
                if remaining - 1 > 0 and player.hand:
                    prompt_next(remaining - 1)
            self.pending_choice = PendingChoice(
                player_index=player.index,
                choice_type=ActionType.CHOOSE_CARD,
                prompt=f"Choose a card to discard ({remaining} remaining)" if remaining > 1 else "Choose a card to discard",
                valid_ids=valid_ids,
                callback=callback
            )
        prompt_next(count)

    def deploy_from_graveyard(self, card, player):
        if card in player.graveyard and card.card_type == CardType.UNIT:
            player.graveyard.remove(card)
            card.reset_for_new_turn()
            card.activated_this_turn = True
            if card.has_passive(PassiveEffect.DASH): card.activated_this_turn = False
            player.field_units.append(card)
            player.units_deployed_this_turn += 1
            self.log("DEPLOYED_FROM_GY", {"card": card.name})

    def deploy_from_reserve(self, card, player):
        if card in player.reserve and card.card_type == CardType.UNIT:
            player.reserve.remove(card)
            card.reset_for_new_turn()
            card.activated_this_turn = True
            if card.has_passive(PassiveEffect.DASH): card.activated_this_turn = False
            player.field_units.append(card)
            player.units_deployed_this_turn += 1
            self.log("DEPLOYED_FROM_RESERVE", {"card": card.name})

    def win_game(self, player_index, reason="special"):
        self.winner = player_index
        self.phase = Phase.GAME_OVER
        self.log("GAME_OVER", {"winner": self.players[player_index].name, "reason": reason})

    def _destroy_unit(self, unit, owner):
        if unit not in owner.field_units: return
        self._fire_trigger_on_card(TriggerType.DEATH, unit, owner)
        owner.send_to_graveyard(unit, Zone.FIELD_UNITS)
        self.log("UNIT_DESTROYED", {"unit": unit.name, "player": owner.name})

    def _check_win_conditions(self):
        for i, player in enumerate(self.players):
            if player.life_points <= 0:
                self.winner = 1 - i
                self.phase = Phase.GAME_OVER
                self.log("GAME_OVER", {"winner": self.players[self.winner].name, "reason": "life_points"})
                return

    def is_over(self):
        return self.winner is not None or self.phase == Phase.GAME_OVER

    def _draw(self, player_index):
        player = self.players[player_index]
        has_book = any(r.name == "The Holy Book of Law" for r in player.field_relics)
        if not player.deck:
            if has_book:
                self.win_game(player_index, "holy_book"); return None
            self.winner = 1 - player_index
            self.phase = Phase.GAME_OVER
            self.log("GAME_OVER", {"winner": self.players[self.winner].name, "reason": "deck_out"})
            return None
        card = player.draw()
        self.log("DRAW", {"player": player.name, "card": card.name})
        return card

    def draw_cards(self, player_index, n):
        for _ in range(n):
            self._draw(player_index)
            if self.is_over(): break

    def look_top_cards(self, player, n):
        """Return top N cards of deck (no removal)."""
        return player.deck[:n]

    @property
    def active_player(self): return self.players[self.active_player_index]
    @property
    def opponent(self): return self.players[1 - self.active_player_index]

    def _find_card_in_hand(self, player, card_id):
        return next((c for c in player.hand if c.id == card_id), None)
    def _find_unit_on_field(self, player, card_id):
        return next((c for c in player.field_units if c.id == card_id), None)
    def _find_relic_on_field(self, player, card_id):
        return next((c for c in player.field_relics if c.id == card_id), None)

    def log(self, event_type, data=None):
        self.event_log.append(GameEvent(event_type, data or {}))

    def to_dict(self, observer_index=0):
        return {"turn_number": self.turn_number, "active_player": self.active_player_index,
                "phase": self.phase.value, "winner": self.winner,
                "players": [p.to_dict(i != observer_index) for i, p in enumerate(self.players)],
                "pending_choice": {"player": self.pending_choice.player_index,
                    "type": self.pending_choice.choice_type.value,
                    "prompt": self.pending_choice.prompt,
                    "valid_ids": self.pending_choice.valid_ids} if self.pending_choice else None}

    def __repr__(self):
        ap, op = self.active_player, self.opponent
        return (f"Turn {self.turn_number} | {self.phase.value} | "
                f"{ap.name} ({ap.life_points}LP {ap.coins}c {len(ap.hand)}h {len(ap.field_units)}u) | "
                f"{op.name} ({op.life_points}LP {len(op.field_units)}u)")
