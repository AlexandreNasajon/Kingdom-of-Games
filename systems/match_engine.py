import random
import copy
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple, Callable, Any
from enums import CardType, Phase, StatusEffect, TriggerType, PassiveEffect, Zone
from cards import CardTemplate, CardInstance, ALL_CARDS


@dataclass
class ChoiceRequest:
    """Posted by effect factories to pause resolution and request player input.

    When the active player is the AI (index != 0) the engine auto-resolves
    this by picking randomly from ``candidates`` and calling ``callback``.
    For the human player (index 0) the MatchState intercepts this and shows
    the appropriate selection UI.

    Attributes
    ----------
    kind:
        One of ``"target_opp_field"``, ``"target_own_field"``,
        ``"target_deck"``, ``"target_hand"``, ``"target_graveyard"``.
    candidates:
        List of ``CardInstance`` objects the player can choose from.
    count:
        Number of cards the player must (or may) select.
    min_count:
        Minimum number of selections required. ``0`` means optional / "up to".
    prompt:
        Human-readable instruction shown in the UI.
    callback:
        Called with ``list[CardInstance]`` once the selection is confirmed.
    optional:
        If True the player can cancel without choosing anything.
    """
    kind: str
    candidates: list
    count: int
    min_count: int
    prompt: str
    callback: Any  # Callable[[list], None]
    optional: bool = False
    prefer: str = "best"  # "best" → pick highest-value, "worst" → lowest-value, "neutral" → random
    revealed: list = None  # All cards to display in gallery; if set, candidates is the selectable subset


@dataclass
class PlayerState:
    name: str
    index: int
    life_points: int = 30
    coins: int = 0
    deck: List[CardInstance] = field(default_factory=list)
    hand: List[CardInstance] = field(default_factory=list)
    field_units: List[CardInstance] = field(default_factory=list)
    field_relics: List[CardInstance] = field(default_factory=list)
    graveyard: List[CardInstance] = field(default_factory=list)
    reserve: List[CardInstance] = field(default_factory=list)
    oblivion: List[CardInstance] = field(default_factory=list)
    life_lost_this_turn: int = 0
    units_sacrificed_this_turn: int = 0
    cards_played_this_turn: int = 0
    supports_played_this_turn: int = 0
    units_deployed_this_turn: int = 0

    def draw(self, count=1):
        drawn = []
        for _ in range(count):
            if not self.deck:
                return drawn
            card = self.deck.pop(0)
            self.hand.append(card)
            drawn.append(card)
        return drawn

    def can_draw(self):
        return len(self.deck) > 0

    @property
    def defenders(self):
        return [u for u in self.field_units if u.is_defending]

    @property
    def has_defenders(self):
        return len(self.defenders) > 0


@dataclass
class CombatResult:
    attacker: CardInstance
    defender: Optional[CardInstance]
    attacker_destroyed: bool = False
    defender_destroyed: bool = False
    damage_to_player: int = 0
    overrun_damage: int = 0
    is_direct: bool = False


@dataclass
class LogEntry:
    event: str
    data: Dict = field(default_factory=dict)


