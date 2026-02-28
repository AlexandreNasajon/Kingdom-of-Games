import pygame
import math
import random
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from systems.match_engine import MatchEngine
from systems.match_ai import MatchAI
from systems.sound_manager import SoundManager
from systems.pack_system import generate_pack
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
COLOR_PHASE_DIM = (60, 60, 70)
COLOR_POPUP_BG = (20, 16, 12, 230)

EVENT_ANIM_COLORS = {
    "combat":    (220,  60,  60),
    "deploy":    (100, 200, 100),
    "defend":    ( 60, 110, 230),
    "poison":    (140,  50, 220),
    "burn":      (230, 130,  30),
    "heal":      ( 60, 220, 110),
    "resurrect": ( 80, 255, 180),
    "ability":   (220, 180,  50),
    "sacrifice": (180,  30,  80),
    "damage":    (255,  80,  40),
    "draw_card": ( 80, 160, 255),
    "coin":      (255, 210,  50),
    "buff":      (255, 220, 100),
    "discard":   (160, 100,  60),
    "info":      (140, 130, 110),
}
EVENT_ANIM_LABELS = {
    "combat":    "COMBAT",
    "deploy":    "DEPLOYED",
    "defend":    "DEFEND",
    "poison":    "POISON",
    "burn":      "BURN",
    "heal":      "HEALED",
    "resurrect": "REVIVED",
    "ability":   "ABILITY",
    "sacrifice": "SACRIFICED",
    "damage":    "DAMAGE",
    "draw_card": "DRAW",
    "coin":      "GOLD",
    "buff":      "BUFFED",
    "discard":   "DISCARDED",
    "info":      "EVENT",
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

# Relic zone: portrait TCG ratio 63.5 × 88.9 mm  →  W=46, H=64
RELIC_FIELD_W = 46
RELIC_FIELD_H = 64
PLAYER_RELIC_Y = PLAYER_FIELD_Y + FIELD_CARD_H + 4   # ~414
OPP_RELIC_Y    = OPP_FIELD_Y - RELIC_FIELD_H - 4      # ~122

# Approximate deck box positions for fly-in animations
_DECK_POS_PLAYER = (SCREEN_WIDTH - 55, SCREEN_HEIGHT - 45)
_DECK_POS_OPP    = (SCREEN_WIDTH - 55, 15)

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


class CardAnim:
    """Flying card animation — purely cosmetic, never blocks input."""

    __slots__ = ('type', 'card', 'sx', 'sy', 'ex', 'ey', 'timer', 'max_timer', 'angle', 'arc', 'scale_start', 'scale_end', 'priority')

    def __init__(self, anim_type, card, start, end, duration=28, arc=True, scale_start=1.0, scale_end=1.0, priority=5):
        self.type = anim_type   # "play" | "draw" | "draw_opp" | "destroy" | "grave_to_field" | "field_to_grave" | "field_to_hand"
        self.card = card
        self.sx, self.sy = start
        self.ex, self.ey = end
        self.timer = duration
        self.max_timer = duration
        self.angle = 0.0
        self.arc = arc          # follow an arced (parabolic) path
        self.scale_start = scale_start
        self.scale_end = scale_end
        self.priority = priority  # lower = drawn first (behind)

    def update(self):
        self.timer -= 1
        if self.type == "destroy":
            self.angle += 6.0
        return self.timer > 0

    @property
    def progress(self):
        t = 1.0 - (self.timer / max(self.max_timer, 1))
        return 1.0 - (1.0 - t) ** 2   # ease-out quad

    @property
    def pos(self):
        p = self.progress
        x = int(self.sx + (self.ex - self.sx) * p)
        y_base = int(self.sy + (self.ey - self.sy) * p)
        if self.arc:
            # Parabolic arc: peak at midpoint, height proportional to distance
            dist = max(abs(self.ex - self.sx), abs(self.ey - self.sy), 60)
            arc_h = min(dist * 0.55, 90)
            y_offset = int(-arc_h * 4 * p * (1.0 - p))
            return (x, y_base + y_offset)
        return (x, y_base)

    @property
    def alpha(self):
        if self.type == "destroy":
            return max(0, int(255 * self.timer / max(self.max_timer, 1)))
        return min(255, int(255 * self.progress * 2.2))

    @property
    def scale(self):
        p = self.progress
        if self.type == "destroy":
            return max(0.05, self.timer / max(self.max_timer, 1))
        return self.scale_start + (self.scale_end - self.scale_start) * p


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


class FloatingText:
    """Floating damage / status / heal numbers that drift upward and fade."""

    __slots__ = ('text', 'x', 'y', 'color', 'life', 'max_life', 'vy', 'font_size')

    def __init__(self, text, x, y, color=(255, 80, 80), life=55, vy=-1.3, font_size='stat'):
        self.text = text
        self.x = float(x)
        self.y = float(y)
        self.color = color
        self.life = life
        self.max_life = life
        self.vy = vy
        self.font_size = font_size  # key into renderer.fonts

    def update(self):
        self.y += self.vy
        self.vy *= 0.96  # decelerate
        self.life -= 1

    def draw(self, surface, fonts):
        if self.life <= 0:
            return
        alpha = max(0, int(255 * (self.life / self.max_life)))
        fnt = getattr(fonts, self.font_size, fonts.stat)
        surf = fnt.render(self.text, True, self.color)
        surf.set_alpha(alpha)
        surface.blit(surf, (int(self.x) - surf.get_width() // 2,
                            int(self.y) - surf.get_height() // 2))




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

        self._shuffle_timer_p = 0    # player deck shuffle visual (counts down)
        self._shuffle_timer_o = 0    # opponent deck shuffle visual
        self._pending_draw_anims = []  # [{delay, for, card, start, end, anim_type}]
        self._inspect_card = None    # card being zoomed/inspected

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

        # Sequential animation queue: one plays at a time, each lasts 60 frames (1 sec)
        self._anim_queue: list = []       # upcoming animations
        self._current_anim: dict = None   # the one currently playing

        # Pre-AI delay: gives player 1 second to see board before AI acts
        self._ai_pre_delay = 0

        # Flying-card cosmetic animations (multiple can run concurrently)
        self._card_anims: list = []

        # Floating damage / heal / status texts
        self._floating_texts: list = []

        # Deck Gallery Popup state (for "look at top N" effects)
        # Dict with keys: cards, count, prompt, callback, cursor, selected, scroll_offset
        self._deck_gallery: dict = None

        # Track whether we are waiting for the player to resolve a pending_choice
        self._awaiting_choice: bool = False

        # Own-field target selection (ability effects targeting own units)
        self.selecting_own_targets: bool = False
        self.valid_own_target_cards: list = []
        self.own_target_cursor: int = 0
        self.own_target_callback = None

        # Hand selection (discard choices)
        self.selecting_hand_targets: bool = False
        self.hand_target_cursor: int = 0
        self.hand_target_selected: list = []
        self.hand_target_count: int = 0
        self.hand_target_callback = None
        self.hand_target_prompt: str = ""

    def start_match(self, player_deck_templates, opp_name=None, is_npc=False, npc_ref=None, opponent_deck=None):
        self.engine = MatchEngine()
        self.opp_name = opp_name or random.choice(OPP_NAMES)
        self.is_npc_duel = is_npc
        self.npc_ref = npc_ref
        
        if opponent_deck:
            ai_deck = list(opponent_deck)
        elif npc_ref and getattr(npc_ref, "deck", None) and len(npc_ref.deck) >= 10:
            ai_deck = list(npc_ref.deck)
        else:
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
        self._anim_queue = []
        self._current_anim = None
        self._ai_pre_delay = 0
        self._card_anims = []
        self._floating_texts = []
        self._deck_gallery = None
        self._awaiting_choice = False
        self._unit_anims = {}   # id(unit) → {"type": str, "timer": int, "max": int}
        self._shuffle_timer_p = 90   # frames; player deck shake visual
        self._shuffle_timer_o = 90   # frames; opponent deck shake visual
        self._pending_draw_anims = []  # queued delayed card anims for setup deal
        self._inspect_card = None    # card being zoomed/inspected
        self.selecting_own_targets = False
        self.valid_own_target_cards = []
        self.own_target_cursor = 0
        self.own_target_callback = None
        self.selecting_hand_targets = False
        self.hand_target_cursor = 0
        self.hand_target_selected = []
        self.hand_target_count = 0
        self.hand_target_callback = None
        self.hand_target_prompt = ""
        # Queue cosmetic draw animations for initial hand
        self._queue_initial_draw_anims()
        # Switch to battle music
        self._sound.play_battle_music()

    # ---------------------------------------------------------------
    # MOUSE SUPPORT
    # ---------------------------------------------------------------
    def _handle_mouse_click(self, pos, inp):
        """Translate a left-click at *pos* into logical inp actions."""
        e = self.engine
        if not e:
            return

        # --- Inspect overlay: click outside card rect to dismiss ---
        if self._inspect_card is not None:
            cw, ch = CARD_WIDTH * 2, CARD_HEIGHT * 2
            cx = SCREEN_WIDTH // 2 - cw // 2
            cy = SCREEN_HEIGHT // 2 - ch // 2 - 10
            if not pygame.Rect(cx, cy, cw, ch).collidepoint(pos):
                self._inspect_card = None
            return   # block all other click actions while inspect is open

        # --- Deck gallery (reserve/deck popup) ---
        if self._deck_gallery is not None:
            cards = self._deck_gallery.get("cards", [])
            selectable_ids = self._deck_gallery.get("selectable")
            if cards:
                cols = min(5, len(cards))
                cw, ch = CARD_WIDTH + 8, CARD_HEIGHT + 8
                total_w = cols * cw
                start_x = (SCREEN_WIDTH - total_w) // 2
                for i, card in enumerate(cards):
                    col = i % cols
                    row = i // cols
                    cx = start_x + col * cw
                    cy = 55 + row * (ch + 14)
                    if pygame.Rect(cx, cy, CARD_WIDTH, CARD_HEIGHT).collidepoint(pos):
                        self._deck_gallery["cursor"] = i
                        # Only trigger interact for selectable cards
                        if selectable_ids is None or id(card) in selectable_ids:
                            inp["interact"] = True
                        return
            return  # Block all underlying clicks while gallery is open

        # --- Event popup: click anywhere to dismiss (after min timer) ---
        if self.event_popup is not None:
            if self.popup_min_timer <= 0:
                inp["interact"] = True
            return

        # --- Game over result screen ---
        if e.game_over:
            if self.result_timer > 30:
                inp["interact"] = True
            return

        # --- End-phase button ---
        if (self.end_phase_btn_rect.width > 0
                and self.end_phase_btn_rect.collidepoint(pos)
                and e.active_player_idx == 0):
            inp["start"] = True
            return

        # --- Card preview overlay ---
        if self.preview_card is not None:
            cw, ch = CARD_WIDTH * 2, CARD_HEIGHT * 2
            btn_y = (SCREEN_HEIGHT // 2 - ch // 2 - 20) + ch + 16
            btn_w, btn_h, btn_gap = 140, 34, 20
            play_rect  = pygame.Rect(SCREEN_WIDTH // 2 - btn_w - btn_gap // 2, btn_y, btn_w, btn_h)
            close_rect = pygame.Rect(SCREEN_WIDTH // 2 + btn_gap // 2,         btn_y, btn_w, btn_h)
            if play_rect.collidepoint(pos):
                inp["interact"] = True
            elif close_rect.collidepoint(pos):
                inp["cancel"] = True
            return

        # --- Action popup ---
        if self.action_popup_unit is not None:
            opts   = self.action_popup_options
            p      = e.players[0]
            count  = len(p.field_units)
            spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
            total_w = count * spacing
            ax     = (SCREEN_WIDTH - total_w) // 2 + self.action_popup_idx * spacing + FIELD_CARD_W // 2
            popup_w = 110
            popup_h = len(opts) * 32 + 16
            popup_x = max(8, min(ax - popup_w // 2, SCREEN_WIDTH - popup_w - 8))
            popup_y = (PLAYER_FIELD_Y - 10) - popup_h
            for i, opt in enumerate(opts):
                oy = popup_y + 16 + i * 32
                btn_rect = pygame.Rect(popup_x + 6, oy, popup_w - 12, 28)
                if btn_rect.collidepoint(pos):
                    self.action_popup_cursor = i
                    inp["interact"] = True
                    return
            # Click outside → cancel
            if not pygame.Rect(popup_x, popup_y, popup_w, popup_h).collidepoint(pos):
                inp["cancel"] = True
            return

        # --- Target-selection mode (attack targeting) ---
        if self.mode == "target" and e.phase == Phase.ACTIVATE and e.active_player_idx == 0:
            p   = e.players[0]
            opp = e.players[1]
            opp_units = opp.field_units
            has_fly = (self.field_cursor < len(p.field_units) and
                       p.field_units[self.field_cursor].has_passive(PassiveEffect.FLY))
            if opp.has_defenders and not has_fly:
                valid_units = [i for i, u in enumerate(opp_units) if u.is_defending]
            else:
                valid_units = list(range(len(opp_units)))
            valid_indices = valid_units + [-1]

            count_opp = len(opp_units)
            if count_opp > 0:
                spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count_opp, 1))
                total_w = count_opp * spacing
                start_x = (SCREEN_WIDTH - total_w) // 2
                for i in valid_units:
                    rect = pygame.Rect(start_x + i * spacing, OPP_FIELD_Y, FIELD_CARD_W, FIELD_CARD_H)
                    if rect.collidepoint(pos):
                        self.target_cursor = valid_indices.index(i)
                        inp["interact"] = True
                        return
            # Click on upper half of board with no unit → direct attack
            if pos[1] < DIVIDER_Y and -1 in valid_indices:
                self.target_cursor = valid_indices.index(-1)
                inp["interact"] = True
            return

        # --- Own-field target selection (sacrifice/buff targeting own units) ---
        if self.selecting_own_targets:
            valid_cards = self.valid_own_target_cards
            p = e.players[0]
            units = p.field_units
            count = len(units)
            if count > 0:
                spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
                total_w = count * spacing
                start_x = (SCREEN_WIDTH - total_w) // 2
                for i, unit in enumerate(units):
                    if unit in valid_cards:
                        rect = pygame.Rect(start_x + i * spacing, PLAYER_FIELD_Y, FIELD_CARD_W, FIELD_CARD_H)
                        if rect.collidepoint(pos):
                            self.own_target_cursor = valid_cards.index(unit)
                            inp["interact"] = True
                            return
            return

        # --- Hand target selection (discard / deploy from hand) ---
        if self.selecting_hand_targets:
            hand = e.players[0].hand
            count = len(hand)
            if count > 0:
                spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
                start_x = (SCREEN_WIDTH - count * spacing) // 2
                for i in range(count):
                    rect = pygame.Rect(start_x + i * spacing, HAND_Y, MINI_W, MINI_H)
                    if rect.collidepoint(pos):
                        self.hand_target_cursor = i
                        inp["interact"] = True
                        return
            return

        # --- Generic target-selection (ability effects) ---
        if self.selecting_targets:
            opp_units = e.players[1].field_units
            count_opp = len(opp_units)
            if count_opp > 0:
                spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count_opp, 1))
                total_w = count_opp * spacing
                start_x = (SCREEN_WIDTH - total_w) // 2
                for vi, idx in enumerate(self.valid_target_indices):
                    if 0 <= idx < count_opp:
                        rect = pygame.Rect(start_x + idx * spacing, OPP_FIELD_Y, FIELD_CARD_W, FIELD_CARD_H)
                        if rect.collidepoint(pos):
                            self.target_cursor = vi
                            inp["interact"] = True
                            return
            if -1 in self.valid_target_indices:
                opp_panel_rect = pygame.Rect(10, 2, 175, 80)
                if opp_panel_rect.collidepoint(pos):
                    self.target_cursor = self.valid_target_indices.index(-1)
                    inp["interact"] = True
                    return
            return

        # --- DEVELOP phase: click a hand card to open preview ---
        if e.phase == Phase.DEVELOP and e.active_player_idx == 0:
            hand  = e.players[0].hand
            count = len(hand)
            if count:
                spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
                start_x = (SCREEN_WIDTH - count * spacing) // 2
                for i in range(count):
                    rect = pygame.Rect(start_x + i * spacing, HAND_Y, MINI_W, MINI_H)
                    if rect.collidepoint(pos):
                        self.hand_cursor = i
                        inp["interact"] = True
                        return
            # Fall through to inspect for field/relic clicks during DEVELOP phase

        # --- ACTIVATE phase: click a player field unit to open action popup ---
        if e.phase == Phase.ACTIVATE and e.active_player_idx == 0 and self.mode == "field":
            units = e.players[0].field_units
            count = len(units)
            if count:
                spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
                start_x = (SCREEN_WIDTH - count * spacing) // 2
                for i in range(count):
                    rect = pygame.Rect(start_x + i * spacing, PLAYER_FIELD_Y, FIELD_CARD_W, FIELD_CARD_H)
                    if rect.collidepoint(pos):
                        self.field_cursor = i
                        inp["interact"] = True
                        return

        # --- Catch-all: click any visible card to open inspect/zoom overlay ---
        self._try_inspect_click(pos, e)

    def _try_inspect_click(self, pos, e):
        """Open the inspect overlay when the player clicks any visible card."""
        p   = e.players[0]
        opp = e.players[1]

        def _check_field(units, y_base):
            if not units:
                return False
            sp = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(len(units), 1))
            sx0 = (SCREEN_WIDTH - len(units) * sp) // 2
            for i, u in enumerate(units):
                if pygame.Rect(sx0 + i * sp, y_base, FIELD_CARD_W, FIELD_CARD_H).collidepoint(pos):
                    self._inspect_card = u
                    return True
            return False

        def _check_relics(relics, y_base):
            if not relics:
                return False
            sp = min(RELIC_FIELD_W + 8, (SCREEN_WIDTH - 100) // max(len(relics), 1))
            sx0 = (SCREEN_WIDTH - len(relics) * sp) // 2
            for i, rel in enumerate(relics):
                if pygame.Rect(sx0 + i * sp, y_base, RELIC_FIELD_W, RELIC_FIELD_H).collidepoint(pos):
                    self._inspect_card = rel
                    return True
            return False

        # Check zones in priority order (field, relics, hand)
        if _check_field(opp.field_units, OPP_FIELD_Y):   return
        if _check_field(p.field_units, PLAYER_FIELD_Y):   return
        if _check_relics(opp.field_relics, OPP_RELIC_Y):  return
        if _check_relics(p.field_relics, PLAYER_RELIC_Y): return

        # Player hand (when NOT already handled by DEVELOP phase preview)
        hand = p.hand
        if hand:
            sp  = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(len(hand), 1))
            sx0 = (SCREEN_WIDTH - len(hand) * sp) // 2
            for i, card in enumerate(hand):
                if pygame.Rect(sx0 + i * sp, HAND_Y, MINI_W, MINI_H).collidepoint(pos):
                    self._inspect_card = card
                    return

    def update(self, inp):
        g = self.game
        e = self.engine
        # Process mouse clicks before any other logic so they integrate
        # naturally into the same inp-driven flow used by keyboard/controller.
        if inp.get("mouse_clicked") and e:
            self._handle_mouse_click(inp["mouse_pos"], inp)

        if not e:
            return

        self.anim_timer += 1
        self._update_particles()
        self._spawn_ambient_dust()
        self._advance_anim_queue()
        self._update_unit_anims()
        self._update_card_anims()

        # Tick shuffle timers and release staggered deal animations
        if self._shuffle_timer_p > 0:
            self._shuffle_timer_p -= 1
        if self._shuffle_timer_o > 0:
            self._shuffle_timer_o -= 1
        for _entry in self._pending_draw_anims[:]:
            if _entry["for"] == "player" and self._shuffle_timer_p > 0:
                continue
            if _entry["for"] == "opponent" and self._shuffle_timer_o > 0:
                continue
            _entry["delay"] -= 1
            if _entry["delay"] <= 0:
                self._pending_draw_anims.remove(_entry)
                self._card_anims.append(CardAnim(
                    _entry["anim_type"], _entry["card"],
                    _entry["start"], _entry["end"],
                    duration=24, arc=True, scale_start=0.5, scale_end=1.0,
                ))
                self._sound.play("draw")

        # Update floating texts
        for ft in self._floating_texts[:]:
            ft.update()
            if ft.life <= 0:
                self._floating_texts.remove(ft)

        if self.shake_timer > 0:
            self.shake_timer -= 1
        if self.flash_timer > 0:
            self.flash_timer -= 1
        if self.popup_min_timer > 0:
            self.popup_min_timer -= 1

        # Deck gallery popup (for deck-search effects)
        if self._deck_gallery is not None:
            self._handle_deck_gallery(inp)
            return

        # Own-field target selection (ability targeting own units)
        if self.selecting_own_targets:
            self._handle_own_target_selection(inp)
            return

        # Hand selection (discard pick)
        if self.selecting_hand_targets:
            self._handle_hand_target_selection(inp)
            return

        # Target selection for effects (runs on top of animations)
        if self.selecting_targets:
            self._handle_target_selection(inp)
            return

        # Block all game logic while a sequential animation is playing
        if self._current_anim is not None:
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
                        if self.is_npc_duel:
                            g.current_interacting_npc = None
                        g.dialogue_callback = None
                        if e.winner == 0:
                            g.dialogue_lines = [f"Victory! You defeated {self.opp_name}!", "Your skills grow stronger!"]
                            if self.is_npc_duel:
                                r_coins = random.randint(20, 50)
                                r_cards = generate_pack("regular")
                                g.coins += r_coins
                                g.inventory.extend(r_cards)
                                c_names = ", ".join(c.name for c in r_cards)
                                g.dialogue_lines.append(f"Reward: {r_coins} Coins")
                                g.dialogue_lines.append(f"Found card: {c_names}")
                        else:
                            g.dialogue_lines = [f"{self.opp_name} has defeated you.", "Train harder and challenge them again!"]
                        g.state = STATE_DIALOGUE
            return

        if e.active_player_idx == 1:
            # 1-second pause before the FIRST action of the AI's turn
            self._ai_pre_delay += 1
            if self._ai_pre_delay < 60:
                return
            # Snapshot opponent state so we can diff after the action
            opp = e.players[1]
            opp_field_ids     = {id(u) for u in opp.field_units}
            opp_relic_ids     = {id(u) for u in opp.field_relics}
            opp_defending_ids = {id(u) for u in opp.field_units if u.is_defending}
            opp_activated_ids = {id(u) for u in opp.field_units if u.activated_this_turn}
            # Snapshot player state to detect collect-phase draw/coins after AI turn ends
            prev_p_hand  = len(e.players[0].hand)
            prev_p_coins = e.players[0].coins

            prev_len  = len(e.combat_log)
            turn_over = self.ai.take_one_action()

            # --- Per-unit animations inferred from state diff ---
            # Newly deployed units (including tokens from effects)
            for u in opp.field_units:
                if id(u) not in opp_field_ids:
                    try:
                        idx_u = opp.field_units.index(u)
                        target = self._get_field_card_rect(opp.field_units, idx_u, OPP_FIELD_Y)
                    except (ValueError, IndexError):
                        target = pygame.Rect(SCREEN_WIDTH // 2, OPP_FIELD_Y, FIELD_CARD_W, FIELD_CARD_H)
                    self._card_anims.append(CardAnim(
                        "play", u,
                        (SCREEN_WIDTH // 2, OPP_HAND_Y),
                        target.center,
                        duration=22, arc=True,
                        scale_start=0.6, scale_end=1.0, priority=4,
                    ))
            # Newly placed relics
            for u in opp.field_relics:
                if id(u) not in opp_relic_ids:
                    self._sound.play("deploy")
            # Newly defending units
            for u in opp.field_units:
                if u.is_defending and id(u) not in opp_defending_ids:
                    self._queue_unit_anim(u, "defend", 45)
            # Newly activated: distinguish attack vs ability from log
            new_msgs = e.combat_log[prev_len:]
            is_attack_action = any("attack" in m.lower() for m in new_msgs)
            for u in opp.field_units:
                if (u.activated_this_turn
                        and id(u) not in opp_activated_ids
                        and not u.is_defending):
                    self._queue_unit_anim(u, "attack" if is_attack_action else "ability",
                                         28 if is_attack_action else 40)

            self._capture_and_queue_events(prev_len, one_per_line=False, is_ai=True)

            # Animate player collect phase (runs when AI's turn ends)
            if not e.game_over:
                new_p_hand  = len(e.players[0].hand)
                new_p_coins = e.players[0].coins
                if new_p_hand > prev_p_hand:
                    self._queue_draw_anim_player()
                    self._sound.play("draw")
                if new_p_coins > prev_p_coins:
                    self._floating_texts.append(FloatingText(
                        f"+{new_p_coins - prev_p_coins}", 90, HAND_Y - 22,
                        color=COLOR_COIN_GOLD, life=65, vy=-0.5,
                    ))
                    self._sound.play("coin")

            if turn_over:
                self._ai_pre_delay = 0   # reset for the next AI turn
            return

        # Inspect overlay: dismiss with B/Esc; blocks all other player input
        if self._inspect_card is not None:
            if inp["cancel"]:
                self._inspect_card = None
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
                # Capture hand source position before play
                _hcount = len(p.hand)
                _hspacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(_hcount, 1))
                _hstart   = (SCREEN_WIDTH - _hcount * _hspacing) // 2
                _hand_src = (_hstart + idx * _hspacing + MINI_W // 2, HAND_Y + MINI_H // 2)

                prev_len = len(e.combat_log)
                e.play_card(idx)
                self._capture_and_queue_events(prev_len)

                # Queue play animation to field
                self._queue_play_anim(card, _hand_src)

                # Dispatch any player choice requested by an ENTER trigger effect
                self._check_and_dispatch_pending_choice()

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
            self._player_end_activate()
            self._sound.play("phase_change")
            self.mode = "hand"
            return

        if self.mode == "hand":
            self.mode = "field"
            self.field_cursor = 0

        if self.mode == "field":
            units = p.field_units
            if not units:
                self._player_end_activate()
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
                # Queue attack lunge anim on the attacking unit before it resolves
                if self.field_cursor < len(p.field_units):
                    self._queue_unit_anim(p.field_units[self.field_cursor], "attack", 28)
                prev_len = len(e.combat_log)
                if sel == -1:
                    result = e.declare_attack(self.field_cursor, None)
                else:
                    result = e.declare_attack(self.field_cursor, sel)
                if result:
                    self._on_combat_result(result)
                self._capture_and_queue_events(prev_len)
                self.mode = "field"
                self._check_and_dispatch_pending_choice()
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
                    prev_len = len(self.engine.combat_log)
                    if self.target_callback:
                        self.target_callback(self.selected_targets)
                    self._end_target_selection()
                    self._capture_and_queue_events(prev_len)
                    self._check_and_dispatch_pending_choice()
                    return

        if inp["start"] and self.multi_select and self.selected_targets:
            prev_len = len(self.engine.combat_log)
            if self.target_callback:
                self.target_callback(self.selected_targets)
            self._end_target_selection()
            self._capture_and_queue_events(prev_len)
            self._check_and_dispatch_pending_choice()

    def _end_target_selection(self):
        self.selecting_targets = False
        self.selected_targets = []
        self.valid_target_indices = []
        self.target_callback = None

    # ---------------------------------------------------------------
    # PENDING CHOICE DISPATCH
    # ---------------------------------------------------------------
    def _check_and_dispatch_pending_choice(self):
        """Called after action-popup / preview interaction to route pending_choice."""
        e = self.engine
        if not e or e.pending_choice is None:
            return
        req = e.pending_choice
        e.pending_choice = None
        kind = req.kind

        if kind == "target_opp_field":
            # Reuse existing opp-field targeting system — map cards → indices
            opp = e.players[1]
            valid_indices = [i for i, u in enumerate(opp.field_units) if u in req.candidates]
            def _cb(selected_indices):
                chosen = [opp.field_units[i] for i in selected_indices if i < len(opp.field_units)]
                try:
                    req.callback(chosen)
                except Exception:
                    pass
                self._sound.play("ability")
            self._begin_target_selection(valid_indices, is_opp_field=True,
                                         multi=(req.count > 1), callback=_cb)
            self._sound.play("confirm")

        elif kind == "target_own_field":
            self.selecting_own_targets = True
            self.valid_own_target_cards = list(req.candidates)
            self.own_target_cursor = 0
            self._own_target_prompt = req.prompt
            self._own_target_count = req.count
            self._own_target_selected = []
            self.own_target_callback = req.callback
            self._sound.play("confirm")

        elif kind == "target_deck":
            if req.revealed is not None:
                self._open_deck_gallery(req.revealed, req.count, req.prompt, req.callback,
                                        selectable=req.candidates)
            else:
                self._open_deck_gallery(req.candidates, req.count, req.prompt, req.callback)

        elif kind == "target_reserve":
            # Reuse the deck gallery popup — it shows cards and lets the player pick
            if req.revealed is not None:
                self._open_deck_gallery(req.revealed, req.count, req.prompt, req.callback,
                                        selectable=req.candidates)
            else:
                self._open_deck_gallery(req.candidates, req.count, req.prompt, req.callback)

        elif kind == "target_hand":
            self.selecting_hand_targets = True
            self.hand_target_cursor = 0
            self.hand_target_selected = []
            self.hand_target_count = req.count
            self.hand_target_callback = req.callback
            self.hand_target_prompt = req.prompt
            self._sound.play("confirm")

        elif kind == "target_graveyard":
            self._open_deck_gallery(req.candidates, req.count, req.prompt, req.callback)

        elif kind == "target_damage":
            opp = e.players[1]
            unit_cands = [c for c in req.candidates if hasattr(c, 'card_type')]
            valid_units = [i for i, u in enumerate(opp.field_units) if u in unit_cands]
            valid_indices = valid_units + [-1]
            def _cb(selected_indices):
                idx = selected_indices[0] if selected_indices else -1
                if idx == -1 or idx >= len(opp.field_units):
                    chosen = [opp]
                else:
                    chosen = [opp.field_units[idx]]
                try:
                    req.callback(chosen)
                except Exception:
                    pass
                self._sound.play("ability")
            self._begin_target_selection(valid_indices, is_opp_field=True, multi=False, callback=_cb)
            self._sound.play("confirm")

    def _open_deck_gallery(self, cards, count, prompt, callback, selectable=None):
        """Open the deck gallery popup for the player to choose among revealed cards.

        selectable: optional list of CardInstance objects the player may actually
        select.  Cards not in this set are displayed but greyed-out and cannot be
        chosen.  If None, all displayed cards are selectable.
        """
        self._deck_gallery = {
            "cards": list(cards),
            "count": count,
            "prompt": prompt,
            "callback": callback,
            "cursor": 0,
            "selected": [],
            "scroll_offset": 0,
            "selectable": set(id(c) for c in selectable) if selectable is not None else None,
        }
        self._sound.play("confirm")

    # ---------------------------------------------------------------
    # OWN-FIELD TARGET SELECTION (ability effects targeting own units)
    # ---------------------------------------------------------------
    def _handle_own_target_selection(self, inp):
        cards = self.valid_own_target_cards
        if not cards:
            self._end_own_target_selection()
            return
        if inp["cancel"]:
            self._end_own_target_selection()
            return
        if inp["dx"] != 0:
            self.own_target_cursor = (self.own_target_cursor + inp["dx"]) % len(cards)
            self._sound.play("navigate")
        if inp["interact"]:
            chosen = cards[self.own_target_cursor]
            callback = self.own_target_callback
            self._end_own_target_selection()
            prev_len = len(self.engine.combat_log)
            try:
                if callback:
                    callback([chosen])
            except Exception:
                pass
            self._sound.play("ability")
            self._capture_and_queue_events(prev_len)
            self._check_and_dispatch_pending_choice()

    def _end_own_target_selection(self):
        self.selecting_own_targets = False
        self.valid_own_target_cards = []
        self.own_target_cursor = 0
        self.own_target_callback = None

    # ---------------------------------------------------------------
    # HAND TARGET SELECTION (discard pick)
    # ---------------------------------------------------------------
    def _handle_hand_target_selection(self, inp):
        hand = self.engine.players[0].hand
        if not hand:
            self._end_hand_target_selection()
            return
        if inp["cancel"]:
            self._end_hand_target_selection()
            return
        if inp["dx"] != 0:
            self.hand_target_cursor = (self.hand_target_cursor + inp["dx"]) % len(hand)
            self._sound.play("navigate")
        if inp["interact"]:
            card = hand[self.hand_target_cursor]
            if card in self.hand_target_selected:
                self.hand_target_selected.remove(card)
            else:
                self.hand_target_selected.append(card)
            if len(self.hand_target_selected) >= self.hand_target_count:
                chosen = list(self.hand_target_selected)
                callback = self.hand_target_callback
                self._end_hand_target_selection()
                prev_len = len(self.engine.combat_log)
                try:
                    if callback:
                        callback(chosen)
                except Exception:
                    pass
                self._sound.play("ability")
                self._capture_and_queue_events(prev_len)
                self._check_and_dispatch_pending_choice()

    def _end_hand_target_selection(self):
        self.selecting_hand_targets = False
        self.hand_target_cursor = 0
        self.hand_target_selected = []
        self.hand_target_count = 0
        self.hand_target_callback = None
        self.hand_target_prompt = ""

    # ---------------------------------------------------------------
    # DECK GALLERY POPUP
    # ---------------------------------------------------------------
    def _handle_deck_gallery(self, inp):
        gal = self._deck_gallery
        if gal is None:
            return
        cards = gal["cards"]
        cols = 5
        if not cards:
            self._close_deck_gallery()
            return
        if inp["cancel"]:
            chosen = list(gal["selected"])
            callback = gal["callback"]
            self._close_deck_gallery()
            prev_len = len(self.engine.combat_log)
            try:
                if callback:
                    callback(chosen)
            except Exception:
                pass
            self._sound.play("ability")
            self._capture_and_queue_events(prev_len)
            self._check_and_dispatch_pending_choice()
            return
        if inp["dx"] != 0:
            gal["cursor"] = (gal["cursor"] + inp["dx"]) % len(cards)
            self._sound.play("navigate")
        if inp["dy"] != 0:
            gal["cursor"] = (gal["cursor"] + inp["dy"] * cols) % len(cards)
            self._sound.play("navigate")
        if inp["interact"]:
            card = cards[gal["cursor"]]
            sel = gal["selected"]
            selectable_ids = gal.get("selectable")
            if selectable_ids is not None and id(card) not in selectable_ids:
                pass  # non-selectable card — ignore
            elif card in sel:
                sel.remove(card)
            else:
                sel.append(card)
            if len(sel) >= gal["count"]:
                chosen = list(sel)
                callback = gal["callback"]
                self._close_deck_gallery()
                prev_len = len(self.engine.combat_log)
                try:
                    if callback:
                        callback(chosen)
                except Exception:
                    pass
                self._sound.play("ability")
                self._capture_and_queue_events(prev_len)
                self._check_and_dispatch_pending_choice()

    def _close_deck_gallery(self):
        self._deck_gallery = None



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
                if idx < len(e.active_player.field_units):
                    self._queue_unit_anim(e.active_player.field_units[idx], "defend", 45)
                self._capture_and_queue_events(prev_len)
                self._close_action_popup()
                self._check_and_dispatch_pending_choice()
            elif choice == "Ability":
                prev_len = len(e.combat_log)
                if idx < len(e.active_player.field_units):
                    self._queue_unit_anim(e.active_player.field_units[idx], "ability", 40)
                e.use_ability(idx)
                self._sound.play("ability")
                self._capture_and_queue_events(prev_len)
                self._close_action_popup()
                # Dispatch any player choice requested by the ability effect
                self._check_and_dispatch_pending_choice()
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
    def _capture_and_queue_events(self, prev_log_len, one_per_line=False, is_ai=False):
        new_msgs = self.engine.combat_log[prev_log_len:]
        if not new_msgs:
            return
        # One animation per log message; each carries its log_index so the
        # combat-log display stays in sync with whichever animation is playing.
        for i, msg in enumerate(new_msgs):
            anim = self._infer_anim_type([msg])
            self._trigger_event_anim(anim, log_index=prev_log_len + i)

    def _next_event_popup(self):
        pass   # event_queue no longer used; animations go directly to _anim_queue

    def _infer_anim_type(self, msgs):
        combined = " ".join(msgs).lower()
        if "poison" in combined:
            return "poison"
        if "burn" in combined:
            return "burn"
        if "heal" in combined or ("life" in combined and "gain" in combined):
            return "heal"
        if "rises from the graveyard" in combined or "deployed from" in combined:
            return "resurrect"
        if "defends" in combined:
            return "defend"
        if "deploys" in combined or "casts" in combined or "places relic" in combined:
            return "deploy"
        if ("attacks" in combined or "destroyed" in combined
                or "directly" in combined or "clash" in combined
                or "overrun" in combined):
            return "combat"
        if "sacrificed" in combined or "sacrifice" in combined or "forced off" in combined:
            return "sacrifice"
        if "damage" in combined:
            return "damage"
        if "ability" in combined or "control" in combined:
            return "ability"
        if "draw" in combined or "draws" in combined:
            return "draw_card"
        if "coin" in combined or "gold" in combined:
            return "coin"
        if "buff" in combined or "atk" in combined or "weak counter" in combined:
            return "buff"
        if "discard" in combined or "mill" in combined:
            return "discard"
        return "info"

    _SOUND_MAP = {
        "combat":    "combat",
        "deploy":    "deploy",
        "defend":    "defend",
        "poison":    "poison",
        "burn":      "burn",
        "heal":      "heal",
        "resurrect": "heal",
        "ability":   "ability",
        "sacrifice": "destroy",
        "damage":    "direct_attack",
        "draw_card": "draw",
        "coin":      "coin",
        "buff":      "buff",
        "discard":   "debuff",
        "info":      "navigate",
    }

    def _trigger_event_anim(self, anim_type, log_index=None):
        """Push one animation onto the sequential queue. Sound plays when it starts.
        log_index ties this animation to a specific combat_log entry so the log
        display stays gated at that message while the animation is on screen."""
        _ANIM_DURATION = 60   # exactly 1 second at 60 fps
        self._anim_queue.append({
            "type":      anim_type,
            "timer":     _ANIM_DURATION,
            "max":       _ANIM_DURATION,
            "sound":     self._SOUND_MAP.get(anim_type, "navigate"),
            "log_index": log_index,   # may be None for manually triggered anims
        })

    def _advance_anim_queue(self):
        """Tick the current animation; when done, start the next queued one."""
        if self._current_anim is not None:
            self._current_anim["timer"] -= 1
            if self._current_anim["timer"] > 0:
                return   # still playing
            self._current_anim = None

        # Start next entry if available
        if self._anim_queue:
            self._current_anim = self._anim_queue.pop(0)
            self._sound.play(self._current_anim.get("sound", "navigate"))
            # Spawn particles when animation starts
            atype = self._current_anim["type"]
            if atype == "combat":
                self._spawn_combat_particles()
                self._spawn_hit_particles()
            elif atype in ("deploy", "coin", "buff"):
                self._spawn_deploy_particles()
            elif atype in ("defend", "damage"):
                self._spawn_shield_particles(0)
            elif atype == "poison":
                self._spawn_poison_particles()
            elif atype == "burn":
                self._spawn_burn_particles()
            elif atype in ("heal", "resurrect"):
                self._spawn_heal_particles()
            elif atype == "ability":
                self._spawn_deploy_particles()
                self._spawn_shield_particles(0)
            elif atype == "sacrifice":
                self._spawn_combat_particles()

    def _queue_unit_anim(self, unit, anim_type, duration=30):
        """Attach a per-unit animation (attack lunge, defend ring, ability pulse)."""
        self._unit_anims[id(unit)] = {"type": anim_type, "timer": duration, "max": duration}

    def _update_unit_anims(self):
        for uid in list(self._unit_anims):
            self._unit_anims[uid]["timer"] -= 1
            if self._unit_anims[uid]["timer"] <= 0:
                del self._unit_anims[uid]

    def _on_combat_result(self, result):
        atk = result.attacker
        dfn = result.defender
        e = self.engine
        p = e.players[0]
        opp = e.players[1]

        # --- Direct damage ---
        if result.is_direct or result.damage_to_player > 0 or result.overrun_damage > 0:
            dmg = result.damage_to_player or result.overrun_damage or (atk.current_attack if atk else 0)
            intensity = min(10, max(4, dmg * 2))
            self.shake_timer = intensity + 4
            self.shake_intensity = max(3, intensity // 2)
            self.flash_timer = 10
            self.flash_color = (255, 50, 50)
            self._spawn_hit_particles()
            self._sound.play("direct_attack")
            # Floating damage number at top of screen (player info area)
            self._floating_texts.append(FloatingText(
                f"-{dmg} LP", SCREEN_WIDTH // 2, SCREEN_HEIGHT - 80,
                color=(255, 80, 80), life=65, vy=-1.5, font_size='stat'))

        # --- Unit-vs-unit combat ---
        if dfn is not None and not result.is_direct:
            # Attacker hit amount shown on opponent field
            atk_dmg = atk.current_attack if atk else 0
            opp_count = len(opp.field_units)
            if opp_count > 0 and atk_dmg > 0:
                spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(opp_count, 1))
                total_w = opp_count * spacing
                start_x = (SCREEN_WIDTH - total_w) // 2
                # Find defender index
                try:
                    d_idx = list(opp.field_units).index(dfn)
                except ValueError:
                    d_idx = 0
                fx = start_x + d_idx * spacing + FIELD_CARD_W // 2
                fy = OPP_FIELD_Y + FIELD_CARD_H // 2 - 10
                self._floating_texts.append(FloatingText(
                    f"-{atk_dmg}", fx, fy, color=(255, 100, 60), life=55, vy=-1.8))

        if result.defender_destroyed or result.attacker_destroyed:
            self._spawn_combat_particles()
            self._sound.play("destroy")

        if result.defender_destroyed:
            _cx = SCREEN_WIDTH // 2
            _cy = OPP_FIELD_Y + FIELD_CARD_H // 2
            self._card_anims.append(
                CardAnim("destroy", getattr(result, 'defender', None),
                         (_cx, _cy), (_cx, _cy - 40), 36, arc=False, priority=3))
        if result.attacker_destroyed:
            _cx = SCREEN_WIDTH // 2
            _cy = PLAYER_FIELD_Y + FIELD_CARD_H // 2
            self._card_anims.append(
                CardAnim("destroy", getattr(result, 'attacker', None),
                         (_cx, _cy), (_cx, _cy - 40), 36, arc=False, priority=3))

        if result.overrun_damage > 0:
            self._floating_texts.append(FloatingText(
                f"OVERRUN -{result.overrun_damage}", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2,
                color=(255, 150, 30), life=70, vy=-0.8, font_size='stat'))

    def _queue_initial_draw_anims(self):
        """Queue shuffle visual + staggered deal animations for both starting hands."""
        if not self.engine:
            return
        p   = self.engine.players[0]
        opp = self.engine.players[1]

        # Play shuffle sound for both decks simultaneously
        self._sound.play("shuffle")

        # Player hand: one card every 9 frames after the 90-frame shuffle
        hand  = p.hand
        count = len(hand)
        if count:
            spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
            start_x = (SCREEN_WIDTH - count * spacing) // 2
            for i, card in enumerate(hand):
                hx = start_x + i * spacing + MINI_W // 2
                hy = HAND_Y + MINI_H // 2
                self._pending_draw_anims.append({
                    "delay": i * 9,      # stagger after shuffle timer expires
                    "for":   "player",
                    "card":  card,
                    "start": _DECK_POS_PLAYER,
                    "end":   (hx, hy),
                    "anim_type": "draw_initial",
                })

        # Opponent hand: face-down cards with the same stagger
        opp_count = len(opp.hand)
        if opp_count:
            opp_sp  = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(opp_count, 1))
            opp_sx  = (SCREEN_WIDTH - opp_count * opp_sp) // 2
            for i in range(opp_count):
                ox = opp_sx + i * opp_sp + MINI_W // 2
                oy = OPP_HAND_Y + MINI_H // 2
                self._pending_draw_anims.append({
                    "delay": i * 9,
                    "for":   "opponent",
                    "card":  opp.hand[i] if i < len(opp.hand) else None,
                    "start": _DECK_POS_OPP,
                    "end":   (ox, oy),
                    "anim_type": "draw_opp",
                })

    def _queue_play_anim(self, card, hand_src):
        """Queue a flying-card animation from hand to the player field."""
        if not self.engine:
            return
        # Aim roughly for the center of the player field row
        target_x = SCREEN_WIDTH // 2
        target_y = PLAYER_FIELD_Y + FIELD_CARD_H // 2
        self._card_anims.append(
            CardAnim("play", card, hand_src, (target_x, target_y),
                     duration=26, arc=True, scale_start=1.0, scale_end=1.2, priority=4)
        )

    def _queue_draw_anim_player(self):
        """Queue a face-up draw animation from player deck to the newest hand slot."""
        if not self.engine:
            return
        p = self.engine.players[0]
        count = len(p.hand)
        if count == 0:
            return
        spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
        start_x = (SCREEN_WIDTH - count * spacing) // 2
        idx = count - 1
        hx = start_x + idx * spacing + MINI_W // 2
        hy = HAND_Y + MINI_H // 2
        card = p.hand[idx] if idx < len(p.hand) else None
        self._card_anims.append(CardAnim(
            "draw", card, _DECK_POS_PLAYER, (hx, hy),
            duration=24, arc=True, scale_start=0.4, scale_end=1.0,
        ))

    def _queue_draw_anim_opp(self):
        """Queue a face-down draw animation from opponent deck to their newest hand slot."""
        if not self.engine:
            return
        opp   = self.engine.players[1]
        count = len(opp.hand)
        if count == 0:
            return
        spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
        start_x = (SCREEN_WIDTH - count * spacing) // 2
        idx = max(0, count - 1)
        ox = start_x + idx * spacing + MINI_W // 2
        oy = OPP_HAND_Y + MINI_H // 2
        self._card_anims.append(CardAnim(
            "draw_opp", None, _DECK_POS_OPP, (ox, oy),
            duration=24, arc=True, scale_start=0.4, scale_end=1.0,
        ))

    def _player_end_activate(self):
        """End the player's activate phase and animate the opponent's collect phase."""
        e   = self.engine
        opp = e.players[1]
        prev_opp_hand  = len(opp.hand)
        prev_opp_coins = opp.coins
        e.end_activate()
        if e.game_over:
            return
        # Opponent drew a card during their collect phase
        if len(opp.hand) > prev_opp_hand:
            self._queue_draw_anim_opp()
            self._sound.play("draw")
        # Opponent gained coins
        if opp.coins > prev_opp_coins:
            coin_gain = opp.coins - prev_opp_coins
            self._floating_texts.append(FloatingText(
                f"+{coin_gain}", 90, OPP_HAND_Y + MINI_H + 14,
                color=COLOR_COIN_GOLD, life=65, vy=-0.5,
            ))
            self._sound.play("coin")

    def _draw_deck_shuffle(self, screen, r, pos, timer, max_timer):
        """Draw a jiggling stacked-cards visual during the setup shuffle."""
        dx, dy = pos
        progress = 1.0 - timer / max(max_timer, 1)
        # Damped oscillating wobble
        wobble = math.sin(progress * math.pi * 9) * (1.0 - progress) * 7.0
        # Draw 4 stacked card silhouettes with offset
        for i in range(3, -1, -1):
            ox = int(math.sin(math.radians(wobble * (1.0 - i * 0.25))) * 3)
            oy = -i * 2
            rect = pygame.Rect(dx - 18 + ox, dy - 24 + oy, 36, 48)
            pygame.draw.rect(screen, (18, 12, 35), rect, border_radius=3)
            pygame.draw.rect(screen, (75, 58, 38), rect, 1, border_radius=3)
        if timer > 20:
            alpha = min(255, (timer - 20) * 9)
            txt = r.fonts.tiny.render("SHUFFLING", True, (200, 175, 100))
            txt.set_alpha(alpha)
            screen.blit(txt, (dx - txt.get_width() // 2, dy + 28))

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

    def _update_card_anims(self):
        """Advance all active flying card animations concurrently.

        Up to 4 animations run in parallel. They are sorted by priority
        so destroys/plays (low priority number) appear on top of draw animations.
        """
        for anim in self._card_anims[:]:
            if not anim.update():
                self._card_anims.remove(anim)
        # Cap at 6 simultaneous animations to avoid visual noise
        if len(self._card_anims) > 6:
            self._card_anims = self._card_anims[-6:]

    def _draw_card_anims(self, screen, r):
        """Render all active flying card animations sorted by priority."""
        if not self._card_anims:
            return

        # Draw lower priority (higher number) first so important ones render on top
        for anim in sorted(self._card_anims, key=lambda a: -a.priority):
            card = getattr(anim, "card", None)
            if card is None:
                continue

            cx, cy = anim.pos
            scale = anim.scale
            alpha = anim.alpha

            if anim.type in ("draw", "draw_initial", "draw_opp", "field_to_hand"):
                w = max(24, int(MINI_W * scale))
                h = max(36, int(MINI_H * scale))
                card_surf = self._mini_card_surf(r, card, w, h)
            else:
                base_w, base_h = CARD_WIDTH, CARD_HEIGHT
                w = max(24, int(base_w * 0.75 * scale))
                h = max(36, int(base_h * 0.75 * scale))
                card_surf = pygame.Surface((w, h), pygame.SRCALPHA)
                r.draw_card(card, 0, 0, w=w, h=h, surface=card_surf)

            if getattr(anim, "angle", 0):
                card_surf = pygame.transform.rotozoom(card_surf, anim.angle, 1.0)

            if alpha < 255:
                card_surf.set_alpha(alpha)

            screen.blit(card_surf, (cx - card_surf.get_width() // 2,
                                    cy - card_surf.get_height() // 2))


    def _draw_effect_anims(self, screen, r):
        """Draw the single currently-playing sequential animation overlay."""
        a = self._current_anim
        if a is None:
            return
        atype = a["type"]
        t     = a["timer"]
        max_t = a.get("max", 60)
        frac  = t / max_t   # 1.0 at start → 0.0 at end

        color = EVENT_ANIM_COLORS.get(atype, (140, 130, 110))
        label = EVENT_ANIM_LABELS.get(atype, "EVENT")

        # --- Per-type overlay ---
        if atype == "combat":
            # Red vignette at screen edges
            surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            edge = 80
            for i in range(0, edge, 4):
                ar = int(frac * 45 * (1 - i / edge))
                pygame.draw.rect(surf, (220, 50, 50, ar), (0, i, SCREEN_WIDTH, 4))
                pygame.draw.rect(surf, (220, 50, 50, ar),
                                 (0, SCREEN_HEIGHT - i - 4, SCREEN_WIDTH, 4))
            screen.blit(surf, (0, 0))

        elif atype == "damage":
            # Orange-red vignette concentrated on opponent side
            surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            for i in range(0, 60, 4):
                ar = int(frac * 55 * (1 - i / 60))
                pygame.draw.rect(surf, (255, 80, 40, ar), (0, i, SCREEN_WIDTH, 4))
            screen.blit(surf, (0, 0))

        elif atype == "sacrifice":
            surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            surf.fill((80, 0, 20, int(frac * 50)))
            screen.blit(surf, (0, 0))

        elif atype == "deploy":
            alpha = int(frac * 50)
            cy = PLAYER_FIELD_Y + FIELD_CARD_H // 2
            surf = pygame.Surface((SCREEN_WIDTH, 60), pygame.SRCALPHA)
            surf.fill((255, 200, 60, alpha))
            screen.blit(surf, (0, cy - 30))

        elif atype == "defend":
            alpha = int(frac * 45)
            cy = PLAYER_FIELD_Y + FIELD_CARD_H // 2
            surf = pygame.Surface((SCREEN_WIDTH, 50), pygame.SRCALPHA)
            surf.fill((60, 100, 255, alpha))
            screen.blit(surf, (0, cy - 25))

        elif atype in ("coin", "buff"):
            # Gold shimmer band across center
            alpha = int(frac * 45)
            surf = pygame.Surface((SCREEN_WIDTH, 40), pygame.SRCALPHA)
            surf.fill((*color, alpha))
            screen.blit(surf, (0, SCREEN_HEIGHT // 2 - 20))

        elif atype == "draw_card":
            # Blue shimmer at player hand area
            alpha = int(frac * 40)
            surf = pygame.Surface((SCREEN_WIDTH, 50), pygame.SRCALPHA)
            surf.fill((80, 160, 255, alpha))
            screen.blit(surf, (0, SCREEN_HEIGHT - 130))

        else:
            # Generic full-screen tint for poison/burn/heal/resurrect/ability/discard/info
            rgb = color
            intensity = {"poison": 35, "burn": 40, "heal": 35, "resurrect": 35,
                         "ability": 40, "discard": 30, "info": 20}.get(atype, 25)
            surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            surf.fill((*rgb, int(frac * intensity)))
            screen.blit(surf, (0, 0))

        # --- Centred label for types that have one ---
        if atype not in ("deploy", "defend", "coin", "buff", "draw_card", "combat", "damage"):
            lbl = r.fonts.stat.render(label, True, color)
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

        # Deck piles — always-visible face-down stacks at corners
        self._draw_deck_pile(screen, r, len(p0.deck), _DECK_POS_PLAYER, sx, sy)
        self._draw_deck_pile(screen, r, len(p1.deck), _DECK_POS_OPP,    sx, sy)

        self._draw_field_with_auras(screen, r, p1.field_units, OPP_FIELD_Y, False, sx, sy)
        self._draw_field_with_auras(screen, r, p0.field_units, PLAYER_FIELD_Y, True, sx, sy)

        self._draw_field_relics(screen, r, p1.field_relics, OPP_RELIC_Y, sx, sy)
        self._draw_field_relics(screen, r, p0.field_relics, PLAYER_RELIC_Y, sx, sy)

        self._draw_hand(screen, r, p0.hand, HAND_Y, True, sx, sy)
        _opp_pending = sum(1 for _e in self._pending_draw_anims if _e.get("for") == "opponent")
        self._draw_opp_hand(screen, r, max(0, len(p1.hand) - _opp_pending), OPP_HAND_Y, sx, sy)

        # Flying card animations (draws, plays, destroys)
        self._draw_card_anims(screen, r)

        # Deck shuffle visual during game setup
        if self._shuffle_timer_p > 0:
            self._draw_deck_shuffle(screen, r, (_DECK_POS_PLAYER[0] + sx, _DECK_POS_PLAYER[1] + sy),
                                    self._shuffle_timer_p, 90)
        if self._shuffle_timer_o > 0:
            self._draw_deck_shuffle(screen, r, (_DECK_POS_OPP[0] + sx, _DECK_POS_OPP[1] + sy),
                                    self._shuffle_timer_o, 90)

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

        # Show "Thinking..." indicator during AI pre-delay
        if e.active_player_idx == 1 and 0 < self._ai_pre_delay < 60 and not e.game_over:
            dots = "." * (1 + (self._ai_pre_delay // 15) % 3)
            think_surf = r.fonts.stat.render(f"{self.opp_name} thinking{dots}", True, (200, 180, 140))
            think_alpha = min(255, self._ai_pre_delay * 6)
            think_surf.set_alpha(think_alpha)
            tx = SCREEN_WIDTH // 2 - think_surf.get_width() // 2
            ty = OPP_FIELD_Y - 24
            draw_rect_alpha(screen, (0, 0, 0, 100), (tx - 8, ty - 4, think_surf.get_width() + 16, think_surf.get_height() + 8), border_radius=6)
            screen.blit(think_surf, (tx, ty))

        if e.game_over:
            self._draw_result(screen, r)
        elif self.preview_card is None and self.action_popup_unit is None:
            self._draw_controls_hint(screen, r, e.phase)

        # Floating damage / heal texts (above everything except result screen)
        self._draw_floating_texts(screen, r)

        # New selection popups (on top of everything)
        if self._deck_gallery is not None:
            self._draw_deck_gallery_popup(screen, r)
        if self.selecting_own_targets:
            self._draw_own_target_selection(screen, r)
        if self.selecting_hand_targets:
            self._draw_hand_target_selection(screen, r)

        # Card inspect/zoom overlay (on top of all UI)
        if self._inspect_card is not None:
            self._draw_inspect_overlay(screen, r)


    # ---------------------------------------------------------------
    # NEW DRAW METHODS
    # ---------------------------------------------------------------

    def _draw_floating_texts(self, screen, r):
        for ft in self._floating_texts:
            ft.draw(screen, r.fonts)

    def _draw_deck_gallery_popup(self, screen, r):
        """Draw the full-screen deck gallery popup for card selection."""
        gal = self._deck_gallery
        if gal is None:
            return
        cards = gal["cards"]
        cursor = gal["cursor"]
        selected = gal["selected"]
        prompt = gal["prompt"]
        count_needed = gal["count"]

        # Full-screen overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        screen.blit(overlay, (0, 0))

        # Title bar
        title_txt = r.fonts.stat.render(prompt[:60], True, (220, 200, 120))
        screen.blit(title_txt, (SCREEN_WIDTH // 2 - title_txt.get_width() // 2, 18))
        pygame.draw.line(screen, (100, 80, 40), (40, 44), (SCREEN_WIDTH - 40, 44), 1)

        # Gallery grid: up to 5 cards per row
        cols = min(5, len(cards))
        pad_x, pad_y = 20, 55
        cw, ch = CARD_WIDTH + 8, CARD_HEIGHT + 8
        total_w = cols * cw
        start_x = (SCREEN_WIDTH - total_w) // 2

        selectable_ids = gal.get("selectable")
        for i, card in enumerate(cards):
            col = i % cols
            row = i // cols
            cx = start_x + col * cw
            cy = pad_y + row * (ch + 14)

            is_selectable = selectable_ids is None or id(card) in selectable_ids

            # Selection / cursor aura
            card_rect = pygame.Rect(cx, cy, CARD_WIDTH, CARD_HEIGHT)
            if card in selected:
                _draw_aura(screen, card_rect, (80, 220, 120), self.anim_timer)
            elif i == cursor and is_selectable:
                _draw_aura(screen, card_rect, (220, 200, 80), self.anim_timer)

            r.draw_card(card, cx, cy, hover=(i == cursor and is_selectable))

            # Dim non-selectable cards with a dark overlay
            if not is_selectable:
                dim = pygame.Surface((CARD_WIDTH, CARD_HEIGHT), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 160))
                screen.blit(dim, (cx, cy))

        # Hint
        n_sel = len(selected)
        hint = f"[A] Select  [B] Confirm/Cancel  ({n_sel}/{count_needed} chosen)"
        hint_surf = r.fonts.tiny.render(hint, True, (140, 130, 100))
        screen.blit(hint_surf, (SCREEN_WIDTH // 2 - hint_surf.get_width() // 2,
                                SCREEN_HEIGHT - 20))

    def _draw_own_target_selection(self, screen, r):
        """Draw selection overlay for own-field ability targeting."""
        if not self.selecting_own_targets:
            return
        e = self.engine
        p = e.players[0]
        units = p.field_units
        valid_cards = self.valid_own_target_cards
        prompt = getattr(self, '_own_target_prompt', 'Choose a target')

        # Prompt banner
        draw_rect_alpha(screen, (0, 0, 0, 170), (0, PLAYER_FIELD_Y - 36, SCREEN_WIDTH, 30), border_radius=0)
        txt = r.fonts.stat.render(prompt, True, (220, 200, 80))
        screen.blit(txt, (SCREEN_WIDTH // 2 - txt.get_width() // 2, PLAYER_FIELD_Y - 32))

        count = len(units)
        if count == 0:
            return
        spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2

        current_target = valid_cards[self.own_target_cursor] if valid_cards else None
        for i, unit in enumerate(units):
            x = start_x + i * spacing
            y = PLAYER_FIELD_Y
            card_rect = pygame.Rect(x, y, FIELD_CARD_W, FIELD_CARD_H)
            if unit in valid_cards:
                if unit is current_target:
                    _draw_aura(screen, card_rect, (220, 200, 80), self.anim_timer)
                else:
                    _draw_aura(screen, card_rect, (180, 160, 60), self.anim_timer)

        hint = r.fonts.tiny.render("[A] Confirm  [B] Cancel", True, (140, 130, 100))
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT - 20))

    def _draw_hand_target_selection(self, screen, r):
        """Draw highlight overlay for hand card discard selection."""
        if not self.selecting_hand_targets:
            return
        e = self.engine
        hand = e.players[0].hand

        # Prompt banner
        draw_rect_alpha(screen, (0, 0, 0, 170), (0, HAND_Y - 36, SCREEN_WIDTH, 30), border_radius=0)
        txt = r.fonts.stat.render(self.hand_target_prompt or "Choose a card", True, (220, 200, 80))
        screen.blit(txt, (SCREEN_WIDTH // 2 - txt.get_width() // 2, HAND_Y - 32))

        count = len(hand)
        if count == 0:
            return
        spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2

        for i, card in enumerate(hand):
            x = start_x + i * spacing
            y = HAND_Y
            card_rect = pygame.Rect(x, y, MINI_W, MINI_H)
            if card in self.hand_target_selected:
                _draw_aura(screen, card_rect, (80, 220, 120), self.anim_timer)
            elif i == self.hand_target_cursor:
                _draw_aura(screen, card_rect, (220, 200, 80), self.anim_timer)

        n_sel = len(self.hand_target_selected)
        hint = r.fonts.tiny.render(f"[A] Pick  [B] Cancel  ({n_sel}/{self.hand_target_count})",
                                   True, (140, 130, 100))
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT - 20))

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
        # Richer gradient zone fills
        draw_gradient_rect(screen, pygame.Rect(sx, sy, SCREEN_WIDTH, DIVIDER_Y),
                           COLOR_BOARD_TOP, (20, 12, 8))
        draw_gradient_rect(screen, pygame.Rect(sx, DIVIDER_Y + sy, SCREEN_WIDTH, SCREEN_HEIGHT - DIVIDER_Y),
                           (10, 18, 28), COLOR_BOARD_BOT)

        # Diagonal hatch texture (pre-cached, one blit per zone)
        screen.blit(self._board_hatch_top, (sx, sy))
        screen.blit(self._board_hatch_bot, (sx, DIVIDER_Y + sy))

        # ── Subtle field-zone trackers (like MTG Arena empty zones) ──────
        e = self.engine
        is_player_turn = (e is not None and e.active_player_idx == 0)

        def _zone_border(rect, col_fill, col_border, br=6):
            """Draw a faint field-zone indicator: border rect then fill inner rect on top."""
            draw_rect_alpha(screen, col_border, rect, border_radius=br)
            bx, by, bw, bh = rect
            inner = (bx + 1, by + 1, bw - 2, bh - 2)
            draw_rect_alpha(screen, col_fill, inner, border_radius=max(0, br - 1))

        # Player unit field zone
        pf_rect = (sx + 18, PLAYER_FIELD_Y + sy - 4, SCREEN_WIDTH - 36, FIELD_CARD_H + 8)
        pf_fill   = (70, 120, 200, 14) if is_player_turn else (50, 70, 100, 8)
        pf_border = (80, 130, 210, 32) if is_player_turn else (60, 80, 110, 18)
        _zone_border(pf_rect, pf_fill, pf_border)

        # Opponent unit field zone
        of_rect = (sx + 18, OPP_FIELD_Y + sy - 4, SCREEN_WIDTH - 36, FIELD_CARD_H + 8)
        of_fill   = (200, 80, 70, 14) if not is_player_turn else (100, 60, 55, 8)
        of_border = (210, 90, 80, 32) if not is_player_turn else (110, 70, 65, 18)
        _zone_border(of_rect, of_fill, of_border)

        # Relic zones — gold tint
        for ry in (PLAYER_RELIC_Y, OPP_RELIC_Y):
            rr = (sx + 25, ry + sy - 2, SCREEN_WIDTH - 50, RELIC_FIELD_H + 4)
            draw_rect_alpha(screen, (160, 130, 50, 10), rr, border_radius=5)

        # Zone labels at very low opacity
        label_font = self.game.renderer.fonts.tiny
        for lbl_text, lbl_y in [("OPPONENT", sy + 8), ("YOUR FIELD", DIVIDER_Y + sy + 8)]:
            lbl_surf = label_font.render(lbl_text, True, COLOR_FIELD_LINE)
            lbl_a    = pygame.Surface(lbl_surf.get_size(), pygame.SRCALPHA)
            lbl_a.blit(lbl_surf, (0, 0))
            lbl_a.set_alpha(30)
            screen.blit(lbl_a, (sx + SCREEN_WIDTH // 2 - lbl_surf.get_width() // 2, lbl_y))

        # Ornate center divider: gradient band + edge highlight + animated gem dots
        band_h    = 6
        band_rect = pygame.Rect(sx, DIVIDER_Y + sy - band_h // 2, SCREEN_WIDTH, band_h)
        bright    = tuple(min(255, c + 40) for c in COLOR_FIELD_LINE)
        draw_gradient_rect(screen, band_rect, bright, COLOR_FIELD_LINE)
        # Top edge highlight line
        pygame.draw.line(screen, tuple(min(255, c + 70) for c in COLOR_FIELD_LINE),
                         (sx, DIVIDER_Y + sy - band_h // 2),
                         (sx + SCREEN_WIDTH, DIVIDER_Y + sy - band_h // 2))

        t = self.anim_timer / 60.0
        for i in range(11):
            gx    = sx + 10 + i * (SCREEN_WIDTH - 20) // 10
            pulse = math.sin(t * 0.8 + i * 0.65) * 0.4 + 0.6
            alpha = int(60 * pulse)
            gem_r = int(2 + pulse * 1.5)
            gs    = pygame.Surface((gem_r * 2 + 2, gem_r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(gs, (*bright, alpha), (gem_r + 1, gem_r + 1), gem_r)
            screen.blit(gs, (gx - gem_r, DIVIDER_Y + sy - gem_r))

    def _draw_deck_pile(self, screen, r, deck_count, pos, sx, sy):
        """Draw a visual face-down card pile at pos with a count badge."""
        dx, dy = pos[0] + sx, pos[1] + sy
        pile_w, pile_h = 36, 50
        layers = min(4, max(1, deck_count))
        if deck_count == 0:
            # Empty slot — faint outline only
            pygame.draw.rect(screen, (50, 40, 60),
                             (dx - pile_w // 2, dy - pile_h // 2, pile_w, pile_h),
                             1, border_radius=4)
        else:
            # Draw layers back→front (each offset 2px up-left)
            for i in range(layers - 1, -1, -1):
                off = layers - 1 - i
                rx = dx - pile_w // 2 - off * 2
                ry = dy - pile_h // 2 - off * 2
                pygame.draw.rect(screen, (22, 15, 38), (rx, ry, pile_w, pile_h), border_radius=4)
                pygame.draw.rect(screen, (80, 58, 42), (rx, ry, pile_w, pile_h), 1, border_radius=4)
                pygame.draw.rect(screen, (55, 38, 28),
                                 (rx + 4, ry + 4, pile_w - 8, pile_h - 8), border_radius=2)
                pygame.draw.circle(screen, (110, 80, 50),
                                   (rx + pile_w // 2, ry + pile_h // 2), 8)
                pygame.draw.circle(screen, (155, 115, 68),
                                   (rx + pile_w // 2 - 1, ry + pile_h // 2 - 1), 4)
        # Count badge below pile
        cnt_surf = r.fonts.small.render(str(deck_count), True, (220, 200, 160))
        badge_x = dx - cnt_surf.get_width() // 2
        badge_y = dy + pile_h // 2 + 3
        draw_rect_alpha(screen, (0, 0, 0, 160),
                        (badge_x - 4, badge_y - 2,
                         cnt_surf.get_width() + 8, cnt_surf.get_height() + 4),
                        border_radius=3)
        screen.blit(cnt_surf, (badge_x, badge_y))

    def _draw_player_info(self, screen, r, player, bottom, sx, sy):
        lp       = player.life_points
        lp_color = COLOR_LP_GREEN if lp > 10 else (COLOR_LP_RED if lp <= 5 else COLOR_COIN_GOLD)
        panel_w, panel_h = 175, 80   # taller panel for big LP + large coins

        e = self.engine
        is_active = (e is not None and
                     ((bottom and e.active_player_idx == 0) or
                      (not bottom and e.active_player_idx == 1)))

        if bottom:
            panel_rect = pygame.Rect(10 + sx, SCREEN_HEIGHT - panel_h - 20 + sy, panel_w, panel_h)
        else:
            panel_rect = pygame.Rect(10 + sx, 2 + sy, panel_w, panel_h)

        # Active-turn glow border (animated)
        if is_active:
            t_ms  = pygame.time.get_ticks()
            pulse = (math.sin(t_ms / 400.0) + 1) * 0.5
            ga    = int(40 + pulse * 50)
            gc    = (80, 160, 255) if bottom else (220, 100, 80)
            draw_rect_alpha(screen, (*gc, ga), panel_rect.inflate(4, 4), border_radius=10)

        # Damage-targeting highlight: red pulse when player chooses this opponent as target
        if (not bottom and self.selecting_targets and -1 in self.valid_target_indices
                and self.target_cursor < len(self.valid_target_indices)
                and self.valid_target_indices[self.target_cursor] == -1):
            t_ms = pygame.time.get_ticks()
            pulse = (math.sin(t_ms / 200.0) + 1) * 0.5
            ra = int(80 + pulse * 120)
            draw_rect_alpha(screen, (220, 60, 60, ra), panel_rect.inflate(6, 6), border_radius=10)

        # Panel body: dark fill + warm gradient + gold border
        draw_rect_alpha(screen, (0, 0, 0, 205), panel_rect, border_radius=8)
        inner_r = panel_rect.inflate(-2, -2)
        draw_gradient_rect(screen, inner_r, (48, 36, 24), (22, 16, 32))
        border_col = (120, 95, 55) if is_active else (75, 62, 42)
        pygame.draw.rect(screen, border_col, panel_rect, 1, border_radius=8)

        # Player name
        name_surf = r.fonts.stat.render(player.name, True, (240, 225, 185))
        screen.blit(name_surf, (panel_rect.x + 8, panel_rect.y + 4))

        # ── Giant LP number ───────────────────────────────────────────────
        ticks = pygame.time.get_ticks()
        lp_surf = r.fonts.large_title.render(str(lp), True, lp_color)
        if lp <= 5:
            pulse_a = int(180 + (math.sin(ticks / 180.0) + 1) * 0.5 * 75)
            lp_surf.set_alpha(pulse_a)
        lp_x = panel_rect.x + 8
        lp_y = panel_rect.y + 20
        screen.blit(lp_surf, (lp_x, lp_y))
        slash_surf = r.fonts.tiny.render("/30", True, (140, 120, 90))
        screen.blit(slash_surf, (lp_x + lp_surf.get_width() + 3,
                                  lp_y + lp_surf.get_height() - slash_surf.get_height()))

        # ── Large golden coins ────────────────────────────────────────────
        coin_r   = 8
        coin_gap = coin_r * 2 + 4
        gem_x    = panel_rect.x + 8
        gem_y    = panel_rect.y + 58
        show_coins = min(player.coins, 10)
        for i in range(show_coins):
            gx = gem_x + i * coin_gap + coin_r
            gy = gem_y + coin_r
            pygame.draw.circle(screen, (0, 0, 0),          (gx + 1, gy + 1), coin_r)
            pygame.draw.circle(screen, (180, 130,  0),     (gx, gy),          coin_r)
            pygame.draw.circle(screen, (255, 215,  0),     (gx, gy),          coin_r - 2)
            pygame.draw.circle(screen, (255, 245, 140),    (gx - 2, gy - 2),  max(1, coin_r // 3))
            pygame.draw.circle(screen, (120,  80,  0),     (gx, gy),          coin_r, 1)
        if player.coins > 10:
            more = r.fonts.small.render(f"+{player.coins - 10}", True, COLOR_COIN_GOLD)
            screen.blit(more, (gem_x + 10 * coin_gap + 3, gem_y))
        elif player.coins == 0:
            empty = r.fonts.tiny.render("No coins", True, (90, 80, 60))
            screen.blit(empty, (gem_x, gem_y + coin_r - empty.get_height() // 2))

        # ── GY count (deck shown as visual pile elsewhere) ────────────────
        grave_txt = r.fonts.tiny.render(f"GY:{len(player.graveyard)}", True, COLOR_TEXT_DIM)
        right_x   = SCREEN_WIDTH - 88 + sx
        if bottom:
            screen.blit(grave_txt, (right_x, SCREEN_HEIGHT - 22 + sy))
        else:
            screen.blit(grave_txt, (right_x, 34 + sy))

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

            # --- Per-unit animation: attack lunge ---
            ua = self._unit_anims.get(id(unit))
            if ua and ua["type"] == "attack":
                progress = 1.0 - ua["timer"] / ua["max"]
                lunge = int(math.sin(progress * math.pi) * 20)
                y += -lunge if is_player else lunge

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

            hover = is_player and self.mode == "field" and i == self.field_cursor and e.phase == Phase.ACTIVATE

            # Draw card using the unified renderer (TCG frame + art + stats)
            r.draw_card(unit, x, y, w=FIELD_CARD_W, h=FIELD_CARD_H, surface=screen)

            # Activated-this-turn: dark wash overlay to signal "spent"
            if unit.activated_this_turn:
                dim = pygame.Surface((FIELD_CARD_W, FIELD_CARD_H), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 120))
                screen.blit(dim, (x, y))

            # Defending badge — pill at card bottom
            if unit.is_defending:
                shd_txt = r.fonts.tiny.render("DEF", True, (140, 210, 255))
                shd_bw  = shd_txt.get_width() + 8
                shd_bh  = shd_txt.get_height() + 3
                shd_bx  = x + FIELD_CARD_W // 2 - shd_bw // 2
                shd_by  = y + FIELD_CARD_H - shd_bh - 2
                draw_rect_alpha(screen, (10, 30, 90, 200),
                                (shd_bx, shd_by, shd_bw, shd_bh), border_radius=4)
                screen.blit(shd_txt, (shd_bx + 4, shd_by + 1))

            # Status-effect indicator dots along bottom edge
            if unit.status_effects:
                dot_x = x + 3
                for se in unit.status_effects:
                    dot_c = ((200, 200, 50) if se.name == "PARALYZED"
                             else ((100, 200, 50) if se.name == "POISONED"
                                   else (255, 100, 30)))
                    pygame.draw.circle(screen, dot_c, (dot_x + 3, y + FIELD_CARD_H - 5), 3)
                    dot_x += 8

            # Aura rings drawn on top of card for better visibility
            if is_selected_target:
                _draw_aura(screen, card_rect, COLOR_AURA_SELECTED, self.anim_timer)
            elif is_cursor_target:
                _draw_aura(screen, card_rect, COLOR_AURA_CURSOR, self.anim_timer)
            elif is_valid_target:
                _draw_aura(screen, card_rect, COLOR_AURA_VALID, self.anim_timer)

            if hover and not self.selecting_targets:
                _draw_aura(screen, card_rect, COLOR_AURA_CURSOR, self.anim_timer)
                marker = r.fonts.tiny.render("▼", True, (255, 215, 60))
                screen.blit(marker, (x + FIELD_CARD_W // 2 - marker.get_width() // 2, y - 13))

            if in_target_mode and is_cursor_target:
                lbl = r.fonts.tiny.render("TARGET", True, (255, 100, 100))
                screen.blit(lbl, (x + FIELD_CARD_W // 2 - lbl.get_width() // 2, y - 14))

            # --- Per-unit animation overlays ---
            if ua:
                progress = 1.0 - ua["timer"] / ua["max"]
                cx_u = card_rect.centerx
                cy_u = card_rect.centery
                if ua["type"] == "defend":
                    # Expanding blue shield ring
                    ring_r = int(FIELD_CARD_W // 2 + progress * 22)
                    alpha = int((1.0 - progress) * 210)
                    ring_surf = pygame.Surface((ring_r * 2 + 6, ring_r * 2 + 6), pygame.SRCALPHA)
                    pygame.draw.circle(ring_surf, (80, 160, 255, alpha),
                                       (ring_r + 3, ring_r + 3), ring_r, 3)
                    screen.blit(ring_surf, (cx_u - ring_r - 3, cy_u - ring_r - 3))
                elif ua["type"] == "ability":
                    # Expanding gold pulse ring + inner glow
                    ring_r = int(FIELD_CARD_W // 2 + progress * 20)
                    alpha = int((1.0 - progress) * 220)
                    ring_surf = pygame.Surface((ring_r * 2 + 6, ring_r * 2 + 6), pygame.SRCALPHA)
                    pygame.draw.circle(ring_surf, (220, 190, 60, alpha),
                                       (ring_r + 3, ring_r + 3), ring_r, 3)
                    screen.blit(ring_surf, (cx_u - ring_r - 3, cy_u - ring_r - 3))
                    # Small inner sparkle cross at peak
                    if progress < 0.5:
                        sp_alpha = int(progress * 2 * 180)
                        for dx2, dy2 in ((0, -8), (0, 8), (-8, 0), (8, 0)):
                            pygame.draw.circle(screen, (255, 230, 100),
                                               (cx_u + dx2, cy_u + dy2), 2)
                elif ua["type"] == "attack":
                    # Orange flash at card centre peaking mid-lunge
                    peak = (0.5 - abs(progress - 0.5)) * 2   # 0→1→0
                    flash_alpha = int(peak * 180)
                    flash_surf = pygame.Surface((FIELD_CARD_W, FIELD_CARD_H), pygame.SRCALPHA)
                    flash_surf.fill((255, 120, 40, flash_alpha))
                    screen.blit(flash_surf, card_rect.topleft)
                    # Slash mark pointing forward
                    if peak > 0.2:
                        slash_col = (255, 200, 80)
                        end_y = cy_u - 16 if is_player else cy_u + 16
                        pygame.draw.line(screen, slash_col,
                                         (cx_u - 7, cy_u + (8 if is_player else -8)),
                                         (cx_u + 7, end_y), 2)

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
                # Calculate attacker position
                attacker_idx = self.field_cursor
                attacker_x = start_x + attacker_idx * spacing + sx + FIELD_CARD_W // 2
                attacker_y = y_base + sy + FIELD_CARD_H // 2

                # Target position (Top Center)
                tx, ty = SCREEN_WIDTH // 2, 80
                
                # Draw Targeting Arrow
                arrow_color = (255, 60, 60)
                pygame.draw.line(screen, arrow_color, (attacker_x, attacker_y), (tx, ty), 4)
                
                # Draw Arrow Head
                angle = math.atan2(ty - attacker_y, tx - attacker_x)
                head_len = 20
                h1 = (tx - head_len * math.cos(angle - math.pi/6), ty - head_len * math.sin(angle - math.pi/6))
                h2 = (tx - head_len * math.cos(angle + math.pi/6), ty - head_len * math.sin(angle + math.pi/6))
                pygame.draw.polygon(screen, arrow_color, [(tx, ty), h1, h2])

                # Draw Direct Attack Reticle
                t2 = self.anim_timer / 150.0
                pulse = (math.sin(t2) + 1) * 0.5
                radius = 25 + pulse * 5
                
                # Outer ring
                pygame.draw.circle(screen, (255, 50, 50), (tx, ty), int(radius), 3)
                # Inner crosshair
                pygame.draw.line(screen, (255, 50, 50), (tx - radius, ty), (tx + radius, ty), 2)
                pygame.draw.line(screen, (255, 50, 50), (tx, ty - radius), (tx, ty + radius), 2)
                # Center dot
                pygame.draw.circle(screen, (255, 255, 255), (tx, ty), 6)

                # Text Banner
                txt_col = (255, 200, 200)
                txt = r.fonts.small.render("DIRECT ATTACK", True, txt_col)
                txt_rect = txt.get_rect(center=(tx, ty - 45))

                bg_rect = txt_rect.inflate(20, 10)
                draw_rect_alpha(screen, (180, 20, 20, 200), bg_rect, border_radius=8)
                pygame.draw.rect(screen, (255, 100, 100), bg_rect, 2, border_radius=8)
                screen.blit(txt, txt_rect)

        # Effect damage reticle: shown when a "target_damage" choice targets the opponent player
        if self.selecting_targets and not is_player:
            if (self.target_cursor < len(self.valid_target_indices)
                    and self.valid_target_indices[self.target_cursor] == -1):
                tx, ty = SCREEN_WIDTH // 2, 80
                t2 = self.anim_timer / 150.0
                pulse = (math.sin(t2) + 1) * 0.5
                radius = int(25 + pulse * 5)
                pygame.draw.circle(screen, (255, 50, 50), (tx, ty), radius, 3)
                pygame.draw.line(screen, (255, 50, 50), (tx - radius, ty), (tx + radius, ty), 2)
                pygame.draw.line(screen, (255, 50, 50), (tx, ty - radius), (tx, ty + radius), 2)
                pygame.draw.circle(screen, (255, 255, 255), (tx, ty), 6)
                lbl = r.fonts.small.render("DEAL DAMAGE", True, (255, 200, 200))
                lbl_rect = lbl.get_rect(center=(tx, ty - 45))
                bg_rect = lbl_rect.inflate(20, 10)
                draw_rect_alpha(screen, (180, 20, 20, 200), bg_rect, border_radius=8)
                pygame.draw.rect(screen, (255, 100, 100), bg_rect, 2, border_radius=8)
                screen.blit(lbl, lbl_rect)

    def _mini_card_surf(self, r, card, w, h):
        """Render a mini hand-card to a surface using the same style as _draw_hand."""
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        sx_scale = w / MINI_W
        sy_scale = h / MINI_H

        bg = (45, 40, 55)
        pygame.draw.rect(surf, bg, (0, 0, w, h), border_radius=5)
        pygame.draw.rect(surf, (100, 90, 60), (0, 0, w, h), 2, border_radius=5)

        cost_cx = int(13 * sx_scale)
        cost_cy = int(13 * sy_scale)
        gem_r = max(4, int(10 * min(sx_scale, sy_scale)))
        pygame.draw.circle(surf, (0, 0, 0), (cost_cx + 1, cost_cy + 1), gem_r)
        pygame.draw.circle(surf, COLOR_MANA_GEM, (cost_cx, cost_cy), gem_r)
        pygame.draw.circle(surf, (255, 240, 150), (cost_cx - 2, cost_cy - 2), max(2, gem_r // 2))
        cost_s = r.fonts.stat.render(str(card.cost), True, (255, 255, 255))
        surf.blit(cost_s, (cost_cx - cost_s.get_width() // 2, cost_cy - cost_s.get_height() // 2))

        name = card.name[:9] + ".." if len(card.name) > 10 else card.name
        surf.blit(r.fonts.tiny.render(name, True, (220, 220, 220)), (int(22 * sx_scale), int(5 * sy_scale)))

        type_colors = {"UNIT": (150, 80, 80), "SUPPORT": (80, 150, 150), "RELIC": (150, 120, 50)}
        art_color = type_colors.get(card.card_type.name, (80, 80, 80))
        art_x, art_y = int(4 * sx_scale), int(22 * sy_scale)
        art_w, art_h = w - int(8 * sx_scale), int(30 * sy_scale)
        pygame.draw.rect(surf, art_color, (art_x, art_y, art_w, art_h), border_radius=2)

        type_txt = r.fonts.tiny.render(card.card_type.name, True, (200, 200, 200))
        surf.blit(type_txt, (w // 2 - type_txt.get_width() // 2, int(54 * sy_scale)))

        if card.card_type.name == "UNIT":
            atk_txt = r.fonts.tiny.render(f"{card.base_attack}", True, COLOR_ATK_RED)
            def_txt = r.fonts.tiny.render(f"{card.base_defense}", True, COLOR_DEF_BLUE)
            slash = r.fonts.tiny.render("/", True, COLOR_TEXT_DIM)
            bx, by = int(6 * sx_scale), h - int(16 * sy_scale)
            surf.blit(atk_txt, (bx, by))
            surf.blit(slash, (bx + atk_txt.get_width(), by))
            surf.blit(def_txt, (bx + atk_txt.get_width() + slash.get_width() + 2, by))

        return surf

    def _draw_hand(self, screen, r, hand, y_base, is_player, sx, sy):
        count = len(hand)
        if count == 0:
            return
        spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2

        # Skip cards still waiting in the deal queue or currently flying
        _pending_ids = {
            id(entry["card"]) for entry in self._pending_draw_anims
            if entry.get("for") == "player" and entry["card"] is not None
        }
        animating = {id(a.card) for a in self._card_anims if a.type == "draw_initial"} | _pending_ids

        for i, card in enumerate(hand):
            if id(card) in animating:
                continue
            x = start_x + i * spacing + sx
            y = y_base + sy
            hover = is_player and i == self.hand_cursor and self.engine.phase == Phase.DEVELOP
            if hover:
                y -= 14

            # Use standard draw_card() for consistent rendering (art, name, cost, stats)
            r.draw_card(card, x, y, MINI_W, MINI_H, hover=hover, surface=screen)

            # Dim un-affordable cards
            if is_player and self.engine.players[0].coins < card.cost:
                dim = pygame.Surface((MINI_W, MINI_H), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 90))
                screen.blit(dim, (x, y))

            if hover and is_player:
                self._draw_hand_tooltip(screen, r, card, x, y)

    # Short prefix per trigger type for the compact hover tooltip
    _TRIGGER_SHORT = {
        "ATTACK": "Atk", "DEFEND": "Def", "ABILITY": "Abil", "GRUDGE": "Grudge",
        "RUSH": "Rush", "SURVIVOR": "Surv", "LOOT": "Loot", "ENTER": "Enter",
        "DEATH": "Death", "HARVEST": "Harv", "CLOSURE": "EndPh",
        "START_TURN": "TurnSt", "RELIC": "Relic", "NONE": "",
    }

    def _draw_hand_tooltip(self, screen, r, card, cx, cy):
        tip_w, tip_h = 230, 80
        tip_x = max(5, min(cx - tip_w // 2 + MINI_W // 2, SCREEN_WIDTH - tip_w - 5))
        tip_y = cy - tip_h - 6
        draw_rect_alpha(screen, (0, 0, 0, 235), (tip_x, tip_y, tip_w, tip_h), border_radius=7)
        pygame.draw.rect(screen, (120, 100, 60), (tip_x, tip_y, tip_w, tip_h), 1, border_radius=7)

        screen.blit(r.fonts.small.render(card.name, True, COLOR_TEXT), (tip_x + 6, tip_y + 4))

        # Build effect lines with trigger labels
        eff_lines = []
        if hasattr(card, "passives") and card.passives:
            eff_lines.append(", ".join(p.name.replace("_", " ").title() for p in card.passives))
        if hasattr(card, "effects") and card.effects:
            for ef in card.effects[:3]:
                if hasattr(ef, "description") and ef.description:
                    t_name = getattr(getattr(ef, "trigger", None), "name", "NONE")
                    short  = self._TRIGGER_SHORT.get(t_name, "")
                    prefix = f"[{short}] " if short else ""
                    eff_lines.append((prefix + ef.description)[:42])

        ly = tip_y + 22
        for line in eff_lines[:2]:
            screen.blit(r.fonts.tiny.render(line, True, COLOR_TEXT_DIM), (tip_x + 6, ly))
            ly += 13

        stat_line = f"Cost: {card.cost}"
        if card.card_type.name == "UNIT":
            stat_line += f"  ATK: {card.base_attack}  DEF: {card.base_defense}"
        screen.blit(r.fonts.tiny.render(stat_line, True, COLOR_COIN_GOLD), (tip_x + 6, tip_y + 52))
        screen.blit(r.fonts.tiny.render("Click / Enter: View Card", True, (120, 110, 80)), (tip_x + 6, tip_y + 66))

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
            color = COLOR_HIGHLIGHT if is_active else COLOR_PHASE_DIM
            name = PHASE_NAMES.get(ph, "?")
            txt = r.fonts.tiny.render(name, True, color)
            screen.blit(txt, (px + seg_w // 2 - txt.get_width() // 2, bar_y + 5))
            if is_active:
                pygame.draw.rect(screen, COLOR_HIGHLIGHT, (px + 5, bar_y + bar_h - 3, seg_w - 10, 2))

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
        pygame.draw.rect(screen, COLOR_HIGHLIGHT, (btn_x, btn_y, btn_w, btn_h), 1, border_radius=14)

        txt = r.fonts.tiny.render(label, True, (200, 230, 255))
        screen.blit(txt, (btn_x + btn_w // 2 - txt.get_width() // 2, btn_y + 7))
        key_txt = r.fonts.tiny.render("[Space]", True, (100, 150, 180))
        screen.blit(key_txt, (btn_x + btn_w // 2 - key_txt.get_width() // 2, btn_y + btn_h + 2))

    def _draw_event_popup(self, screen, r):
        popup = self.event_popup
        if not popup:
            return
        # Opponent events: show action in the same banner area as "thinking…"
        if popup.get("ai"):
            msg = popup["lines"][0] if popup["lines"] else ""
            if not msg:
                return
            anim   = popup.get("anim", "info")
            color  = EVENT_ANIM_COLORS.get(anim, (200, 180, 140))
            # Fade in for first 10 frames, full for mid, fade out for last 10
            t = self.popup_min_timer   # 60 → 0
            if t > 50:
                alpha = int((60 - t) / 10.0 * 255)
            elif t < 10:
                alpha = int(t / 10.0 * 255)
            else:
                alpha = 255
            alpha = max(0, min(255, alpha))
            surf = r.fonts.stat.render(msg[:55], True, color)
            surf.set_alpha(alpha)
            tx = SCREEN_WIDTH // 2 - surf.get_width() // 2
            ty = OPP_FIELD_Y - 26
            bg_alpha = int(alpha * 0.55)
            draw_rect_alpha(screen, (0, 0, 0, bg_alpha),
                            (tx - 10, ty - 4, surf.get_width() + 20, surf.get_height() + 8),
                            border_radius=6)
            screen.blit(surf, (tx, ty))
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

    def _draw_field_relics(self, screen, r, relics, relic_y, sx, sy):
        """Draw the relic zone using proper TCG portrait cards (63.5 × 88.9 mm ratio)."""
        if not relics:
            return
        count = len(relics)
        spacing = min(RELIC_FIELD_W + 8, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2
        for i, relic in enumerate(relics):
            x = start_x + i * spacing + sx
            y = relic_y + sy
            r.draw_card(relic, x, y, w=RELIC_FIELD_W, h=RELIC_FIELD_H, surface=screen)

    def _draw_combat_log(self, screen, r):
        if not self.engine.combat_log:
            return
        log_x, log_y = SCREEN_WIDTH - 220, DIVIDER_Y + 20

        # Gate log visibility to the currently playing animation's log entry.
        # This ensures the displayed text always matches what is on screen.
        log_index = None
        if self._current_anim is not None:
            log_index = self._current_anim.get("log_index")
        if log_index is not None:
            # Show only messages up to and including the one tied to this anim.
            visible_log = self.engine.combat_log[: log_index + 1]
        else:
            visible_log = self.engine.combat_log

        draw_rect_alpha(screen, (0, 0, 0, 140), (log_x - 5, log_y - 2, 220, 95), border_radius=4)
        visible = visible_log[-6:]
        for i, msg in enumerate(visible):
            # Highlight the newest (current) entry while an animation is playing.
            col = (235, 218, 175) if (i == len(visible) - 1 and self._current_anim is not None) else COLOR_TEXT_DIM
            txt = r.fonts.tiny.render(msg[:38], True, col)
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

    def _draw_inspect_overlay(self, screen, r):
        """Full-screen card zoom for inspection — no actions, just read the card."""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        screen.blit(overlay, (0, 0))

        card = self._inspect_card
        cw, ch = CARD_WIDTH * 2, CARD_HEIGHT * 2
        cx = SCREEN_WIDTH // 2 - cw // 2
        cy = SCREEN_HEIGHT // 2 - ch // 2 - 10
        r.draw_card(card, cx, cy, w=cw, h=ch, show_rarity=True)

        # Dismiss hint bar below card
        hint_y = cy + ch + 10
        hint = r.fonts.stat.render("[B] / [Esc] — Close", True, (200, 180, 140))
        draw_rect_alpha(screen, (0, 0, 0, 160),
                        (SCREEN_WIDTH // 2 - hint.get_width() // 2 - 12, hint_y - 4,
                         hint.get_width() + 24, hint.get_height() + 8), border_radius=5)
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, hint_y))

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
        pygame.draw.rect(screen, COLOR_BORDER_GOLD, (popup_x, popup_y, popup_w, popup_h), 2, border_radius=8)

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
        pygame.draw.polygon(screen, COLOR_BORDER_GOLD,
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
        if sw > 0 and sh > 0:
            scaled = pygame.transform.smoothscale(title, (sw, sh))
            screen.blit(scaled, (SCREEN_WIDTH // 2 - sw // 2, SCREEN_HEIGHT // 2 - sh // 2 - 30))

        hint = r.fonts.small.render("Press A to continue", True, COLOR_TEXT_DIM)
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT // 2 + 40))

    def _draw_controls_hint(self, screen, r, phase):
        if phase == Phase.DEVELOP:
            txt = "Click card / D-Pad: Browse | A: View | Space: End Deploy"
        elif phase == Phase.ACTIVATE:
            if self.mode == "target":
                txt = "Click unit / D-Pad: Target | A: Confirm | B: Cancel"
            elif self.selecting_targets:
                txt = "Click / D-Pad: Select | A: Pick | B: Undo | Start: Confirm"
            else:
                txt = "Click unit / D-Pad | A: Actions | Space: End Turn"
        else:
            txt = ""
        if txt:
            surf = r.fonts.tiny.render(txt, True, COLOR_TEXT_DIM)
            bg_w = surf.get_width() + 16
            draw_rect_alpha(screen, (0, 0, 0, 100),
                            (SCREEN_WIDTH // 2 - bg_w // 2, SCREEN_HEIGHT - 16, bg_w, 14), border_radius=4)
            screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, SCREEN_HEIGHT - 14))
