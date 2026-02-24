import pygame
import math
import random
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from systems.match_engine import MatchEngine
from systems.match_ai import MatchAI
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
COLOR_BTN_HOVER = (60, 50, 35)
COLOR_BTN_NORMAL = (35, 28, 22)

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


# ---------------------------------------------------------------------------
# Pixel-art particle sprites (generated once, cached as Surfaces)
# ---------------------------------------------------------------------------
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

        self.end_phase_btn_rect = pygame.Rect(0, 0, 0, 0)
        self.end_phase_hover = False

        self._dust_sprites = [_make_pixel_dust(random.choice([4, 5, 6])) for _ in range(6)]
        self._spark_sprites = [_make_pixel_spark() for _ in range(4)]
        self._shield_sprites = [_make_pixel_shield(random.choice([6, 8, 10])) for _ in range(4)]
        self._hit_sprites = [_make_pixel_hit(random.choice([5, 7, 9])) for _ in range(4)]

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

    # ===================================================================
    # UPDATE
    # ===================================================================
    def update(self, inp):
        g = self.game
        e = self.engine
        if not e:
            return

        self.anim_timer += 1
        self._update_particles()
        self._spawn_ambient_dust()

        if self.shake_timer > 0:
            self.shake_timer -= 1
        if self.flash_timer > 0:
            self.flash_timer -= 1

        if e.game_over:
            self.result_timer += 1
            if inp["interact"] or inp["cancel"]:
                if self.result_timer > 30:
                    if e.winner == 0:
                        g.dialogue_lines = [f"You defeated {self.opp_name}!"]
                    else:
                        g.dialogue_lines = [f"{self.opp_name} defeated you..."]
                    g.state = STATE_OVERWORLD
                    if self.is_npc_duel:
                        g.current_interacting_npc = None
            return

        if e.active_player_idx == 1:
            self.ai.take_turn()
            self._spawn_combat_particles()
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

    # --- DEVELOP PHASE ---
    def _handle_develop(self, inp, p):
        e = self.engine
        hand = p.hand

        if inp["start"] or inp["cancel"]:
            e.end_develop()
            self.mode = "hand"
            return

        if not hand:
            e.end_develop()
            self.mode = "hand"
            return

        if inp["dx"] != 0:
            self.hand_cursor += inp["dx"]
            self.hand_cursor = max(0, min(len(hand) - 1, self.hand_cursor))

        if inp["interact"]:
            if self.hand_cursor < len(hand):
                self.preview_card = hand[self.hand_cursor]
                self.preview_card_idx = self.hand_cursor

    # --- CARD PREVIEW POPUP ---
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
                e.play_card(idx)
                self._spawn_deploy_particles()
                if self.hand_cursor >= len(p.hand):
                    self.hand_cursor = max(0, len(p.hand) - 1)
            self.preview_card = None
            self.preview_card_idx = -1

    # --- ACTIVATE PHASE ---
    def _handle_activate(self, inp, p, opp):
        e = self.engine

        if inp["start"] or inp["cancel"]:
            if self.mode == "target":
                self.mode = "field"
                return
            e.end_activate()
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

            if inp["interact"]:
                if self.field_cursor < len(units):
                    unit = units[self.field_cursor]
                    self._open_action_popup(unit, self.field_cursor)

        elif self.mode == "target":
            targets = list(opp.field_units) + ["direct"]
            if opp.has_defenders:
                valid = [u for u in opp.field_units if u.is_defending]
                fly_bypass = (self.field_cursor < len(p.field_units) and
                              p.field_units[self.field_cursor].has_passive(PassiveEffect.FLY))
                if fly_bypass:
                    targets = list(opp.field_units) + ["direct"]
                else:
                    targets = valid + ["direct"]

            if inp["dx"] != 0:
                self.target_cursor += inp["dx"]
                self.target_cursor = max(0, min(len(targets) - 1, self.target_cursor))

            if inp["interact"]:
                target = targets[self.target_cursor] if self.target_cursor < len(targets) else "direct"
                if target == "direct":
                    result = e.declare_attack(self.field_cursor, None)
                else:
                    t_idx = opp.field_units.index(target)
                    result = e.declare_attack(self.field_cursor, t_idx)
                if result:
                    self._on_combat_result(result)
                self.mode = "field"
                self.field_cursor = min(self.field_cursor, max(0, len(p.field_units) - 1))

    # --- UNIT ACTION POPUP ---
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
        p = e.players[0]
        opts = self.action_popup_options

        if inp["cancel"]:
            self._close_action_popup()
            return

        if inp["dy"] != 0:
            self.action_popup_cursor += inp["dy"]
            self.action_popup_cursor = max(0, min(len(opts) - 1, self.action_popup_cursor))

        if inp["interact"]:
            choice = opts[self.action_popup_cursor]
            idx = self.action_popup_idx

            if choice == "Attack":
                self._close_action_popup()
                self.mode = "target"
                self.target_cursor = 0
            elif choice == "Defend":
                e.declare_defend(idx)
                self._spawn_shield_particles(idx)
                self._close_action_popup()
            elif choice == "Ability":
                e.use_ability(idx)
                self._spawn_deploy_particles()
                self._close_action_popup()
            else:
                self._close_action_popup()

    def _close_action_popup(self):
        self.action_popup_unit = None
        self.action_popup_idx = -1
        self.action_popup_options = []
        self.action_popup_cursor = 0

    # ===================================================================
    # COMBAT EFFECTS
    # ===================================================================
    def _on_combat_result(self, result):
        if result.is_direct or result.damage_to_player > 0 or result.overrun_damage > 0:
            self.shake_timer = 14
            self.shake_intensity = 5
            self.flash_timer = 10
            self.flash_color = (255, 50, 50)
            self._spawn_hit_particles()
        if result.defender_destroyed or result.attacker_destroyed:
            self._spawn_combat_particles()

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

    def _update_particles(self):
        for p in self.particles[:]:
            p.update()
            if p.life <= 0:
                self.particles.remove(p)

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

        self._draw_field(screen, r, p1.field_units, OPP_FIELD_Y, False, sx, sy)
        self._draw_field(screen, r, p0.field_units, PLAYER_FIELD_Y, True, sx, sy)

        self._draw_hand(screen, r, p0.hand, HAND_Y, True, sx, sy)
        self._draw_opp_hand(screen, r, len(p1.hand), OPP_HAND_Y, sx, sy)

        self._draw_phase_bar(screen, r, e.phase, sx, sy)
        self._draw_end_phase_button(screen, r, e.phase, sx, sy)

        if self.mode == "target" and e.phase == Phase.ACTIVATE:
            self._draw_target_arrows(screen, r, p1, p0, sx, sy)

        for p in self.particles:
            p.draw(screen, sx, sy)

        if self.flash_timer > 0:
            flash_alpha = int((self.flash_timer / 10) * 70)
            flash_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            flash_surf.fill((*self.flash_color, flash_alpha))
            screen.blit(flash_surf, (0, 0))

        self._draw_combat_log(screen, r)

        if self.action_popup_unit is not None:
            self._draw_action_popup(screen, r)

        if self.preview_card is not None:
            self._draw_card_preview(screen, r)

        if e.game_over:
            self._draw_result(screen, r)
        elif self.preview_card is None and self.action_popup_unit is None:
            self._draw_controls_hint(screen, r, e.phase)

    # --- BOARD BACKGROUND ---
    def _draw_board_bg(self, screen, sx, sy):
        draw_rect_alpha(screen, (*COLOR_BOARD_TOP, 40), (sx, sy, SCREEN_WIDTH, DIVIDER_Y))
        draw_rect_alpha(screen, (*COLOR_BOARD_BOT, 40), (sx, DIVIDER_Y + sy, SCREEN_WIDTH, SCREEN_HEIGHT - DIVIDER_Y))
        pygame.draw.line(screen, COLOR_FIELD_LINE,
                         (20 + sx, DIVIDER_Y + sy), (SCREEN_WIDTH - 20 + sx, DIVIDER_Y + sy), 2)

        t = self.anim_timer / 60.0
        for i in range(7):
            x = 40 + i * (SCREEN_WIDTH - 80) // 6
            pulse = math.sin(t * 0.8 + i * 0.9) * 0.3 + 0.7
            alpha = int(25 * pulse)
            s = pygame.Surface((4, 4), pygame.SRCALPHA)
            pygame.draw.circle(s, (*COLOR_FIELD_LINE, alpha), (2, 2), 2)
            screen.blit(s, (x + sx, DIVIDER_Y - 2 + sy))

    # --- PLAYER INFO ---
    def _draw_player_info(self, screen, r, player, bottom, sx, sy):
        lp = player.life_points
        lp_color = COLOR_LP_GREEN if lp > 10 else (COLOR_LP_RED if lp <= 5 else COLOR_COIN_GOLD)
        panel_w, panel_h = 160, 50

        if bottom:
            panel_rect = pygame.Rect(10 + sx, SCREEN_HEIGHT - panel_h - 22 + sy, panel_w, panel_h)
        else:
            panel_rect = pygame.Rect(10 + sx, 2 + sy, panel_w, panel_h)

        draw_rect_alpha(screen, (0, 0, 0, 180), panel_rect, border_radius=8)
        pygame.draw.rect(screen, (60, 50, 40), panel_rect, 1, border_radius=8)

        name_surf = r.fonts.stat.render(player.name, True, COLOR_TEXT)
        screen.blit(name_surf, (panel_rect.x + 8, panel_rect.y + 4))

        lp_bar_w, lp_bar_h = panel_w - 16, 10
        lp_bar_x, lp_bar_y = panel_rect.x + 8, panel_rect.y + 22
        pygame.draw.rect(screen, (40, 40, 40), (lp_bar_x, lp_bar_y, lp_bar_w, lp_bar_h), border_radius=4)
        fill_w = max(0, int(lp_bar_w * (lp / 30)))
        if fill_w > 0:
            pygame.draw.rect(screen, lp_color, (lp_bar_x, lp_bar_y, fill_w, lp_bar_h), border_radius=4)
        lp_txt = r.fonts.tiny.render(f"{lp}/30", True, (255, 255, 255))
        screen.blit(lp_txt, (lp_bar_x + lp_bar_w // 2 - lp_txt.get_width() // 2, lp_bar_y - 1))

        gem_x, gem_y = panel_rect.x + 8, panel_rect.y + 35
        for i in range(min(player.coins, 10)):
            gx = gem_x + i * 12
            pygame.draw.circle(screen, COLOR_MANA_GEM, (gx + 5, gem_y + 5), 5)
            pygame.draw.circle(screen, (80, 160, 255), (gx + 4, gem_y + 3), 2)
        if player.coins > 10:
            more = r.fonts.tiny.render(f"+{player.coins - 10}", True, COLOR_COIN_GOLD)
            screen.blit(more, (gem_x + 10 * 12 + 5, gem_y))

        deck_txt = r.fonts.tiny.render(f"Deck: {len(player.deck)}", True, COLOR_TEXT_DIM)
        grave_txt = r.fonts.tiny.render(f"GY: {len(player.graveyard)}", True, COLOR_TEXT_DIM)
        if bottom:
            screen.blit(deck_txt, (SCREEN_WIDTH - 80 + sx, SCREEN_HEIGHT - 35 + sy))
            screen.blit(grave_txt, (SCREEN_WIDTH - 80 + sx, SCREEN_HEIGHT - 20 + sy))
        else:
            screen.blit(deck_txt, (SCREEN_WIDTH - 80 + sx, 10 + sy))
            screen.blit(grave_txt, (SCREEN_WIDTH - 80 + sx, 25 + sy))

    # --- FIELD CARDS ---
    def _draw_field(self, screen, r, units, y_base, is_player, sx, sy):
        count = len(units)
        if count == 0:
            if is_player and self.engine.phase == Phase.ACTIVATE:
                txt = r.fonts.tiny.render("No units on field", True, (80, 70, 55))
                screen.blit(txt, (SCREEN_WIDTH // 2 - txt.get_width() // 2, y_base + 30))
            return
        spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2

        for i, unit in enumerate(units):
            x = start_x + i * spacing + sx
            y = y_base + sy
            hover = is_player and self.mode == "field" and i == self.field_cursor and self.engine.phase == Phase.ACTIVATE

            shadow_rect = pygame.Rect(x + 3, y + 3, FIELD_CARD_W, FIELD_CARD_H)
            draw_rect_alpha(screen, (0, 0, 0, 70), shadow_rect, border_radius=4)

            bg = (50, 40, 35)
            if unit.is_defending:
                bg = (30, 50, 80)
            if unit.activated_this_turn:
                bg = (35, 35, 35)
            if hover:
                bg = (60, 55, 40)

            card_rect = pygame.Rect(x, y, FIELD_CARD_W, FIELD_CARD_H)
            pygame.draw.rect(screen, bg, card_rect, border_radius=4)

            border_col = (100, 80, 60)
            if hover:
                t2 = self.anim_timer / 300.0
                pulse = (math.sin(t2) + 1) * 0.5
                border_col = (int(180 + pulse * 75), int(160 + pulse * 60), int(50 + pulse * 50))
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
                                [(def_x, def_y), (def_x + 16, def_y), (def_x + 16, def_y + 14), (def_x + 8, def_y + 18), (def_x, def_y + 14)])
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

            if hover:
                marker = r.fonts.tiny.render("v", True, (255, 200, 60))
                screen.blit(marker, (x + FIELD_CARD_W // 2 - marker.get_width() // 2, y - 12))

    # --- HAND ---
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

        hint = r.fonts.tiny.render("Enter: View Card", True, (120, 110, 80))
        screen.blit(hint, (tip_x + 5, tip_y + 50))

    # --- OPPONENT HAND ---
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

    # --- PHASE BAR ---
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

    # --- END PHASE BUTTON ---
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

    # --- TARGET ARROWS ---
    def _draw_target_arrows(self, screen, r, opp, player, sx, sy):
        units = opp.field_units
        fly_bypass = (self.field_cursor < len(player.field_units) and
                      player.field_units[self.field_cursor].has_passive(PassiveEffect.FLY))
        if opp.has_defenders and not fly_bypass:
            targets = [u for u in units if u.is_defending]
        else:
            targets = list(units)
        targets_plus = targets + ["direct"]

        spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(len(units), 1)) if units else 70
        total_w = len(units) * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2

        for i, t in enumerate(targets_plus):
            if t == "direct":
                tx, ty = SCREEN_WIDTH // 2, 30
                is_sel = (i == self.target_cursor)
                color = (255, 80, 80) if is_sel else (150, 80, 80)
                txt = r.fonts.small.render("DIRECT ATTACK", True, color)
                if is_sel:
                    t2 = self.anim_timer / 200.0
                    pulse = (math.sin(t2) + 1) * 0.5
                    a = int(60 + pulse * 60)
                    draw_rect_alpha(screen, (255, 50, 50, a),
                                    (tx - txt.get_width() // 2 - 8 + sx, ty - 5 + sy, txt.get_width() + 16, 26),
                                    border_radius=6)
                screen.blit(txt, (tx - txt.get_width() // 2 + sx, ty + sy))
            else:
                unit_idx = units.index(t)
                ux = start_x + unit_idx * spacing + sx
                uy = OPP_FIELD_Y + sy
                is_sel = (i == self.target_cursor)
                if is_sel:
                    t2 = self.anim_timer / 200.0
                    pulse = (math.sin(t2) + 1) * 0.5
                    a = int(80 + pulse * 80)
                    draw_rect_alpha(screen, (255, 50, 50, a),
                                    (ux - 3, uy - 3, FIELD_CARD_W + 6, FIELD_CARD_H + 6), border_radius=6)
                    screen.blit(r.fonts.tiny.render("TARGET", True, (255, 100, 100)),
                                (ux + FIELD_CARD_W // 2 - 15, uy - 14))

    # --- COMBAT LOG ---
    def _draw_combat_log(self, screen, r):
        if not self.engine.combat_log:
            return
        log_x, log_y = SCREEN_WIDTH - 220, DIVIDER_Y + 20
        draw_rect_alpha(screen, (0, 0, 0, 140), (log_x - 5, log_y - 2, 220, 95), border_radius=4)
        visible = self.engine.combat_log[-6:]
        for i, msg in enumerate(visible):
            txt = r.fonts.tiny.render(msg[:38], True, COLOR_TEXT_DIM)
            screen.blit(txt, (log_x, log_y + i * 14))

    # --- CARD PREVIEW POPUP ---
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
            play_txt = r.fonts.stat.render("Play [Enter]", True, (120, 255, 120))
        else:
            draw_rect_alpha(screen, (40, 30, 30, 180), (play_x, btn_y, btn_w, btn_h), border_radius=8)
            pygame.draw.rect(screen, (100, 60, 60), (play_x, btn_y, btn_w, btn_h), 1, border_radius=8)
            play_txt = r.fonts.stat.render("Not enough", True, (150, 80, 80))
        screen.blit(play_txt, (play_x + btn_w // 2 - play_txt.get_width() // 2, btn_y + 7))

        draw_rect_alpha(screen, (40, 30, 25, 220), (close_x, btn_y, btn_w, btn_h), border_radius=8)
        pygame.draw.rect(screen, (140, 110, 60), (close_x, btn_y, btn_w, btn_h), 2, border_radius=8)
        close_txt = r.fonts.stat.render("Close [Esc]", True, (200, 180, 120))
        screen.blit(close_txt, (close_x + btn_w // 2 - close_txt.get_width() // 2, btn_y + 7))

        cost_info = r.fonts.small.render(f"Cost: {card.cost}  |  Your coins: {p.coins}", True, COLOR_COIN_GOLD)
        screen.blit(cost_info, (SCREEN_WIDTH // 2 - cost_info.get_width() // 2, btn_y + btn_h + 12))

    # --- UNIT ACTION POPUP ---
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
            "Attack": (COLOR_ATK_RED, "ATK"),
            "Defend": (COLOR_DEF_BLUE, "DEF"),
            "Ability": ((180, 140, 50), "ABL"),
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

    # --- RESULT ---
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

        hint = r.fonts.small.render("Press Enter to continue", True, COLOR_TEXT_DIM)
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT // 2 + 40))

    # --- CONTROLS HINT ---
    def _draw_controls_hint(self, screen, r, phase):
        if phase == Phase.DEVELOP:
            txt = "Arrows: Browse Hand | Enter: View Card | Space: End Deploy"
        elif phase == Phase.ACTIVATE:
            if self.mode == "target":
                txt = "Arrows: Select Target | Enter: Confirm | Esc: Cancel"
            else:
                txt = "Arrows: Select Unit | Enter: Actions | Space: End Turn"
        else:
            txt = ""
        if txt:
            surf = r.fonts.tiny.render(txt, True, COLOR_TEXT_DIM)
            bg_w = surf.get_width() + 16
            draw_rect_alpha(screen, (0, 0, 0, 100),
                            (SCREEN_WIDTH // 2 - bg_w // 2, SCREEN_HEIGHT - 16, bg_w, 14), border_radius=4)
            screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, SCREEN_HEIGHT - 14))