def _format_log_msg(event: str, data: dict) -> str:
    """Convert a log event to a human-readable combat message."""
    msg_map = {
        "PAY_LIFE_DRAW": lambda d: f"{d.get('player','?')} pays {d.get('cost',0)} LP, draws {d.get('draw',0)} card(s)",
        "EXHAUST":       lambda d: f"{d.get('card','?')} is exhausted",
        "SACRIFICE_GAIN":lambda d: f"{d.get('card','?')} sacrificed for {d.get('amount',0)} {d.get('resource','?')}",
        "DEBUFF_ENEMIES":lambda d: f"Enemies weakened: -{d.get('atk',0)} ATK / -{d.get('def',0)} DEF",
        "BECOME_DEFENDER":lambda d: f"{d.get('card','?')} takes defensive stance",
        "EXTRA_ATTACK":  lambda d: f"{d.get('card','?')} gets an extra attack!",
        "REFRESH_ALLIES":lambda d: f"All allies refreshed by {d.get('source','?')}",
        "POISON_TICK":   lambda d: f"{d.get('unit','?')} suffers poison!",
        "BURN_TICK":     lambda d: f"{d.get('unit','?')} takes burn damage!",
        "FORCE_SACRIFICE":lambda d: f"{d.get('player','?')} loses {d.get('count',0)} unit(s)",
        "RETURN_HAND":   lambda d: f"{d.get('card','?')} returned to hand",
        "DISCARD_DRAW":  lambda d: f"Discard {d.get('discard',0)}, draw {d.get('draw',0)}",
        "DEPLOY_GRAVEYARD_BUFF": lambda d: f"{d.get('card','?')} rises with new passives!",
        "REVEAL_DEPLOY": lambda d: f"Revealed & deployed: {', '.join(d.get('deployed', []))}",
        "PLAY_FREE":     lambda d: f"{d.get('card','?')} played for free!",
        "CONDITIONAL_BUFF": lambda d: f"{d.get('card','?')} gets a conditional buff",
        "GRANT_STATS":   lambda d: f"{d.get('unit','?')} gains +{d.get('atk',0)}/+{d.get('def',0)}",
        "X_COUNTERS_SWING": lambda d: f"Placed {d.get('x',0)} counters on all; life swing",
        "SACRIFICE_MANY":lambda d: f"Sacrificed {d.get('count',0)} unit(s) for {d.get('resource','?')}",
        "LOOK_ADD":      lambda d: f"Looked at {d.get('look',0)}, added {d.get('add',0)} to hand",
        "HEAL":          lambda d: f"{d.get('player','?')} healed {d.get('amount',0)} LP",
        "DRAW":          lambda d: f"{d.get('player','?')} drew {d.get('count',1)} card(s)",
        "MILL":          lambda d: f"{d.get('player','?')} milled {d.get('card','?')}",
        "DISCARD":       lambda d: f"{d.get('player','?')} discarded {d.get('card','?')}",
        "DAMAGE":        lambda d: f"{d.get('player','?')} took {d.get('amount',0)} damage from {d.get('source','?')}",
        "BOUNCE_TOP":    lambda d: f"{d.get('target','?')} was returned to top of deck",
        "BOUNCE_TOKEN_DESTROY": lambda d: f"{d.get('target','?')} token was destroyed",
        "SCRY":          lambda d: f"{d.get('player','?')} scried {d.get('amount',1)}",
        "GAIN_CONTROL":  lambda d: f"Gained control of {d.get('target','?')}",
    }
    fn = msg_map.get(event)
    if fn:
        try:
            return fn(data)
        except Exception:
            pass
            
    # Generic fallback so no effect is completely invisible!
    vals = [str(v) for k, v in data.items() if k != 'player']
    prefix = f"{data.get('player', '')} " if 'player' in data else ""
    return f"{prefix}{event.replace('_', ' ').title()}" + (f" ({', '.join(vals)})" if vals else "")

