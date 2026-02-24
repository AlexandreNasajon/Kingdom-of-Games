import random
from enums import Phase, TriggerType, PassiveEffect


class MatchAI:
    def __init__(self, engine, player_idx):
        self.engine = engine
        self.idx = player_idx

    def take_turn(self):
        e = self.engine
        if e.game_over:
            return

        if e.phase == Phase.DEVELOP:
            self._develop_phase()
            e.end_develop()

        if e.game_over:
            return

        if e.phase == Phase.ACTIVATE:
            self._activate_phase()
            e.end_activate()

    def _develop_phase(self):
        e = self.engine
        p = e.players[self.idx]
        playable = [(i, c) for i, c in enumerate(p.hand) if p.coins >= c.cost]
        playable.sort(key=lambda x: x[1].cost, reverse=True)

        for orig_idx, card in playable:
            real_idx = next((i for i, c in enumerate(p.hand) if c.id == card.id), None)
            if real_idx is not None and p.coins >= card.cost:
                e.play_card(real_idx)

    def _activate_phase(self):
        e = self.engine
        p = e.players[self.idx]
        opp = e.players[1 - self.idx]

        weak_units = [u for u in p.field_units if u.current_attack <= 1 and u.can_defend() and not u.is_defending]
        for u in weak_units:
            idx = p.field_units.index(u)
            e.declare_defend(idx)

        attackers = [u for u in p.field_units if u.can_attack()]
        for u in attackers:
            if e.game_over:
                break
            idx_in_field = next((i for i, fu in enumerate(p.field_units) if fu.id == u.id), None)
            if idx_in_field is None:
                continue

            if opp.has_defenders:
                defenders = opp.defenders
                best = None
                for d in defenders:
                    if u.has_passive(PassiveEffect.FLY) and not d.has_passive(PassiveEffect.FLY):
                        continue
                    if u.current_attack >= d.defense:
                        if best is None or d.defense > best.defense:
                            best = d
                if best:
                    t_idx = opp.field_units.index(best)
                    e.declare_attack(idx_in_field, t_idx)
                elif u.has_passive(PassiveEffect.FLY):
                    e.declare_attack(idx_in_field, None)
            else:
                best_target = None
                for j, enemy in enumerate(opp.field_units):
                    if u.current_attack >= enemy.defense:
                        if best_target is None or enemy.current_attack > opp.field_units[best_target].current_attack:
                            best_target = j
                if best_target is not None and opp.field_units[best_target].current_attack >= 3:
                    e.declare_attack(idx_in_field, best_target)
                else:
                    e.declare_attack(idx_in_field, None)

        for u in list(p.field_units):
            if u.can_activate() and not u.activated_this_turn:
                abilities = [ef for ef in u.effects if ef.trigger == TriggerType.ABILITY]
                if abilities:
                    idx = p.field_units.index(u)
                    e.use_ability(idx)
