import pygame
import math
import random
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from systems.match_engine import MatchEngine
from systems.match_ai import MatchAI
from systems.sound_manager import SoundManager
from cards import ALL_CARDS, CardTemplate, Rarity
from enums import Phase, CardType, TriggerType, PassiveEffect


OPP_NAMES = [
    "Desert Fox", "Sand Viper", "Dust Devil", "Oasis Sage", "Dune Walker",
    "Scorpion King", "Mirage Hunter", "Palm Shade", "Sandstorm Sage",
]

COLOR_BOARD_BG = (18, 12, 8)
COLOR_BOARD_TOP = (35, 20, 15)
COLOR_BOARD_BOT = (15, 25, 35)
COLOR_FIELD_LINE = (80, 60, 40)
COLOR_LP_GREEN = (80, 200, 80)
COLOR_LP_RED = (200, 80, 80)
COLOR_COIN_GOLD = (255, 215, 0)
COLOR_PHASE_ACTIVE = (56, 189, 248)
COLOR_PHASE_DIM = (60, 60, 70)
COLOR_ATK_RED = (220, 60, 60)
COLOR_DEF_BLUE = (60, 100, 220)
COLOR_MANA_GEM = (30, 120, 255)
COLOR_POPUP_BG = (20, 16, 12, 230)
COLOR_POPUP_BORDER = (140, 110, 60)

COLOR_AURA_VALID = (255, 220, 50)
COLOR_AURA_CURSOR = (60, 140, 255)
COLOR_AURA_SELECTED = (220, 50, 50)

EVENT_ANIM_COLORS = {
    "combat":  (220,  60,  60),
    "deploy":  (100, 200, 100),
    "defend":  ( 60, 110, 230),
    "poison":  (140,  50, 220),
    "burn":    (230, 130,  30),
    "heal":    ( 60, 220, 110),
    "ability": (220, 180,  50),
    "info":    (140, 130, 110),
}
EVENT_ANIM_LABELS = {
    "combat":  "COMBAT",
    "deploy":  "DEPLOYED",
    "defend":  "DEFEND",
    "poison":  "POISON",
    "burn":    "BURN",
    "heal":    "HEALED",
    "ability": "ABILITY",
    "info":    "EVENT",
}

MINI_W = 70
MINI_H = 95
FIELD_CARD_W = 60
FIELD_CARD_H = 80

HAND_Y = SCREEN_HEIGHT - MINI_H - 18
OPP_HAND_Y = 8
PLAYER_FIELD_Y = SCREEN_HEIGHT // 2 + 30
OPP_FIELD_Y = SCREEN_HEIGHT // 2 - 30 - FIELD_CARD_H
DIVIDER_Y = SCREEN_HEIGHT // 2

PHASE_NAMES = {
    Phase.COLLECT: "COLLECT",
    Phase.DEVELOP: "DEPLOY",
    Phase.ACTIVATE: "BATTLE",
    Phase.END: "END",
}


def build_ai_deck():
    pool = [c for c in ALL_CARDS if c.rarity in (Rarity.COMMON, Rarity.RARE)]
    if len(pool) < 30:
        pool = list(ALL_CARDS)
    deck = []
    names_used = {}
    random.shuffle(pool)
    for c in pool:
        if len(deck) >= 30:
            break
        if names_used.get(c.name, 0) < 3:
            deck.append(c)
            names_used[c.name] = names_used.get(c.name, 0) + 1
    while len(deck) < 30:
        deck.append(random.choice(pool))
    return deck


_PIXEL_CACHE = {}