class MatchEngine:

    def __init__(self):
        self.players: List[PlayerState] = []
        self.active_player_idx: int = 0
        self.turn_number: int = 0
        self.phase: Phase = Phase.START
        self.game_over: bool = False
        self.winner: Optional[int] = None
        self._log_entries: List[LogEntry] = []
        self.pending_choice: Optional[ChoiceRequest] = None  # set by effect factories
        self.combat_log: List[str] = []
        self.turn_stats: Dict = {}  # for cards that track per-turn statistics

    def setup(self, p0_deck: List[CardTemplate], p1_deck: List[CardTemplate],
              p0_name="Player", p1_name="Opponent"):
        self.players = [
            PlayerState(name=p0_name, index=0),
            PlayerState(name=p1_name, index=1),
        ]
        # Relics are retired from match gameplay; strip them from both decks.
        p0_clean = [t for t in p0_deck if getattr(t, "card_type", None) != CardType.RELIC]
        p1_clean = [t for t in p1_deck if getattr(t, "card_type", None) != CardType.RELIC]
        fallback_pool = [t for t in ALL_CARDS if getattr(t, "card_type", None) != CardType.RELIC]
        if fallback_pool:
            while len(p0_clean) < 10:
                p0_clean.append(random.choice(fallback_pool))
            while len(p1_clean) < 10:
                p1_clean.append(random.choice(fallback_pool))

        for tmpl in p0_clean:
            inst = tmpl.instantiate()
            inst.owner_index = 0
            self.players[0].deck.append(inst)
        for tmpl in p1_clean:
            inst = tmpl.instantiate()
            inst.owner_index = 1
            self.players[1].deck.append(inst)

        random.shuffle(self.players[0].deck)
        random.shuffle(self.players[1].deck)

        # Player 0 draws 4 here; do_collect_phase() adds 1 more → 5 cards total on turn 1.
        # Player 1 draws 6 here (their collect phase hasn't run yet) → 6 cards.
        self.players[0].draw(4)
        self.players[1].draw(6)

        self.active_player_idx = 0
        self.turn_number = 1
        self.phase = Phase.COLLECT
        self.game_over = False
        self.winner = None
        self._log_entries = []
        self.pending_choice = None
        self.combat_log = []
        self.turn_stats = {}
        self._add_log("MATCH_START", {"p0": p0_name, "p1": p1_name})

    @property
    def active_player(self) -> PlayerState:
        return self.players[self.active_player_idx]

    @property
    def inactive_player(self) -> PlayerState:
        return self.players[1 - self.active_player_idx]

    def _add_log(self, event, data=None):
        entry = LogEntry(event, data or {})
        self._log_entries.append(entry)
        return entry

    # Public alias used by cards.py effects (which call game.log(...))
    def log(self, event, data=None):
        self._add_log(event, data)
        # Also push a human-readable message to the combat log for display
        if data:
            msg = _format_log_msg(event, data)
            if msg:
                self._add_combat_msg(msg)

    def _add_combat_msg(self, msg):
        self.combat_log.append(msg)

    # ── AI weight-based choice helpers ───────────────────────────────────

    def _get_ai_weights(self):
        if not hasattr(self, '_ai_weights') or self._ai_weights is None:
            try:
                from systems.ai_trainer import _load_weights
                self._ai_weights, _, _ = _load_weights()
            except Exception:
                self._ai_weights = {
                    "field_atk_value": 0.6,
                    "field_def_value": 0.4,
                    "hand_value": 0.4,
                    "tempo_value": 0.5,
                }
        return self._ai_weights

    def _ai_choose(self, candidates, count, prefer="best", kind=""):
        """Score candidates using trained weights and return the best/worst N."""
        if not candidates:
            return []
        count = min(count, len(candidates))
        if prefer == "neutral":
            return random.sample(candidates, count)
        w = self._get_ai_weights()
        atk_w = w.get("field_atk_value", 0.6)
        def_w = w.get("field_def_value", 0.4)
        hand_w = w.get("hand_value", 0.4)
        tempo_w = w.get("tempo_value", 0.5)

        def score(card):
            if hasattr(card, 'current_attack'):
                base = card.current_attack * atk_w + card.defense * def_w
                if hasattr(card, 'passives'):
                    if PassiveEffect.FLY in card.passives:
                        base += tempo_w
                    if PassiveEffect.OVERRUN in card.passives:
                        base += tempo_w * 0.7
                    if PassiveEffect.TENACITY in card.passives:
                        base += tempo_w * 0.5
                return base
            return getattr(card, 'cost', 0) * hand_w

        reverse = (prefer == "best")
        return sorted(candidates, key=score, reverse=reverse)[:count]

    # ── compatibility helpers used by cards.py effect functions ──────────

    def create_token(self, template, owner, passives_extra=None):
        """Create a token unit on owner's field."""
        from enums import Rarity
        token = template.instantiate()
        token.owner_index = owner.index
        if passives_extra:
            for p in passives_extra:
                if p not in token.passives:
                    token.passives.append(p)
        owner.field_units.append(token)
        token.deployed_this_turn = True
        owner.units_deployed_this_turn += 1
        self._add_combat_msg(f"Token created: {token.name}")
        self.check_lethal()
        return token

    def deal_damage_to_unit(self, unit, owner, damage):
        if damage <= 0:
            return
        unit.temp_def_reduction += damage
        self._add_combat_msg(f"{unit.name} takes {damage} damage!")
        if unit.defense <= 0:
            self.destroy_unit(owner, unit)
        self.check_lethal()

    def deal_damage_to_player(self, player, damage, source_player=None):

        if damage <= 0:
            return
        player.life_points -= damage
        self._add_combat_msg(f"{player.name} takes {damage} damage! ({player.life_points} LP left)")
        self.check_lethal()

    def draw_cards(self, player_index, n):
        p = self.players[player_index]
        for _ in range(n):
            if p.deck:
                p.draw(1)

    def cure_unit(self, unit):
        unit.status_effects.clear()
        unit.weak_tokens = 0
        self._add_combat_msg(f"{unit.name} is cured!")

    def gain_control(self, unit, from_player, to_player):
        if unit in from_player.field_units:
            from_player.field_units.remove(unit)
            to_player.field_units.append(unit)
            unit.activated_this_turn = True
            self._add_combat_msg(f"{to_player.name} gains control of {unit.name}!")

    def win_game(self, player_index, reason="special"):
        self.game_over = True
        self.winner = player_index
        self._add_combat_msg(f"{self.players[player_index].name} wins! ({reason})")

    def force_sacrifice(self, op):
        """Force opponent to sacrifice their weakest unit."""
        if not op.field_units:
            return
        unit = min(op.field_units, key=lambda u: u.current_attack + u.current_defense)
        self.sacrifice_unit(unit, op)
        self._add_combat_msg(f"{unit.name} is forced off the field!")

    def sacrifice_unit(self, unit, owner):
        if unit in owner.field_units:
            owner.units_sacrificed_this_turn += 1
            self.destroy_unit(owner, unit)
            self._add_combat_msg(f"{unit.name} is sacrificed!")



    def deploy_from_graveyard(self, card, player):
        if card in player.graveyard and card.card_type == CardType.UNIT:
            player.graveyard.remove(card)
            card.reset_for_new_turn()
            card.activated_this_turn = True
            player.field_units.append(card)
            player.units_deployed_this_turn += 1
            self._add_combat_msg(f"{card.name} rises from the graveyard!")

    def deploy_from_reserve(self, card, player):
        if card in player.reserve and card.card_type == CardType.UNIT:
            player.reserve.remove(card)
            card.reset_for_new_turn()
            card.activated_this_turn = True
            player.field_units.append(card)
            player.units_deployed_this_turn += 1
            self._add_combat_msg(f"{card.name} deployed from reserve!")

    def check_deck_out(self):
        for p in self.players:
            if not p.can_draw() and len(p.hand) == 0:
                self.game_over = True
                self.winner = 1 - p.index
                self._add_log("DECK_OUT", {"loser": p.name})
                return True
        return False

    def check_lethal(self):
        for p in self.players:
            if p.life_points <= 0:
                self.game_over = True
                self.winner = 1 - p.index
                self._add_log("LETHAL", {"loser": p.name})
                return True
        return False

    # === PHASE: COLLECT ===
    def do_collect_phase(self):
        p = self.active_player
        p.coins += 2
        p.life_lost_this_turn = 0

        if p.can_draw():
            drawn = p.draw(1)
            if drawn:
                self._add_combat_msg(f"{p.name} draws a card. (+2 coins)")
        else:
            # Deck is empty — skip the draw but do NOT end the game.
            # A player only loses by deck-out when a mandatory draw effect fires
            # and there is genuinely nothing left to draw.
            self._add_combat_msg(f"{p.name}'s deck is empty. Skipping draw.")

        self._fire_trigger(p, TriggerType.HARVEST)

        for u in list(p.field_units):
            if u.is_burned():
                u.add_weak(2)
                self._add_combat_msg(f"{u.name} takes burn damage! (-2 ATK/-2 DEF)")
                if u.current_defense <= 0:
                    self.destroy_unit(p, u)

        self.phase = Phase.DEVELOP
        self._add_log("COLLECT_DONE", {"player": p.name, "coins": p.coins})

    # === PHASE: DEVELOP ===
    def play_card(self, card_idx):
        p = self.active_player
        if self.phase != Phase.DEVELOP or card_idx >= len(p.hand):
            return False
        card = p.hand[card_idx]
        if p.coins < card.cost:
            return False

        p.coins -= card.cost
        p.hand.pop(card_idx)

        if card.card_type == CardType.UNIT:
            card.deployed_this_turn = True
            card.activated_this_turn = False
            p.field_units.append(card)
            self._add_combat_msg(f"{p.name} deploys {card.name} ({card.base_attack}/{card.base_defense})")
            self._fire_trigger_card(p, card, TriggerType.ENTER)
        elif card.card_type == CardType.SUPPORT:
            self._add_combat_msg(f"{p.name} casts {card.name}")
            self._fire_trigger_card(p, card, TriggerType.ENTER)
            p.graveyard.append(card)
        elif card.card_type == CardType.RELIC:
            # Safety path for legacy saves/decks: relics are no longer playable.
            self._add_combat_msg(f"{card.name} is retired and cannot be played.")
            p.graveyard.append(card)

        self.check_lethal()
        return True

    def end_develop(self):
        if self.phase == Phase.DEVELOP:
            self.phase = Phase.ACTIVATE
            self._add_log("DEVELOP_END", {"player": self.active_player.name})

    # === PHASE: ACTIVATE ===
    def declare_attack(self, attacker_idx, target_idx=None):
        p = self.active_player
        opp = self.inactive_player
        if self.phase != Phase.ACTIVATE:
            return None
        if attacker_idx >= len(p.field_units):
            return None
        attacker = p.field_units[attacker_idx]
        if not attacker.can_attack():
            return None

        attacker.activated_this_turn = True
        self._fire_trigger_card(p, attacker, TriggerType.ATTACK)

        if target_idx is not None and target_idx < len(opp.field_units):
            target = opp.field_units[target_idx]
            if attacker.has_passive(PassiveEffect.FLY) and not target.has_passive(PassiveEffect.FLY):
                if not target.is_defending:
                    return self._attack_direct(p, opp, attacker)
            return self._resolve_combat(p, opp, attacker, target)
        else:
            if opp.has_defenders:
                non_fly_defenders = [d for d in opp.defenders
                                     if not (attacker.has_passive(PassiveEffect.FLY) and not d.has_passive(PassiveEffect.FLY))]
                if non_fly_defenders:
                    target = non_fly_defenders[0]
                    return self._resolve_combat(p, opp, attacker, target)
            return self._attack_direct(p, opp, attacker)

    def _attack_direct(self, p, opp, attacker):
        dmg = attacker.current_attack
        opp.life_points -= dmg
        self._add_combat_msg(f"{attacker.name} attacks {opp.name} directly for {dmg}!")
        self._fire_trigger_card(p, attacker, TriggerType.LOOT)
        result = CombatResult(attacker=attacker, defender=None, damage_to_player=dmg, is_direct=True)
        self.check_lethal()
        return result

    def _resolve_combat(self, atk_player, def_player, attacker, defender):
        a_atk = attacker.current_attack
        d_def = defender.defense
        d_atk = defender.current_attack if not defender.is_defending else 0
        result = CombatResult(attacker=attacker, defender=defender)

        self._add_combat_msg(f"{attacker.name} ({a_atk} ATK) attacks {defender.name} ({d_def} DEF)")

        # 0 ATK units can attack (triggering ATTACK effects) but deal no damage —
        # no clash, no destruction, not even against a 0 DEF defender.
        if a_atk == 0:
            self._add_combat_msg(f"{attacker.name} has 0 ATK — attack deals no damage.")
            self.check_lethal()
            return result

        if a_atk == d_def:
            if not attacker.has_passive(PassiveEffect.TENACITY):
                result.attacker_destroyed = True
            result.defender_destroyed = True
            self._add_combat_msg("Clash! Both units fall!" if result.attacker_destroyed else f"{attacker.name} survives with Tenacity!")
        elif a_atk > d_def:
            result.defender_destroyed = True
            excess = a_atk - d_def
            if attacker.has_passive(PassiveEffect.OVERRUN) and excess > 0:
                result.overrun_damage = excess
                def_player.life_points -= excess
                self._add_combat_msg(f"{defender.name} destroyed! Overrun {excess} to {def_player.name}!")
            else:
                self._add_combat_msg(f"{defender.name} destroyed!")
            self._fire_trigger_card(atk_player, attacker, TriggerType.LOOT)
        else:
            result.attacker_destroyed = True
            defender.temp_def_reduction += a_atk
            self._add_combat_msg(f"{attacker.name} destroyed! {defender.name} DEF reduced by {a_atk} this turn.")

        if result.defender_destroyed:
            self.destroy_unit(def_player, defender)
            self._fire_trigger_card(atk_player, attacker, TriggerType.SURVIVOR)
        if result.attacker_destroyed:
            self.destroy_unit(atk_player, attacker)
            if not result.defender_destroyed:
                self._fire_trigger_card(def_player, defender, TriggerType.SURVIVOR)



        self.check_lethal()
        return result

    def declare_defend(self, unit_idx):
        p = self.active_player
        if self.phase != Phase.ACTIVATE:
            return False
        if unit_idx >= len(p.field_units):
            return False
        unit = p.field_units[unit_idx]
        if not unit.can_defend():
            return False
        unit.is_defending = True
        unit.activated_this_turn = True
        self._fire_trigger_card(p, unit, TriggerType.DEFEND)
        self._add_combat_msg(f"{unit.name} defends!")
        return True

    def use_ability(self, unit_idx):
        p = self.active_player
        if self.phase != Phase.ACTIVATE:
            return False
        if unit_idx >= len(p.field_units):
            return False
        unit = p.field_units[unit_idx]
        if not unit.can_activate():
            return False

        ability_effects = [e for e in unit.effects if e.trigger == TriggerType.ABILITY]
        if not ability_effects:
            return False

        unit.activated_this_turn = True
        self._fire_trigger_card(p, unit, TriggerType.ABILITY)
        self._add_combat_msg(f"{unit.name} uses ability!")
        self.check_lethal()
        return True


    def end_activate(self):
        if self.phase == Phase.ACTIVATE:
            self.phase = Phase.END
            self._do_end_phase()

    # === PHASE: END ===
    def _do_end_phase(self):
        p = self.active_player
        self._fire_trigger(p, TriggerType.CLOSURE)

        for u in list(p.field_units):
            if u.is_poisoned():
                u.add_weak(1)
                self._add_combat_msg(f"{u.name} takes poison! (-1 ATK/-1 DEF)")
                if u.current_defense <= 0:
                    self.destroy_unit(p, u)

        for u in p.field_units:
            if u.is_paralyzed():
                u.status_effects.remove(StatusEffect.PARALYZED)
                u.is_defending = False

        for u in p.field_units:
            u.temp_def_reduction = 0

        self._add_log("TURN_END", {"player": p.name, "turn": self.turn_number})
        self._advance_turn()

    def _advance_turn(self):
        self.active_player_idx = 1 - self.active_player_idx
        if self.active_player_idx == 0:
            self.turn_number += 1

        # Reset per-turn counters for the now-active player
        p = self.active_player
        p.units_sacrificed_this_turn = 0
        p.cards_played_this_turn = 0
        p.supports_played_this_turn = 0
        p.units_deployed_this_turn = 0
        p.life_lost_this_turn = 0
        self.turn_stats = {}

        for u in p.field_units:
            u.reset_for_new_turn()

        self.phase = Phase.COLLECT
        if not self.game_over:
            self.do_collect_phase()

    # === HELPERS ===
    def destroy_unit(self, player, unit):
        if unit in player.field_units:
            player.field_units.remove(unit)
            for relic in list(unit.equipped_relics):
                unit.detach_relic(relic)
            player.graveyard.append(unit)
            # Standard death trigger fired upon any destruction
            self._fire_trigger_card(player, unit, TriggerType.DEATH)

    def _fire_trigger(self, player, trigger_type):
        for u in list(player.field_units):
            self._fire_trigger_card(player, u, trigger_type)

    def _fire_trigger_card(self, player, card, trigger_type):
        for eff in card.effects:
            # Only fire effects whose trigger exactly matches the current trigger.
            # TriggerType.NONE means "passive / static" — these are NEVER fired as
            # triggered effects; they modify state continuously during other checks.
            if eff.trigger != trigger_type:
                continue
            try:
                eff.resolve(self, card, player)
            except Exception as exc:
                self._add_combat_msg(f"[ERR] {card.name} effect: {exc}")
            # After each effect, check if a pending_choice was posted.
            # For AI (pidx != 0): auto-resolve immediately.
            # For human (pidx == 0): leave it set — MatchState will intercept.
            if self.pending_choice is not None:
                pidx = 0 if self.players[0] is player else 1
                if pidx != 0:  # AI auto-resolve — loop to handle chained choices
                    while self.pending_choice is not None:
                        req = self.pending_choice
                        self.pending_choice = None
                        cands = req.candidates
                        choose_n = min(req.count, len(cands))
                        if choose_n <= 0:
                            chosen = []
                        else:
                            chosen = self._ai_choose(cands, choose_n, req.prefer, req.kind)
                        try:
                            req.callback(chosen)
                        except Exception as exc:
                            self._add_combat_msg(f"[ERR] AI choice callback: {exc}")
                # Human: stop processing further effects on this card until
                # the player resolves the choice (the callback will have been
                # queued; further effects are deferred to avoid ordering bugs).
                break
        self._cleanup_dead_units()


    def _cleanup_dead_units(self):
        for p in self.players:
            for u in list(p.field_units):
                effective_def = u.current_defense - u.damage_taken
                # A unit only dies if actual damage was dealt (damage_taken > 0)
                # OR if stat-reduction (burn/poison/counters) pushed current_defense negative.
                # Units that simply start with 0 DEF must not auto-die on field entry.
                if effective_def <= 0 and (u.damage_taken > 0 or u.current_defense < 0):
                    self.destroy_unit(p, u)


    def get_legal_actions(self, player_idx):
        p = self.players[player_idx]
        opp = self.players[1 - player_idx]
        actions = []

        if self.phase == Phase.DEVELOP:
            for i, card in enumerate(p.hand):
                if p.coins >= card.cost:
                    actions.append(("play", i))
            actions.append(("end_develop",))

        elif self.phase == Phase.ACTIVATE:
            for i, unit in enumerate(p.field_units):
                if unit.can_attack():
                    if opp.has_defenders:
                        for j, d in enumerate(opp.field_units):
                            if d.is_defending:
                                can_bypass = unit.has_passive(PassiveEffect.FLY) and not d.has_passive(PassiveEffect.FLY)
                                if not can_bypass:
                                    actions.append(("attack", i, j))
                        if unit.has_passive(PassiveEffect.FLY):
                            all_fly = all(d.has_passive(PassiveEffect.FLY) for d in opp.defenders)
                            if not all_fly:
                                actions.append(("attack_direct", i))
                    else:
                        for j in range(len(opp.field_units)):
                            actions.append(("attack", i, j))
                        actions.append(("attack_direct", i))

                if unit.can_defend() and not unit.is_defending:
                    actions.append(("defend", i))

                ability_effs = [e for e in unit.effects if e.trigger == TriggerType.ABILITY]
                if ability_effs and unit.can_activate():
                    actions.append(("ability", i))

            actions.append(("end_activate",))

        return actions