def _make_pixel_dust(size=6):
    key = ("dust", size)
    if key in _PIXEL_CACHE:
        return _PIXEL_CACHE[key]
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    colors = [(210, 190, 150), (190, 170, 130), (230, 210, 170), (170, 150, 110)]
    for y in range(size):
        for x in range(size):
            dx, dy = x - size // 2, y - size // 2
            if dx * dx + dy * dy <= (size // 2) * (size // 2):
                c = random.choice(colors)
                a = random.randint(100, 200)
                s.set_at((x, y), (*c, a))
    _PIXEL_CACHE[key] = s
    return s


def _make_pixel_spark(w=5, h=3):
    key = ("spark", w, h)
    if key in _PIXEL_CACHE:
        return _PIXEL_CACHE[key]
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    colors = [(255, 200, 80), (255, 160, 40), (255, 240, 120)]
    for y in range(h):
        for x in range(w):
            if random.random() < 0.7:
                c = random.choice(colors)
                a = random.randint(150, 255)
                s.set_at((x, y), (*c, a))
    _PIXEL_CACHE[key] = s
    return s


def _make_pixel_shield(size=8):
    key = ("shield", size)
    if key in _PIXEL_CACHE:
        return _PIXEL_CACHE[key]
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(size):
        for x in range(size):
            dx, dy = x - size // 2, y - size // 2
            dist = math.sqrt(dx * dx + dy * dy)
            if size // 2 - 2 < dist < size // 2:
                a = random.randint(120, 200)
                s.set_at((x, y), (80, 160, 255, a))
    _PIXEL_CACHE[key] = s
    return s


def _make_pixel_hit(size=7):
    key = ("hit", size)
    if key in _PIXEL_CACHE:
        return _PIXEL_CACHE[key]
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    colors = [(255, 80, 40), (255, 120, 30), (255, 200, 60), (255, 255, 100)]
    for y in range(size):
        for x in range(size):
            dx, dy = x - size // 2, y - size // 2
            if abs(dx) + abs(dy) <= size // 2:
                if random.random() < 0.6:
                    c = random.choice(colors)
                    s.set_at((x, y), (*c, random.randint(150, 255)))
    _PIXEL_CACHE[key] = s
    return s


def _make_pixel_poison(size=5):
    key = ("poison", size)
    if key in _PIXEL_CACHE:
        return _PIXEL_CACHE[key]
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(size):
        for x in range(size):
            dx, dy = x - size // 2, y - size // 2
            if dx * dx + dy * dy <= (size // 2) ** 2:
                s.set_at((x, y), (130, 40, 210, random.randint(130, 220)))
    _PIXEL_CACHE[key] = s
    return s


def _make_pixel_fire(size=5):
    key = ("fire", size)
    if key in _PIXEL_CACHE:
        return _PIXEL_CACHE[key]
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(size):
        for x in range(size):
            dx, dy = x - size // 2, y - size // 2
            if dx * dx + dy * dy <= (size // 2) ** 2:
                t = 1.0 - (y / max(size - 1, 1))
                r_ = int(255 * t + 180 * (1 - t))
                g_ = int(120 * t)
                s.set_at((x, y), (r_, g_, 0, random.randint(150, 230)))
    _PIXEL_CACHE[key] = s
    return s


def _make_pixel_heal(size=6):
    key = ("heal", size)
    if key in _PIXEL_CACHE:
        return _PIXEL_CACHE[key]
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(size):
        for x in range(size):
            dx, dy = x - size // 2, y - size // 2
            if dx * dx + dy * dy <= (size // 2) ** 2:
                s.set_at((x, y), (60, 230, 110, random.randint(130, 220)))
    _PIXEL_CACHE[key] = s
    return s


class MatchParticle:
    def __init__(self, x, y, sprite=None, color=None, size=3, life=40, vx=0, vy=0):
        self.x, self.y = x, y
        self.sprite = sprite
        self.color = color or (200, 180, 140)
        self.size = size
        self.life = life
        self.max_life = life
        self.vx, self.vy = vx, vy

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.04
        self.vx *= 0.98
        self.life -= 1

    @property
    def alpha(self):
        return max(0, int((self.life / self.max_life) * 255))

    def draw(self, surface, sx=0, sy=0):
        if self.life <= 0:
            return
        px, py = int(self.x + sx), int(self.y + sy)
        if self.sprite:
            faded = self.sprite.copy()
            faded.set_alpha(self.alpha)
            surface.blit(faded, (px - faded.get_width() // 2, py - faded.get_height() // 2))
        else:
            s = pygame.Surface((self.size * 2, self.size * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.color, self.alpha), (self.size, self.size), self.size)
            surface.blit(s, (px - self.size, py - self.size))


def _draw_aura(screen, rect, color, timer):
    t = timer / 300.0
    pulse = (math.sin(t * 2.5) + 1) * 0.5
    a_outer = int(20 + pulse * 30)
    a_mid = int(50 + pulse * 50)
    draw_rect_alpha(screen, (*color, a_outer),
                    (rect.x - 6, rect.y - 6, rect.w + 12, rect.h + 12), border_radius=10)
    draw_rect_alpha(screen, (*color, a_mid),
                    (rect.x - 3, rect.y - 3, rect.w + 6, rect.h + 6), border_radius=8)
    pygame.draw.rect(screen, color, (rect.x - 1, rect.y - 1, rect.w + 2, rect.h + 2), 2, border_radius=7)


class MatchState:
    def __init__(self, game):
        self.game = game
        self.engine = None
        self.ai = None
        self.hand_cursor = 0
        self.field_cursor = 0
        self.target_cursor = 0
        self.mode = "hand"
        self.anim_timer = 0
        self.particles = []
        self.shake_timer = 0
        self.shake_intensity = 0
        self.flash_timer = 0
        self.flash_color = (255, 255, 255)
        self.result_timer = 0
        self.opp_name = ""
        self.is_npc_duel = False
        self.npc_ref = None

        self.preview_card = None
        self.preview_card_idx = -1

        self.action_popup_unit = None
        self.action_popup_idx = -1
        self.action_popup_options = []
        self.action_popup_cursor = 0

        self.selected_targets = []
        self.valid_target_indices = []
        self.selecting_targets = False
        self.multi_select = False
        self.target_callback = None

        self.end_phase_btn_rect = pygame.Rect(0, 0, 0, 0)

        self._dust_sprites = [_make_pixel_dust(random.choice([4, 5, 6])) for _ in range(6)]
        self._spark_sprites = [_make_pixel_spark() for _ in range(4)]
        self._shield_sprites = [_make_pixel_shield(random.choice([6, 8, 10])) for _ in range(4)]
        self._hit_sprites = [_make_pixel_hit(random.choice([5, 7, 9])) for _ in range(4)]
        self._poison_sprites = [_make_pixel_poison() for _ in range(4)]
        self._fire_sprites = [_make_pixel_fire() for _ in range(4)]
        self._heal_sprites = [_make_pixel_heal() for _ in range(4)]

        self.event_popup = None   # currently shown event popup dict
        self.event_queue = []     # queued event popups waiting to be shown
        self.popup_min_timer = 0  # frames; popup cannot be dismissed before this reaches 0

        # Sound manager (initialised lazily; does nothing if mixer not ready)
        self._sound = SoundManager()

        # Pre-cached diagonal hatch textures for board zones (created once)
        self._board_hatch_top = self._make_hatch(SCREEN_WIDTH, DIVIDER_Y)
        self._board_hatch_bot = self._make_hatch(SCREEN_WIDTH, SCREEN_HEIGHT - DIVIDER_Y)

        # Animation sequences for card effects (each entry is a dict with
        # 'type', 'timer', and optional extra data)
        self._effect_anims: list = []   # active full-screen effect animations

    def start_match(self, player_deck_templates, opp_name=None, is_npc=False, npc_ref=None):
        self.engine = MatchEngine()
        self.opp_name = opp_name or random.choice(OPP_NAMES)
        self.is_npc_duel = is_npc
        self.npc_ref = npc_ref
        ai_deck = build_ai_deck()
        self.engine.setup(player_deck_templates, ai_deck, "You", self.opp_name)
        self.ai = MatchAI(self.engine, 1)
        self.engine.do_collect_phase()
        self.hand_cursor = 0
        self.field_cursor = 0
        self.target_cursor = 0
        self.mode = "hand"
        self.particles = []
        self.result_timer = 0
        self.shake_timer = 0
        self.preview_card = None
        self.action_popup_unit = None
        self.selected_targets = []
        self.selecting_targets = False
        self.event_popup = None
        self.event_queue = []
        self.popup_min_timer = 0
        self._effect_anims = []
        # Stop overworld music during battle
        self._sound.stop_music()

    def update(self, inp):
        g = self.game
        e = self.engine
        if not e:
            return

        self.anim_timer += 1
        self._update_particles()
        self._spawn_ambient_dust()
        self._update_effect_anims()

        if self.shake_timer > 0:
            self.shake_timer -= 1
        if self.flash_timer > 0:
            self.flash_timer -= 1
        if self.popup_min_timer > 0:
            self.popup_min_timer -= 1

        # Freeze all other input while an event popup is waiting for confirmation
        if self.event_popup is not None:
            # Only allow dismiss once the minimum display time has elapsed
            if self.popup_min_timer <= 0 and (inp["interact"] or inp["cancel"]):
                self._next_event_popup()
                pygame.time.wait(80)
            return

        if e.game_over:
            self.result_timer += 1
            if self.result_timer == 1:
                # Play victory/defeat jingle once
                if e.winner == 0:
                    self._sound.play("victory")
                else:
                    self._sound.play("defeat")
            if inp["interact"] or inp["cancel"]:
                if self.result_timer > 30:
                    self._sound.play_music()
                    if g.tournament_active:
                        # Return to tournament state with the round result
                        g.tournament_last_result = "win" if e.winner == 0 else "loss"
                        g.state = STATE_TOURNAMENT
                    else:
                        if e.winner == 0:
                            g.dialogue_lines = [f"You defeated {self.opp_name}!"]
                        else:
                            g.dialogue_lines = [f"{self.opp_name} defeated you..."]
                        g.state = STATE_OVERWORLD
                        if self.is_npc_duel:
                            g.current_interacting_npc = None
            return

        if e.active_player_idx == 1:
            prev_len = len(e.combat_log)
            self.ai.take_turn()
            self._capture_and_queue_events(prev_len)
            return

        if self.selecting_targets:
            self._handle_target_selection(inp)
            return

        if self.preview_card is not None:
            self._handle_preview(inp)
            return

        if self.action_popup_unit is not None:
            self._handle_action_popup(inp)
            return

        p = e.players[0]

        if e.phase == Phase.DEVELOP:
            self._handle_develop(inp, p)
        elif e.phase == Phase.ACTIVATE:
            self._handle_activate(inp, p, e.players[1])

    def _handle_develop(self, inp, p):
        e = self.engine
        hand = p.hand

        if inp["start"] or inp["cancel"]:
            e.end_develop()
            self._sound.play("phase_change")
            self.mode = "hand"
            return

        if not hand:
            e.end_develop()
            self.mode = "hand"
            return

        if inp["dx"] != 0:
            self.hand_cursor += inp["dx"]
            self.hand_cursor = max(0, min(len(hand) - 1, self.hand_cursor))
            self._sound.play("navigate")

        if inp["interact"]:
            if self.hand_cursor < len(hand):
                self.preview_card = hand[self.hand_cursor]
                self.preview_card_idx = self.hand_cursor
                self._sound.play("confirm")

    def _handle_preview(self, inp):
        e = self.engine
        p = e.players[0]

        if inp["cancel"]:
            self.preview_card = None
            self.preview_card_idx = -1
            return

        if inp["interact"]:
            card = self.preview_card
            idx = self.preview_card_idx
            if idx < len(p.hand) and p.coins >= card.cost:
                prev_len = len(e.combat_log)
                e.play_card(idx)
                self._capture_and_queue_events(prev_len)
                if self.hand_cursor >= len(p.hand):
                    self.hand_cursor = max(0, len(p.hand) - 1)
                self._sound.play("deploy")
            self.preview_card = None
            self.preview_card_idx = -1

    def _handle_activate(self, inp, p, opp):
        e = self.engine

        if inp["start"] or inp["cancel"]:
            if self.mode == "target":
                self._sound.play("cancel")
                self.mode = "field"
                return
            e.end_activate()
            self._sound.play("phase_change")
            self.mode = "hand"
            return

        if self.mode == "hand":
            self.mode = "field"
            self.field_cursor = 0

        if self.mode == "field":
            units = p.field_units
            if not units:
                e.end_activate()
                self.mode = "hand"
                return

            if inp["dx"] != 0:
                self.field_cursor += inp["dx"]
                self.field_cursor = max(0, min(len(units) - 1, self.field_cursor))
                self._sound.play("navigate")

            if inp["interact"]:
                if self.field_cursor < len(units):
                    unit = units[self.field_cursor]
                    self._open_action_popup(unit, self.field_cursor)
                    self._sound.play("confirm")

        elif self.mode == "target":
            opp_units = opp.field_units
            has_fly = (self.field_cursor < len(p.field_units) and
                       p.field_units[self.field_cursor].has_passive(PassiveEffect.FLY))
            if opp.has_defenders and not has_fly:
                valid_units = [i for i, u in enumerate(opp_units) if u.is_defending]
            else:
                valid_units = list(range(len(opp_units)))
            valid_indices = valid_units + [-1]

            if inp["dx"] != 0:
                self.target_cursor += inp["dx"]
                self.target_cursor = max(0, min(len(valid_indices) - 1, self.target_cursor))
                self._sound.play("navigate")

            if inp["interact"]:
                sel = valid_indices[self.target_cursor] if self.target_cursor < len(valid_indices) else -1
                prev_len = len(e.combat_log)
                if sel == -1:
                    result = e.declare_attack(self.field_cursor, None)
                else:
                    result = e.declare_attack(self.field_cursor, sel)
                if result:
                    self._on_combat_result(result)
                self._capture_and_queue_events(prev_len)
                self.mode = "field"
                self.field_cursor = min(self.field_cursor, max(0, len(p.field_units) - 1))

    def _begin_target_selection(self, valid_indices, is_opp_field=True, multi=False, callback=None):
        self.selecting_targets = True
        self.valid_target_indices = valid_indices
        self.selected_targets = []
        self.target_cursor = 0
        self.multi_select = multi
        self.target_callback = callback

    def _handle_target_selection(self, inp):
        valid = self.valid_target_indices
        if not valid:
            self._end_target_selection()
            return

        if inp["cancel"]:
            if self.selected_targets:
                self.selected_targets.pop()
            else:
                self._end_target_selection()
            return

        if inp["dx"] != 0:
            self.target_cursor += inp["dx"]
            self.target_cursor = max(0, min(len(valid) - 1, self.target_cursor))

        if inp["interact"]:
            idx = valid[self.target_cursor]
            if idx in self.selected_targets:
                self.selected_targets.remove(idx)
            else:
                self.selected_targets.append(idx)
                if not self.multi_select:
                    if self.target_callback:
                        self.target_callback(self.selected_targets)
                    self._end_target_selection()
                    return

        if inp["start"] and self.multi_select and self.selected_targets:
            if self.target_callback:
                self.target_callback(self.selected_targets)
            self._end_target_selection()

    def _end_target_selection(self):
        self.selecting_targets = False
        self.selected_targets = []
        self.valid_target_indices = []
        self.target_callback = None

    def _open_action_popup(self, unit, idx):
        options = []
        if unit.can_attack():
            options.append("Attack")
        if unit.can_defend() and not unit.is_defending:
            options.append("Defend")
        has_ability = any(ef.trigger == TriggerType.ABILITY for ef in unit.effects)
        if has_ability and unit.can_activate():
            options.append("Ability")
        options.append("Cancel")

        self.action_popup_unit = unit
        self.action_popup_idx = idx
        self.action_popup_options = options
        self.action_popup_cursor = 0

    def _handle_action_popup(self, inp):
        e = self.engine
        opts = self.action_popup_options

        if inp["cancel"]:
            self._sound.play("cancel")
            self._close_action_popup()
            return

        if inp["dy"] != 0:
            self.action_popup_cursor += inp["dy"]
            self.action_popup_cursor = max(0, min(len(opts) - 1, self.action_popup_cursor))
            self._sound.play("navigate")

        if inp["interact"]:
            choice = opts[self.action_popup_cursor]
            idx = self.action_popup_idx

            if choice == "Attack":
                self._close_action_popup()
                self.mode = "target"
                self.target_cursor = 0
            elif choice == "Defend":
                prev_len = len(e.combat_log)
                e.declare_defend(idx)
                self._sound.play("defend")
                self._capture_and_queue_events(prev_len)
                self._close_action_popup()
            elif choice == "Ability":
                prev_len = len(e.combat_log)
                e.use_ability(idx)
                self._sound.play("ability")
                self._capture_and_queue_events(prev_len)
                self._close_action_popup()
            else:
                self._close_action_popup()

    def _close_action_popup(self):
        self.action_popup_unit = None
        self.action_popup_idx = -1
        self.action_popup_options = []
        self.action_popup_cursor = 0

    # ---------------------------------------------------------------
    # EVENT POPUP SYSTEM
    # ---------------------------------------------------------------
    def _capture_and_queue_events(self, prev_log_len):
        new_msgs = self.engine.combat_log[prev_log_len:]
        if not new_msgs:
            return
        anim = self._infer_anim_type(new_msgs)
        self.event_queue.append({"lines": list(new_msgs), "anim": anim})
        if self.event_popup is None:
            self._next_event_popup()

    def _next_event_popup(self):
        if self.event_queue:
            self.event_popup = self.event_queue.pop(0)
            self._trigger_event_anim(self.event_popup["anim"])
            # Enforce minimum 1-second display (60 frames @ 60 fps)
            self.popup_min_timer = 60
        else:
            self.event_popup = None

    def _infer_anim_type(self, msgs):
        combined = " ".join(msgs).lower()
        if "poison" in combined:
            return "poison"
        if "burn" in combined:
            return "burn"
        if "heal" in combined or ("life" in combined and "gain" in combined):
            return "heal"
        if "defends" in combined:
            return "defend"
        if "deploys" in combined or "casts" in combined or "places relic" in combined:
            return "deploy"
        if ("attacks" in combined or "destroyed" in combined
                or "directly" in combined or "clash" in combined
                or "overrun" in combined):
            return "combat"
        if "ability" in combined:
            return "ability"
        return "info"

    def _trigger_event_anim(self, anim_type):
        """Spawn particles and play a sound for the given event type."""
        # Sound effects
        sound_map = {
            "combat":  "combat",
            "deploy":  "deploy",
            "defend":  "defend",
            "poison":  "poison",
            "burn":    "burn",
            "heal":    "heal",
            "ability": "ability",
            "info":    "navigate",
        }
        self._sound.play(sound_map.get(anim_type, "navigate"))

        # Particles
        if anim_type == "combat":
            self._spawn_combat_particles()
            self._spawn_hit_particles()
            self._effect_anims.append({"type": "combat", "timer": 70})
        elif anim_type == "deploy":
            self._spawn_deploy_particles()
            self._effect_anims.append({"type": "deploy", "timer": 65})
        elif anim_type == "defend":
            self._spawn_shield_particles(0)
            self._effect_anims.append({"type": "defend", "timer": 60})
        elif anim_type == "poison":
            self._spawn_poison_particles()
            self._effect_anims.append({"type": "poison", "timer": 65})
        elif anim_type == "burn":
            self._spawn_burn_particles()
            self._effect_anims.append({"type": "burn", "timer": 65})
        elif anim_type == "heal":
            self._spawn_heal_particles()
            self._effect_anims.append({"type": "heal", "timer": 65})
        elif anim_type == "ability":
            self._spawn_deploy_particles()
            self._spawn_shield_particles(0)
            self._effect_anims.append({"type": "ability", "timer": 70})

    def _update_effect_anims(self):
        for a in self._effect_anims[:]:
            a["timer"] -= 1
            if a["timer"] <= 0:
                self._effect_anims.remove(a)

    def _on_combat_result(self, result):
        if result.is_direct or result.damage_to_player > 0 or result.overrun_damage > 0:
            self.shake_timer = 14
            self.shake_intensity = 5
            self.flash_timer = 10
            self.flash_color = (255, 50, 50)
            self._spawn_hit_particles()
            self._sound.play("direct_attack")
        if result.defender_destroyed or result.attacker_destroyed:
            self._spawn_combat_particles()
            self._sound.play("destroy")

    def _spawn_ambient_dust(self):
        if random.random() < 0.04:
            self.particles.append(MatchParticle(
                random.randint(0, SCREEN_WIDTH), SCREEN_HEIGHT + 5,
                sprite=random.choice(self._dust_sprites),
                life=random.randint(60, 120),
                vx=random.uniform(-0.3, 0.3), vy=random.uniform(-0.8, -0.3)
            ))

    def _spawn_deploy_particles(self):
        cx, cy = SCREEN_WIDTH // 2, PLAYER_FIELD_Y + FIELD_CARD_H // 2
        for _ in range(18):
            self.particles.append(MatchParticle(
                cx + random.randint(-30, 30), cy + random.randint(-10, 10),
                sprite=random.choice(self._spark_sprites),
                life=random.randint(20, 35),
                vx=random.uniform(-2, 2), vy=random.uniform(-3, -0.5)
            ))

    def _spawn_combat_particles(self):
        cx, cy = SCREEN_WIDTH // 2, DIVIDER_Y
        for _ in range(22):
            self.particles.append(MatchParticle(
                cx + random.randint(-60, 60), cy + random.randint(-20, 20),
                sprite=random.choice(self._hit_sprites),
                life=random.randint(20, 40),
                vx=random.uniform(-3, 3), vy=random.uniform(-4, 1)
            ))

    def _spawn_hit_particles(self):
        cx, cy = SCREEN_WIDTH // 2, OPP_FIELD_Y + FIELD_CARD_H
        for _ in range(12):
            self.particles.append(MatchParticle(
                cx + random.randint(-40, 40), cy + random.randint(-15, 15),
                sprite=random.choice(self._hit_sprites),
                life=random.randint(15, 30),
                vx=random.uniform(-2.5, 2.5), vy=random.uniform(-3, -0.5)
            ))

    def _spawn_shield_particles(self, unit_idx):
        p = self.engine.players[0]
        count = len(p.field_units)
        if count == 0:
            return
        spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2
        cx = start_x + unit_idx * spacing + FIELD_CARD_W // 2
        cy = PLAYER_FIELD_Y + FIELD_CARD_H // 2
        for _ in range(14):
            angle = random.uniform(0, 2 * math.pi)
            self.particles.append(MatchParticle(
                cx + math.cos(angle) * 20, cy + math.sin(angle) * 20,
                sprite=random.choice(self._shield_sprites),
                life=random.randint(20, 30),
                vx=math.cos(angle) * 1.5, vy=math.sin(angle) * 1.5
            ))

    def _spawn_poison_particles(self):
        for y_base in (PLAYER_FIELD_Y, OPP_FIELD_Y):
            cx = SCREEN_WIDTH // 2
            cy = y_base + FIELD_CARD_H // 2
            for _ in range(14):
                self.particles.append(MatchParticle(
                    cx + random.randint(-60, 60), cy + random.randint(-10, 20),
                    sprite=random.choice(self._poison_sprites),
                    life=random.randint(30, 55),
                    vx=random.uniform(-0.8, 0.8), vy=random.uniform(-2.5, -0.3),
                ))

    def _spawn_burn_particles(self):
        cx = SCREEN_WIDTH // 2
        for _ in range(24):
            self.particles.append(MatchParticle(
                cx + random.randint(-80, 80), DIVIDER_Y + random.randint(-30, 30),
                sprite=random.choice(self._fire_sprites),
                life=random.randint(20, 45),
                vx=random.uniform(-2.5, 2.5), vy=random.uniform(-4.5, -1.0),
            ))

    def _spawn_heal_particles(self):
        cx, cy = SCREEN_WIDTH // 2, PLAYER_FIELD_Y + FIELD_CARD_H // 2
        for _ in range(16):
            self.particles.append(MatchParticle(
                cx + random.randint(-50, 50), cy + random.randint(-20, 20),
                sprite=random.choice(self._heal_sprites),
                life=random.randint(35, 65),
                vx=random.uniform(-0.5, 0.5), vy=random.uniform(-3.0, -0.8),
            ))

    def _update_particles(self):
        for p in self.particles[:]:
            p.update()
            if p.life <= 0:
                self.particles.remove(p)

    def _draw_effect_anims(self, screen, r):
        """Draw full-screen visual overlays for active effect animations.
        Each anim lasts at least 70 frames (≥ 1 second at 60 fps)."""
        for a in self._effect_anims:
            atype = a["type"]
            t = a["timer"]
            # Compute a progress fraction 0→1 (starts at 1, fades to 0)
            # timer counts down from 70 to 0
            max_t = 70
            frac = t / max_t  # 1.0 at start, 0.0 at end

            if atype == "combat":
                # Red flash vignette at screen edges
                alpha = int(frac * 45)
                surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                edge = 80
                for i in range(0, edge, 4):
                    a_row = int(alpha * (1 - i / edge))
                    pygame.draw.rect(surf, (220, 50, 50, a_row),
                                     (0, i, SCREEN_WIDTH, 4))
                    pygame.draw.rect(surf, (220, 50, 50, a_row),
                                     (0, SCREEN_HEIGHT - i - 4, SCREEN_WIDTH, 4))
                screen.blit(surf, (0, 0))

            elif atype == "poison":
                # Purple-green tint
                alpha = int(frac * 35)
                surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                surf.fill((80, 0, 160, alpha))
                screen.blit(surf, (0, 0))
                # Floating bubble label
                lbl = r.fonts.stat.render("POISON", True, (160, 80, 255))
                lbl.set_alpha(int(frac * 230))
                screen.blit(lbl, (SCREEN_WIDTH // 2 - lbl.get_width() // 2,
                                  SCREEN_HEIGHT // 2 - 50))

            elif atype == "burn":
                # Orange-red tint + BURN label
                alpha = int(frac * 40)
                surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                surf.fill((220, 80, 0, alpha))
                screen.blit(surf, (0, 0))
                lbl = r.fonts.stat.render("BURN", True, (255, 140, 40))
                lbl.set_alpha(int(frac * 230))
                screen.blit(lbl, (SCREEN_WIDTH // 2 - lbl.get_width() // 2,
                                  SCREEN_HEIGHT // 2 - 50))

            elif atype == "heal":
                # Green tint + HEAL label
                alpha = int(frac * 35)
                surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                surf.fill((0, 180, 80, alpha))
                screen.blit(surf, (0, 0))
                lbl = r.fonts.stat.render("HEALED", True, (80, 255, 140))
                lbl.set_alpha(int(frac * 230))
                screen.blit(lbl, (SCREEN_WIDTH // 2 - lbl.get_width() // 2,
                                  SCREEN_HEIGHT // 2 - 50))

            elif atype == "deploy":
                # Golden glow at player field
                alpha = int(frac * 50)
                cy = PLAYER_FIELD_Y + FIELD_CARD_H // 2
                surf = pygame.Surface((SCREEN_WIDTH, 60), pygame.SRCALPHA)
                surf.fill((255, 200, 60, alpha))
                screen.blit(surf, (0, cy - 30))

            elif atype == "defend":
                # Blue shield shimmer
                alpha = int(frac * 45)
                cy = PLAYER_FIELD_Y + FIELD_CARD_H // 2
                surf = pygame.Surface((SCREEN_WIDTH, 50), pygame.SRCALPHA)
                surf.fill((60, 100, 255, alpha))
                screen.blit(surf, (0, cy - 25))

            elif atype == "ability":
                # Swirling cyan tint
                alpha = int(frac * 40)
                surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                surf.fill((40, 200, 220, alpha))
                screen.blit(surf, (0, 0))
                lbl = r.fonts.stat.render("ABILITY!", True, (120, 255, 255))
                lbl.set_alpha(int(frac * 230))
                screen.blit(lbl, (SCREEN_WIDTH // 2 - lbl.get_width() // 2,
                                  SCREEN_HEIGHT // 2 - 50))

    def _get_field_card_rect(self, field_units, unit_idx, y_base, sx=0, sy=0):
        count = len(field_units)
        if count == 0:
            return pygame.Rect(0, 0, 0, 0)
        spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2
        x = start_x + unit_idx * spacing + sx
        y = y_base + sy
        return pygame.Rect(x, y, FIELD_CARD_W, FIELD_CARD_H)

    # ===================================================================
    # DRAW
    # ===================================================================
    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        e = self.engine
        if not e:
            screen.fill(COLOR_BOARD_BG)
            return

        sx = random.randint(-self.shake_intensity, self.shake_intensity) if self.shake_timer > 0 else 0
        sy = random.randint(-self.shake_intensity, self.shake_intensity) if self.shake_timer > 0 else 0

        screen.fill(COLOR_BOARD_BG)
        self._draw_board_bg(screen, sx, sy)

        p0, p1 = e.players[0], e.players[1]

        self._draw_player_info(screen, r, p0, bottom=True, sx=sx, sy=sy)
        self._draw_player_info(screen, r, p1, bottom=False, sx=sx, sy=sy)

        self._draw_field_with_auras(screen, r, p1.field_units, OPP_FIELD_Y, False, sx, sy)
        self._draw_field_with_auras(screen, r, p0.field_units, PLAYER_FIELD_Y, True, sx, sy)

        self._draw_hand(screen, r, p0.hand, HAND_Y, True, sx, sy)
        self._draw_opp_hand(screen, r, len(p1.hand), OPP_HAND_Y, sx, sy)

        self._draw_phase_bar(screen, r, e.phase, sx, sy)
        self._draw_end_phase_button(screen, r, e.phase, sx, sy)

        for p in self.particles:
            p.draw(screen, sx, sy)

        # Draw full-screen effect animations (on top of board, under popup)
        self._draw_effect_anims(screen, r)

        if self.flash_timer > 0:
            flash_alpha = int((self.flash_timer / 10) * 70)
            flash_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            flash_surf.fill((*self.flash_color, flash_alpha))
            screen.blit(flash_surf, (0, 0))

        self._draw_combat_log(screen, r)

        if self.event_popup is not None:
            self._draw_event_popup(screen, r)

        if self.action_popup_unit is not None:
            self._draw_action_popup(screen, r)

        if self.preview_card is not None:
            self._draw_card_preview(screen, r)

        if e.game_over:
            self._draw_result(screen, r)
        elif self.preview_card is None and self.action_popup_unit is None:
            self._draw_controls_hint(screen, r, e.phase)

    def _make_hatch(self, w, h):
        """Pre-render a diagonal crosshatch texture on a transparent surface."""
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        step = 18
        hatch_alpha = 10
        col = (COLOR_FIELD_LINE[0], COLOR_FIELD_LINE[1], COLOR_FIELD_LINE[2], hatch_alpha)
        for off in range(-h, w + h, step):
            pygame.draw.line(surf, col, (off, 0), (off + h, h))
        return surf

    def _draw_board_bg(self, screen, sx, sy):
        draw_rect_alpha(screen, (*COLOR_BOARD_TOP, 40), (sx, sy, SCREEN_WIDTH, DIVIDER_Y))
        draw_rect_alpha(screen, (*COLOR_BOARD_BOT, 40), (sx, DIVIDER_Y + sy, SCREEN_WIDTH, SCREEN_HEIGHT - DIVIDER_Y))

        # Diagonal hatch texture (pre-cached, one blit per zone)
        screen.blit(self._board_hatch_top, (sx, sy))
        screen.blit(self._board_hatch_bot, (sx, DIVIDER_Y + sy))

        # Zone labels at very low opacity
        label_font = pygame.font.SysFont(None, 16)
        for lbl_text, lbl_y in [("OPPONENT", sy + 8), ("YOUR FIELD", DIVIDER_Y + sy + 8)]:
            lbl_surf = label_font.render(lbl_text, True, COLOR_FIELD_LINE)
            lbl_a    = pygame.Surface(lbl_surf.get_size(), pygame.SRCALPHA)
            lbl_a.blit(lbl_surf, (0, 0))
            lbl_a.set_alpha(25)
            screen.blit(lbl_a, (sx + SCREEN_WIDTH // 2 - lbl_surf.get_width() // 2, lbl_y))

        # Ornate center divider: gradient band + animated gem dots
        band_h    = 6
        band_rect = pygame.Rect(sx, DIVIDER_Y + sy - band_h // 2, SCREEN_WIDTH, band_h)
        bright    = tuple(min(255, c + 20) for c in COLOR_FIELD_LINE)
        draw_gradient_rect(screen, band_rect, bright, COLOR_FIELD_LINE)

        t = self.anim_timer / 60.0
        for i in range(9):
            gx    = sx + 20 + i * (SCREEN_WIDTH - 40) // 8
            pulse = math.sin(t * 0.8 + i * 0.7) * 0.4 + 0.6
            alpha = int(40 * pulse)
            gem_r = 3
            gs    = pygame.Surface((gem_r * 2 + 2, gem_r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(gs, (*COLOR_FIELD_LINE, alpha), (gem_r + 1, gem_r + 1), gem_r)
            screen.blit(gs, (gx - gem_r, DIVIDER_Y + sy - gem_r))

    def _draw_player_info(self, screen, r, player, bottom, sx, sy):
        lp       = player.life_points
        lp_color = COLOR_LP_GREEN if lp > 10 else (COLOR_LP_RED if lp <= 5 else COLOR_COIN_GOLD)
        panel_w, panel_h = 165, 52

        if bottom:
            panel_rect = pygame.Rect(10 + sx, SCREEN_HEIGHT - panel_h - 22 + sy, panel_w, panel_h)
        else:
            panel_rect = pygame.Rect(10 + sx, 2 + sy, panel_w, panel_h)

        # Richer panel: dark fill + warm gradient overlay + gold border
        draw_rect_alpha(screen, (0, 0, 0, 195), panel_rect, border_radius=8)
        inner_r = panel_rect.inflate(-2, -2)
        draw_gradient_rect(screen, inner_r, (42, 32, 22), (22, 16, 30))
        pygame.draw.rect(screen, (80, 65, 45), panel_rect, 1, border_radius=8)

        # Player name in warm color
        name_surf = r.fonts.stat.render(player.name, True, (235, 220, 180))
        screen.blit(name_surf, (panel_rect.x + 8, panel_rect.y + 4))
        # Thin gold separator line beneath name
        sep_y = panel_rect.y + 4 + name_surf.get_height() + 1
        sep_w = name_surf.get_width() + 20
        draw_rect_alpha(screen, (140, 115, 60, 120), (panel_rect.x + 8, sep_y, sep_w, 1))

        # LP bar
        lp_bar_w, lp_bar_h = panel_w - 16, 11
        lp_bar_x, lp_bar_y = panel_rect.x + 8, panel_rect.y + 22
        pygame.draw.rect(screen, (30, 30, 30), (lp_bar_x, lp_bar_y, lp_bar_w, lp_bar_h), border_radius=5)

        fill_w = max(0, int(lp_bar_w * (lp / 30)))
        if fill_w > 0:
            # Gradient fill: brighter top to base color bottom
            bright   = tuple(min(255, c + 50) for c in lp_color)
            bar_surf = pygame.Surface((fill_w, lp_bar_h))
            draw_gradient_rect(bar_surf, (0, 0, fill_w, lp_bar_h), bright, lp_color)
            # Pulse alpha when HP critical (≤ 9)
            if lp <= 9:
                pulse_a = int((math.sin(pygame.time.get_ticks() / 200.0) + 1) * 0.5 * 80 + 160)
                bar_surf.set_alpha(pulse_a)
            screen.blit(bar_surf, (lp_bar_x, lp_bar_y))

        lp_txt = r.fonts.tiny.render(f"{lp}/30", True, (255, 255, 255))
        screen.blit(lp_txt, (lp_bar_x + lp_bar_w // 2 - lp_txt.get_width() // 2,
                               lp_bar_y + (lp_bar_h - lp_txt.get_height()) // 2))

        gem_x, gem_y = panel_rect.x + 8, panel_rect.y + 37
        for i in range(min(player.coins, 10)):
            gx = gem_x + i * 12
            pygame.draw.circle(screen, COLOR_MANA_GEM, (gx + 5, gem_y + 5), 5)
            pygame.draw.circle(screen, (80, 160, 255), (gx + 4, gem_y + 3), 2)
        if player.coins > 10:
            more = r.fonts.tiny.render(f"+{player.coins - 10}", True, COLOR_COIN_GOLD)
            screen.blit(more, (gem_x + 10 * 12 + 5, gem_y))

        deck_txt  = r.fonts.tiny.render(f"Deck: {len(player.deck)}",    True, COLOR_TEXT_DIM)
        grave_txt = r.fonts.tiny.render(f"GY: {len(player.graveyard)}", True, COLOR_TEXT_DIM)
        if bottom:
            screen.blit(deck_txt,  (SCREEN_WIDTH - 80 + sx, SCREEN_HEIGHT - 35 + sy))
            screen.blit(grave_txt, (SCREEN_WIDTH - 80 + sx, SCREEN_HEIGHT - 20 + sy))
        else:
            screen.blit(deck_txt,  (SCREEN_WIDTH - 80 + sx, 10 + sy))
            screen.blit(grave_txt, (SCREEN_WIDTH - 80 + sx, 25 + sy))

    def _draw_field_with_auras(self, screen, r, units, y_base, is_player, sx, sy):
        count = len(units)
        if count == 0:
            if is_player and self.engine.phase == Phase.ACTIVATE:
                txt = r.fonts.tiny.render("No units on field", True, (80, 70, 55))
                screen.blit(txt, (SCREEN_WIDTH // 2 - txt.get_width() // 2, y_base + 30))
            return
        spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2

        e = self.engine
        opp = e.players[1]
        in_target_mode = (self.mode == "target" and is_player is False and e.phase == Phase.ACTIVATE and e.active_player_idx == 0)

        has_fly = False
        if in_target_mode and self.field_cursor < len(e.players[0].field_units):
            has_fly = e.players[0].field_units[self.field_cursor].has_passive(PassiveEffect.FLY)

        for i, unit in enumerate(units):
            x = start_x + i * spacing + sx
            y = y_base + sy
            card_rect = pygame.Rect(x, y, FIELD_CARD_W, FIELD_CARD_H)

            is_valid_target = False
            is_cursor_target = False
            is_selected_target = False

            if in_target_mode:
                if opp.has_defenders and not has_fly:
                    is_valid_target = unit.is_defending
                else:
                    is_valid_target = True

                if is_valid_target:
                    valid_list = [j for j in range(len(units)) if (
                        (opp.has_defenders and not has_fly and units[j].is_defending) or
                        (not opp.has_defenders or has_fly)
                    )]
                    valid_plus_direct = valid_list + [-1]
                    if self.target_cursor < len(valid_plus_direct):
                        cursor_val = valid_plus_direct[self.target_cursor]
                        is_cursor_target = (cursor_val == i)

            if self.selecting_targets and not is_player:
                is_valid_target = i in self.valid_target_indices
                is_cursor_target = (self.target_cursor < len(self.valid_target_indices) and
                                    self.valid_target_indices[self.target_cursor] == i)
                is_selected_target = i in self.selected_targets

            if is_selected_target:
                _draw_aura(screen, card_rect, COLOR_AURA_SELECTED, self.anim_timer)
            elif is_cursor_target:
                _draw_aura(screen, card_rect, COLOR_AURA_CURSOR, self.anim_timer)
            elif is_valid_target:
                _draw_aura(screen, card_rect, COLOR_AURA_VALID, self.anim_timer)

            hover = is_player and self.mode == "field" and i == self.field_cursor and e.phase == Phase.ACTIVATE
            if hover and not self.selecting_targets:
                _draw_aura(screen, card_rect, COLOR_AURA_CURSOR, self.anim_timer)

            shadow_rect = pygame.Rect(x + 3, y + 3, FIELD_CARD_W, FIELD_CARD_H)
            draw_rect_alpha(screen, (0, 0, 0, 70), shadow_rect, border_radius=4)

            bg = (50, 40, 35)
            if unit.is_defending:
                bg = (30, 50, 80)
            if unit.activated_this_turn:
                bg = (35, 35, 35)
            if hover:
                bg = (60, 55, 40)

            pygame.draw.rect(screen, bg, card_rect, border_radius=4)

            border_col = (100, 80, 60)
            if hover:
                border_col = (180, 170, 80)
            if unit.is_defending:
                border_col = (60, 120, 220)
            pygame.draw.rect(screen, border_col, card_rect, 2, border_radius=4)

            type_colors = {"UNIT": (150, 80, 80), "SUPPORT": (80, 150, 150), "RELIC": (150, 120, 50)}
            art_color = type_colors.get(unit.card_type.name, (100, 100, 100))
            art_rect = pygame.Rect(x + 4, y + 16, FIELD_CARD_W - 8, 28)
            pygame.draw.rect(screen, art_color, art_rect, border_radius=2)

            name = unit.name[:8] + ".." if len(unit.name) > 9 else unit.name
            screen.blit(r.fonts.tiny.render(name, True, (255, 255, 255)), (x + 3, y + 3))

            atk, dfe = unit.current_attack, unit.defense
            atk_x, atk_y = x + 4, y + FIELD_CARD_H - 18
            pygame.draw.polygon(screen, COLOR_ATK_RED,
                                [(atk_x, atk_y), (atk_x + 16, atk_y), (atk_x + 16, atk_y + 14), (atk_x + 8, atk_y + 18), (atk_x, atk_y + 14)])
            atk_txt = r.fonts.tiny.render(str(atk), True, (255, 255, 255))
            screen.blit(atk_txt, (atk_x + 8 - atk_txt.get_width() // 2, atk_y + 1))

            def_x, def_y = x + FIELD_CARD_W - 20, y + FIELD_CARD_H - 18
            pygame.draw.polygon(screen, COLOR_DEF_BLUE,
                                [(def_x, def_y), (def_x + 16, def_y), (def_x + 16, def_y + 14), (def_x + 8, def_y + 18), (def_x, def_y)])
            def_txt = r.fonts.tiny.render(str(dfe), True, (255, 255, 255))
            screen.blit(def_txt, (def_x + 8 - def_txt.get_width() // 2, def_y + 1))

            if unit.is_defending:
                shield_txt = r.fonts.tiny.render("DEF", True, (100, 180, 255))
                screen.blit(shield_txt, (x + FIELD_CARD_W // 2 - shield_txt.get_width() // 2, y + FIELD_CARD_H - 32))

            if unit.status_effects:
                sx2 = x + 2
                for se in unit.status_effects:
                    c = (200, 200, 50) if se.name == "PARALYZED" else ((100, 200, 50) if se.name == "POISONED" else (255, 100, 30))
                    pygame.draw.circle(screen, c, (sx2 + 4, y + 48), 3)
                    sx2 += 8

            if hover and not self.selecting_targets:
                marker = r.fonts.tiny.render("v", True, (255, 200, 60))
                screen.blit(marker, (x + FIELD_CARD_W // 2 - marker.get_width() // 2, y - 12))

            if in_target_mode and is_cursor_target:
                lbl = r.fonts.tiny.render("TARGET", True, (255, 100, 100))
                screen.blit(lbl, (x + FIELD_CARD_W // 2 - lbl.get_width() // 2, y - 14))

        if in_target_mode:
            valid_list = []
            for j in range(count):
                if opp.has_defenders and not has_fly:
                    if units[j].is_defending:
                        valid_list.append(j)
                else:
                    valid_list.append(j)
            valid_plus = valid_list + [-1]
            if self.target_cursor < len(valid_plus) and valid_plus[self.target_cursor] == -1:
                tx, ty = SCREEN_WIDTH // 2, 30
                color = (255, 80, 80)
                txt = r.fonts.small.render("DIRECT ATTACK", True, color)
                t2 = self.anim_timer / 200.0
                pulse = (math.sin(t2) + 1) * 0.5
                a = int(60 + pulse * 60)
                draw_rect_alpha(screen, (255, 50, 50, a),
                                (tx - txt.get_width() // 2 - 8 + sx, ty - 5 + sy, txt.get_width() + 16, 26),
                                border_radius=6)
                screen.blit(txt, (tx - txt.get_width() // 2 + sx, ty + sy))

    def _draw_hand(self, screen, r, hand, y_base, is_player, sx, sy):
        count = len(hand)
        if count == 0:
            return
        spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2

        for i, card in enumerate(hand):
            x = start_x + i * spacing + sx
            y = y_base + sy
            hover = is_player and i == self.hand_cursor and self.engine.phase == Phase.DEVELOP
            if hover:
                y -= 14

            shadow = pygame.Rect(x + 2, y + 2, MINI_W, MINI_H)
            draw_rect_alpha(screen, (0, 0, 0, 100), shadow, border_radius=4)

            playable = is_player and self.engine.players[0].coins >= card.cost
            bg = (45, 40, 55) if playable else (30, 30, 35)
            card_rect = pygame.Rect(x, y, MINI_W, MINI_H)
            pygame.draw.rect(screen, bg, card_rect, border_radius=5)

            border = (180, 160, 80) if hover else ((100, 90, 60) if playable else (60, 60, 65))
            pygame.draw.rect(screen, border, card_rect, 2, border_radius=5)

            cost_cx, cost_cy = x + 13, y + 13
            pygame.draw.circle(screen, (0, 0, 0), (cost_cx + 1, cost_cy + 1), 10)
            gem_col = COLOR_MANA_GEM if playable else (80, 80, 90)
            pygame.draw.circle(screen, gem_col, (cost_cx, cost_cy), 10)
            pygame.draw.circle(screen, (120, 180, 255) if playable else (100, 100, 110), (cost_cx - 2, cost_cy - 2), 5)
            cost_surf = r.fonts.stat.render(str(card.cost), True, (255, 255, 255))
            screen.blit(cost_surf, (cost_cx - cost_surf.get_width() // 2, cost_cy - cost_surf.get_height() // 2))

            name = card.name[:9] + ".." if len(card.name) > 10 else card.name
            screen.blit(r.fonts.tiny.render(name, True, (220, 220, 220)), (x + 22, y + 5))

            type_colors = {"UNIT": (150, 80, 80), "SUPPORT": (80, 150, 150), "RELIC": (150, 120, 50)}
            art_color = type_colors.get(card.card_type.name, (80, 80, 80))
            pygame.draw.rect(screen, art_color, (x + 4, y + 22, MINI_W - 8, 30), border_radius=2)

            type_txt = r.fonts.tiny.render(card.card_type.name, True, (200, 200, 200))
            screen.blit(type_txt, (x + MINI_W // 2 - type_txt.get_width() // 2, y + 54))

            if card.card_type.name == "UNIT":
                atk_txt = r.fonts.tiny.render(f"{card.base_attack}", True, COLOR_ATK_RED)
                def_txt = r.fonts.tiny.render(f"{card.base_defense}", True, COLOR_DEF_BLUE)
                slash = r.fonts.tiny.render("/", True, COLOR_TEXT_DIM)
                screen.blit(atk_txt, (x + 6, y + MINI_H - 16))
                screen.blit(slash, (x + 6 + atk_txt.get_width(), y + MINI_H - 16))
                screen.blit(def_txt, (x + 8 + atk_txt.get_width() + slash.get_width(), y + MINI_H - 16))

            if hover and is_player:
                self._draw_hand_tooltip(screen, r, card, x, y)

    def _draw_hand_tooltip(self, screen, r, card, cx, cy):
        tip_w, tip_h = 210, 65
        tip_x = max(5, min(cx - tip_w // 2 + MINI_W // 2, SCREEN_WIDTH - tip_w - 5))
        tip_y = cy - tip_h - 6
        draw_rect_alpha(screen, (0, 0, 0, 230), (tip_x, tip_y, tip_w, tip_h), border_radius=6)
        pygame.draw.rect(screen, (100, 90, 60), (tip_x, tip_y, tip_w, tip_h), 1, border_radius=6)

        screen.blit(r.fonts.small.render(card.name, True, COLOR_TEXT), (tip_x + 5, tip_y + 3))

        desc = ""
        if hasattr(card, "passives") and card.passives:
            desc += ", ".join(p.name.replace("_", " ").title() for p in card.passives)
        if hasattr(card, "effects") and card.effects:
            for ef in card.effects[:2]:
                if hasattr(ef, "description") and ef.description:
                    desc += (" | " if desc else "") + ef.description
        if desc:
            screen.blit(r.fonts.tiny.render(desc[:55], True, COLOR_TEXT_DIM), (tip_x + 5, tip_y + 22))

        stat_line = f"Cost: {card.cost}"
        if card.card_type.name == "UNIT":
            stat_line += f"  ATK: {card.base_attack}  DEF: {card.base_defense}"
        screen.blit(r.fonts.tiny.render(stat_line, True, COLOR_COIN_GOLD), (tip_x + 5, tip_y + 38))
        screen.blit(r.fonts.tiny.render("Enter: View Card", True, (120, 110, 80)), (tip_x + 5, tip_y + 50))

    def _draw_opp_hand(self, screen, r, count, y_base, sx, sy):
        if count == 0:
            return
        spacing = min(35, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2
        for i in range(count):
            x, y = start_x + i * spacing + sx, y_base + sy
            card_rect = pygame.Rect(x, y, 30, 40)
            pygame.draw.rect(screen, (60, 45, 35), card_rect, border_radius=3)
            pygame.draw.rect(screen, (90, 70, 50), card_rect, 1, border_radius=3)
            pygame.draw.rect(screen, (80, 60, 45), (x + 4, y + 4, 22, 32), border_radius=2)
            pygame.draw.circle(screen, (120, 90, 50), (x + 15, y + 20), 6)
            pygame.draw.circle(screen, (160, 130, 70), (x + 14, y + 19), 3)

    def _draw_phase_bar(self, screen, r, phase, sx, sy):
        bar_w, bar_h = 260, 24
        bar_x = (SCREEN_WIDTH - bar_w) // 2 + sx
        bar_y = DIVIDER_Y - bar_h // 2 + sy

        draw_rect_alpha(screen, (0, 0, 0, 200), (bar_x, bar_y, bar_w, bar_h), border_radius=12)
        pygame.draw.rect(screen, COLOR_FIELD_LINE, (bar_x, bar_y, bar_w, bar_h), 1, border_radius=12)

        phases = [Phase.COLLECT, Phase.DEVELOP, Phase.ACTIVATE, Phase.END]
        seg_w = bar_w // len(phases)
        for i, ph in enumerate(phases):
            px = bar_x + i * seg_w
            is_active = (ph == phase)
            color = COLOR_PHASE_ACTIVE if is_active else COLOR_PHASE_DIM
            name = PHASE_NAMES.get(ph, "?")
            txt = r.fonts.tiny.render(name, True, color)
            screen.blit(txt, (px + seg_w // 2 - txt.get_width() // 2, bar_y + 5))
            if is_active:
                pygame.draw.rect(screen, COLOR_PHASE_ACTIVE, (px + 5, bar_y + bar_h - 3, seg_w - 10, 2))

    def _draw_end_phase_button(self, screen, r, phase, sx, sy):
        if phase not in (Phase.DEVELOP, Phase.ACTIVATE):
            return
        if self.engine.active_player_idx != 0:
            return

        label = "End Deploy >" if phase == Phase.DEVELOP else "End Turn >"
        btn_w, btn_h = 100, 28
        btn_x = SCREEN_WIDTH - btn_w - 16 + sx
        btn_y = DIVIDER_Y - btn_h // 2 + sy

        self.end_phase_btn_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)

        t = self.anim_timer / 300.0
        pulse = (math.sin(t * 2) + 1) * 0.5
        glow_a = int(15 + pulse * 20)
        draw_rect_alpha(screen, (56, 189, 248, glow_a),
                        (btn_x - 3, btn_y - 3, btn_w + 6, btn_h + 6), border_radius=16)
        draw_rect_alpha(screen, (30, 60, 80, 220), (btn_x, btn_y, btn_w, btn_h), border_radius=14)
        pygame.draw.rect(screen, COLOR_PHASE_ACTIVE, (btn_x, btn_y, btn_w, btn_h), 1, border_radius=14)

        txt = r.fonts.tiny.render(label, True, (200, 230, 255))
        screen.blit(txt, (btn_x + btn_w // 2 - txt.get_width() // 2, btn_y + 7))
        key_txt = r.fonts.tiny.render("[Space]", True, (100, 150, 180))
        screen.blit(key_txt, (btn_x + btn_w // 2 - key_txt.get_width() // 2, btn_y + btn_h + 2))

    def _draw_event_popup(self, screen, r):
        popup = self.event_popup
        if not popup:
            return
        lines  = popup["lines"]
        anim   = popup["anim"]
        accent = EVENT_ANIM_COLORS.get(anim, (140, 130, 110))
        label  = EVENT_ANIM_LABELS.get(anim, "EVENT")

        shown   = lines[-8:]   # cap at 8 lines
        line_h  = 20
        box_w   = SCREEN_WIDTH - 80
        box_h   = max(88, len(shown) * line_h + 58)
        box_x   = (SCREEN_WIDTH - box_w) // 2
        box_y   = SCREEN_HEIGHT // 2 - box_h // 2 - 20

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 110))
        screen.blit(overlay, (0, 0))

        draw_rect_alpha(screen, (15, 10, 8, 238), (box_x, box_y, box_w, box_h), border_radius=10)
        pygame.draw.rect(screen, accent, (box_x, box_y, box_w, box_h), 2, border_radius=10)

        # Coloured title bar
        draw_rect_alpha(screen, (*accent, 55), (box_x + 2, box_y + 2, box_w - 4, 22), border_radius=8)
        hdr = r.fonts.stat.render(label, True, accent)
        screen.blit(hdr, (box_x + 12, box_y + 4))

        # Message lines
        for i, msg in enumerate(shown):
            col = (235, 215, 178) if i == len(shown) - 1 else (175, 160, 135)
            txt = r.fonts.small.render(msg[:56], True, col)
            screen.blit(txt, (box_x + 16, box_y + 28 + i * line_h))

        # Show "continue" hint only after the minimum display time
        if self.popup_min_timer > 0:
            # Show a countdown bar instead
            bar_w = int((1.0 - self.popup_min_timer / 60) * (box_w - 28))
            bar_rect = pygame.Rect(box_x + 14, box_y + box_h - 10, bar_w, 4)
            pygame.draw.rect(screen, (*accent, 180), bar_rect, border_radius=2)
            wait_txt = r.fonts.tiny.render("...", True, (100, 90, 70))
            screen.blit(wait_txt, (box_x + box_w - 28, box_y + box_h - 18))
        else:
            t   = pygame.time.get_ticks() / 400.0
            hint_alpha = int((math.sin(t) * 0.35 + 0.65) * 210)
            hint = r.fonts.tiny.render("[A] Continue", True, (160, 145, 115))
            hint_s = hint.copy()
            hint_s.set_alpha(hint_alpha)
            screen.blit(hint_s, (box_x + box_w - hint.get_width() - 14, box_y + box_h - 18))

    def _draw_combat_log(self, screen, r):
        if not self.engine.combat_log:
            return
        log_x, log_y = SCREEN_WIDTH - 220, DIVIDER_Y + 20
        draw_rect_alpha(screen, (0, 0, 0, 140), (log_x - 5, log_y - 2, 220, 95), border_radius=4)
        visible = self.engine.combat_log[-6:]
        for i, msg in enumerate(visible):
            txt = r.fonts.tiny.render(msg[:38], True, COLOR_TEXT_DIM)
            screen.blit(txt, (log_x, log_y + i * 14))

    def _draw_card_preview(self, screen, r):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        screen.blit(overlay, (0, 0))

        card = self.preview_card
        cw, ch = CARD_WIDTH * 2, CARD_HEIGHT * 2
        cx = SCREEN_WIDTH // 2 - cw // 2
        cy = SCREEN_HEIGHT // 2 - ch // 2 - 20
        r.draw_card(card, cx, cy, w=cw, h=ch, show_rarity=True)

        p = self.engine.players[0]
        can_play = p.coins >= card.cost

        btn_y = cy + ch + 16
        btn_w, btn_h = 140, 34
        btn_gap = 20

        play_x = SCREEN_WIDTH // 2 - btn_w - btn_gap // 2
        close_x = SCREEN_WIDTH // 2 + btn_gap // 2

        if can_play:
            draw_rect_alpha(screen, (30, 80, 40, 220), (play_x, btn_y, btn_w, btn_h), border_radius=8)
            pygame.draw.rect(screen, (80, 200, 80), (play_x, btn_y, btn_w, btn_h), 2, border_radius=8)
            play_txt = r.fonts.stat.render("Play [A]", True, (120, 255, 120))
        else:
            draw_rect_alpha(screen, (40, 30, 30, 180), (play_x, btn_y, btn_w, btn_h), border_radius=8)
            pygame.draw.rect(screen, (100, 60, 60), (play_x, btn_y, btn_w, btn_h), 1, border_radius=8)
            play_txt = r.fonts.stat.render("Not enough", True, (150, 80, 80))
        screen.blit(play_txt, (play_x + btn_w // 2 - play_txt.get_width() // 2, btn_y + 7))

        draw_rect_alpha(screen, (40, 30, 25, 220), (close_x, btn_y, btn_w, btn_h), border_radius=8)
        pygame.draw.rect(screen, (140, 110, 60), (close_x, btn_y, btn_w, btn_h), 2, border_radius=8)
        close_txt = r.fonts.stat.render("Close [B]", True, (200, 180, 120))
        screen.blit(close_txt, (close_x + btn_w // 2 - close_txt.get_width() // 2, btn_y + 7))

        cost_info = r.fonts.small.render(f"Cost: {card.cost}  |  Your coins: {p.coins}", True, COLOR_COIN_GOLD)
        screen.blit(cost_info, (SCREEN_WIDTH // 2 - cost_info.get_width() // 2, btn_y + btn_h + 12))

    def _draw_action_popup(self, screen, r):
        unit = self.action_popup_unit
        opts = self.action_popup_options
        if not unit or not opts:
            return

        p = self.engine.players[0]
        idx = self.action_popup_idx
        count = len(p.field_units)
        spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2
        anchor_x = start_x + idx * spacing + FIELD_CARD_W // 2
        anchor_y = PLAYER_FIELD_Y - 10

        popup_w = 110
        popup_h = len(opts) * 32 + 16
        popup_x = max(8, min(anchor_x - popup_w // 2, SCREEN_WIDTH - popup_w - 8))
        popup_y = anchor_y - popup_h

        shadow_rect = pygame.Rect(popup_x + 3, popup_y + 3, popup_w, popup_h)
        draw_rect_alpha(screen, (0, 0, 0, 100), shadow_rect, border_radius=8)
        draw_rect_alpha(screen, COLOR_POPUP_BG, (popup_x, popup_y, popup_w, popup_h), border_radius=8)
        pygame.draw.rect(screen, COLOR_POPUP_BORDER, (popup_x, popup_y, popup_w, popup_h), 2, border_radius=8)

        header = r.fonts.tiny.render(unit.name[:14], True, COLOR_TEXT)
        screen.blit(header, (popup_x + popup_w // 2 - header.get_width() // 2, popup_y + 3))

        ACTION_ICONS = {
            "Attack": (COLOR_ATK_RED, "A"),
            "Defend": (COLOR_DEF_BLUE, "D"),
            "Ability": ((180, 140, 50), "S"),
            "Cancel": ((120, 100, 80), "X"),
        }

        t = self.anim_timer / 300.0
        for i, opt in enumerate(opts):
            oy = popup_y + 16 + i * 32
            is_sel = (i == self.action_popup_cursor)

            btn_rect = pygame.Rect(popup_x + 6, oy, popup_w - 12, 28)
            if is_sel:
                pulse = (math.sin(t * 2.5) + 1) * 0.5
                glow_a = int(10 + pulse * 15)
                draw_rect_alpha(screen, (255, 200, 60, glow_a),
                                (btn_rect.x - 2, btn_rect.y - 2, btn_rect.w + 4, btn_rect.h + 4), border_radius=8)
                draw_rect_alpha(screen, (50, 42, 32, 200), btn_rect, border_radius=6)
                pygame.draw.rect(screen, (200, 170, 80), btn_rect, 1, border_radius=6)
            else:
                draw_rect_alpha(screen, (30, 26, 20, 140), btn_rect, border_radius=6)

            icon_col, icon_txt = ACTION_ICONS.get(opt, ((120, 100, 80), "?"))
            ic_x, ic_y = btn_rect.x + 14, btn_rect.centery
            pygame.draw.circle(screen, icon_col, (ic_x, ic_y), 8)
            pygame.draw.circle(screen, (0, 0, 0), (ic_x, ic_y), 8, 1)
            it = r.fonts.tiny.render(icon_txt[:1], True, (255, 255, 255))
            screen.blit(it, (ic_x - it.get_width() // 2, ic_y - it.get_height() // 2))

            color = (255, 220, 120) if is_sel else (180, 170, 150)
            txt = r.fonts.small.render(opt, True, color)
            screen.blit(txt, (ic_x + 16, oy + 5))

            if is_sel:
                ax = btn_rect.x + 2
                ay = btn_rect.centery
                pygame.draw.polygon(screen, (200, 170, 80), [(ax, ay - 3), (ax + 4, ay), (ax, ay + 3)])

        tri_x = anchor_x
        tri_y = popup_y + popup_h
        pygame.draw.polygon(screen, COLOR_POPUP_BORDER,
                            [(tri_x - 6, tri_y), (tri_x + 6, tri_y), (tri_x, tri_y + 6)])

    def _draw_result(self, screen, r):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        screen.blit(overlay, (0, 0))

        is_win = self.engine.winner == 0
        msg = "VICTORY" if is_win else "DEFEAT"
        color = (80, 255, 80) if is_win else (255, 80, 80)

        t = self.anim_timer / 300.0
        scale = 1.0 + math.sin(t) * 0.05
        title = r.fonts.large_title.render(msg, True, color)
        sw, sh = int(title.get_width() * scale), int(title.get_height() * scale)
        scaled = pygame.transform.smoothscale(title, (sw, sh))
        screen.blit(scaled, (SCREEN_WIDTH // 2 - sw // 2, SCREEN_HEIGHT // 2 - sh // 2 - 30))

        hint = r.fonts.small.render("Press A to continue", True, COLOR_TEXT_DIM)
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT // 2 + 40))

    def _draw_controls_hint(self, screen, r, phase):
        if phase == Phase.DEVELOP:
            txt = "D-Pad: Browse | A: View Card | Space/Start: End Deploy"
        elif phase == Phase.ACTIVATE:
            if self.mode == "target":
                txt = "D-Pad: Target | A: Confirm | B: Cancel"
            elif self.selecting_targets:
                txt = "D-Pad: Move | A: Select/Deselect | B: Undo | Start: Confirm"
            else:
                txt = "D-Pad: Unit | A: Actions | Space/Start: End Turn"
        else:
            txt = ""
        if txt:
            surf = r.fonts.tiny.render(txt, True, COLOR_TEXT_DIM)
            bg_w = surf.get_width() + 16
            draw_rect_alpha(screen, (0, 0, 0, 100),
                            (SCREEN_WIDTH // 2 - bg_w // 2, SCREEN_HEIGHT - 16, bg_w, 14), border_radius=4)
            screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, SCREEN_HEIGHT - 14))
