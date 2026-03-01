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
COLOR_BOARD_BOT = (28, 18, 8)
COLOR_FIELD_LINE = (80, 60, 40)
COLOR_LP_GREEN = (80, 200, 80)
COLOR_LP_RED = (200, 80, 80)
COLOR_PHASE_DIM = (55, 42, 22)
COLOR_POPUP_BG = (42, 28, 12, 235)

EVENT_ANIM_COLORS = {
    "combat":    (220,  60,  60),
    "deploy":    (100, 200, 100),
    "defend":    (180, 145,  60),
    "poison":    ( 90, 160,  60),
    "burn":      (230, 130,  30),
    "heal":      ( 60, 220, 110),
    "resurrect": ( 80, 255, 180),
    "ability":   (220, 180,  50),
    "sacrifice": (180,  30,  80),
    "damage":    (255,  80,  40),
    "draw_card": (210, 175,  80),
    "coin":      (255, 210,  50),
    "buff":      (255, 220, 100),
    "discard":   (160, 100,  60),
    "token":     (130, 220, 120),
    "phase":     (180, 170, 120),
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
    "token":     "TOKEN",
    "phase":     "PHASE",
    "info":      "EVENT",
}

def _mframes(frames):
    return anim_frames(frames, MATCH_SPEED_MULTIPLIER)


def _mticks():
    return anim_ticks(MATCH_SPEED_MULTIPLIER)


COLLECT_PHASE_FRAMES = _mframes(60)
AI_TURN_START_DELAY_FRAMES = _mframes(20)
AI_ACTION_COOLDOWN_FRAMES = _mframes(8)
SETUP_SHUFFLE_FRAMES = _mframes(90)
SETUP_DEAL_STAGGER_FRAMES = _mframes(9)
YOUR_TURN_BANNER_FRAMES = _mframes(120)
EVENT_POPUP_BASE_FRAMES = _mframes(60)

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
    pool = [c for c in ALL_CARDS if c.card_type != CardType.RELIC and c.rarity in (Rarity.COMMON, Rarity.RARE)]
    if len(pool) < 30:
        pool = [c for c in ALL_CARDS if c.card_type != CardType.RELIC]
    if not pool:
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
                s.set_at((x, y), (180, 145, 60, a))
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
                s.set_at((x, y), (70, 160, 50, random.randint(130, 220)))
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
        speed = MATCH_SPEED_MULTIPLIER
        self.x += self.vx * speed
        self.y += self.vy * speed
        self.vy += 0.04 * speed
        self.vx *= 0.98 ** speed
        self.life -= speed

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

    __slots__ = (
        'type', 'card', 'sx', 'sy', 'ex', 'ey', 'timer', 'max_timer', 'angle',
        'arc', 'scale_start', 'scale_end', 'priority', 'hide_field_on_end'
    )

    def __init__(self, anim_type, card, start, end, duration=28, arc=True,
                 scale_start=1.0, scale_end=1.0, priority=5, hide_field_on_end=False):
        self.type = anim_type   # "play" | "draw" | "draw_opp" | "destroy" | "grave_to_field" | "field_to_grave" | "field_to_hand"
        self.card = card
        self.sx, self.sy = start
        self.ex, self.ey = end
        duration = _mframes(duration)
        self.timer = duration
        self.max_timer = duration
        self.angle = 0.0
        self.arc = arc          # follow an arced (parabolic) path
        self.scale_start = scale_start
        self.scale_end = scale_end
        self.priority = priority  # lower = drawn first (behind)
        self.hide_field_on_end = hide_field_on_end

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
        speed = MATCH_SPEED_MULTIPLIER
        self.y += self.vy * speed
        self.vy *= 0.96 ** speed  # decelerate
        self.life -= speed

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
        self.browse_zone = 0        # 0=player_hand, 1=player_field, 2=opp_field
        self._opp_field_cursor = 0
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
        self.target_max_count = 1
        self.target_min_count = 1
        self.target_callback = None

        self.end_phase_btn_rect = pygame.Rect(0, 0, 0, 0)

        self._your_turn_timer = 0    # countdown for "YOUR TURN" banner (120 frames = 2 sec)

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
        self._ai_action_cooldown = 0
        self._ai_phase_marker = None
        self._collect_phase_timer = 0
        self._opening_collect_pending = False

        # Flying-card cosmetic animations (multiple can run concurrently)
        self._card_anims: list = []
        self._hidden_field_cards: set = set()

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
        self._own_target_count: int = 1
        self._own_target_min_count: int = 1
        self._own_target_selected: list = []
        self.own_target_callback = None

        # Hand selection (discard choices)
        self.selecting_hand_targets: bool = False
        self.hand_target_cursor: int = 0
        self.hand_target_selected: list = []
        self.hand_target_count: int = 0
        self.hand_target_min_count: int = 1
        self.hand_target_callback = None
        self.hand_target_prompt: str = ""
        self.hand_target_up_to: bool = False   # True = confirm with B (up-to-N)

    def _qol(self, key, default=None):
        settings = getattr(self.game, "qol_settings", {})
        if isinstance(settings, dict):
            return settings.get(key, default)
        return default

    def _reduced_motion(self):
        return bool(self._qol("reduced_motion", False))

    def _fx_count(self, base):
        if self._reduced_motion():
            return max(2, int(base * 0.45))
        return base

    def start_match(self, player_deck_templates, opp_name=None, is_npc=False, npc_ref=None, opponent_deck=None):
        self.engine = MatchEngine()
        self.opp_name = opp_name or random.choice(OPP_NAMES)
        self.is_npc_duel = is_npc
        self.npc_ref = npc_ref
        settings = getattr(self.game, "qol_settings", {})
        self._sound.set_sfx_vol(settings.get("sfx_volume", 0.55))
        self._sound.set_music_vol(settings.get("music_volume", 0.55))
        
        if opponent_deck:
            ai_deck = list(opponent_deck)
        elif npc_ref and getattr(npc_ref, "deck", None) and len(npc_ref.deck) >= 10:
            ai_deck = list(npc_ref.deck)
        else:
            ai_deck = build_ai_deck()
            
        self.engine.setup(player_deck_templates, ai_deck, "You", self.opp_name)
        self.ai = MatchAI(self.engine, 1)
        self.hand_cursor = 0
        self.field_cursor = 0
        self.target_cursor = 0
        self.mode = "hand"
        self.browse_zone = 0
        self._opp_field_cursor = 0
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
        self._ai_action_cooldown = 0
        self._ai_phase_marker = None
        self._collect_phase_timer = 0
        self._opening_collect_pending = True
        self._card_anims = []
        self._hidden_field_cards = set()
        self._floating_texts = []
        self._deck_gallery = None
        self._awaiting_choice = False
        self._unit_anims = {}   # id(unit) → {"type": str, "timer": int, "max": int}
        self._shuffle_timer_p = SETUP_SHUFFLE_FRAMES
        self._shuffle_timer_o = SETUP_SHUFFLE_FRAMES
        self._pending_draw_anims = []  # queued delayed card anims for setup deal
        self._inspect_card = None    # card being zoomed/inspected
        self._your_turn_timer = 0
        self.selecting_own_targets = False
        self.valid_own_target_cards = []
        self.own_target_cursor = 0
        self._own_target_count = 1
        self._own_target_min_count = 1
        self._own_target_selected = []
        self.own_target_callback = None
        self.selecting_hand_targets = False
        self.hand_target_cursor = 0
        self.hand_target_selected = []
        self.hand_target_count = 0
        self.hand_target_min_count = 1
        self.hand_target_callback = None
        self.hand_target_prompt = ""
        self.hand_target_up_to = False
        # Queue cosmetic draw animations for initial hand
        self._queue_initial_draw_anims()
        self._trigger_event_anim("phase", duration=40, sound="phase_change", label="YOUR COLLECT")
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
            # Fall through to inspect for field/hand clicks during DEVELOP phase

        # --- ACTIVATE phase: click a player field unit to open action popup ---
        if e.phase == Phase.ACTIVATE and e.active_player_idx == 0 and self.mode != "target":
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

        # Check zones in priority order (field, hand)
        if _check_field(opp.field_units, OPP_FIELD_Y):
            self._sound.play("inspect")
            return
        if _check_field(p.field_units, PLAYER_FIELD_Y):
            self._sound.play("inspect")
            return

        # Player hand (when NOT already handled by DEVELOP phase preview)
        hand = p.hand
        if hand:
            sp  = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(len(hand), 1))
            sx0 = (SCREEN_WIDTH - len(hand) * sp) // 2
            for i, card in enumerate(hand):
                if pygame.Rect(sx0 + i * sp, HAND_Y, MINI_W, MINI_H).collidepoint(pos):
                    self._inspect_card = card
                    self._sound.play("inspect")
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

        self.anim_timer += MATCH_SPEED_MULTIPLIER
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
        if self._your_turn_timer > 0:
            self._your_turn_timer -= 1
        if self._collect_phase_timer > 0:
            self._collect_phase_timer -= 1
            return

        # Opening turn starts in COLLECT: resolve it only after initial hand deal visuals finish.
        if self._opening_collect_pending and e.active_player_idx == 0 and e.phase == Phase.COLLECT:
            if self._shuffle_timer_p > 0 or self._shuffle_timer_o > 0:
                return
            if self._pending_draw_anims or self._card_anims:
                return
            prev_hand = len(e.players[0].hand)
            prev_coins = e.players[0].coins
            self._run_engine_step(e.do_collect_phase)
            self._animate_collect_phase(0, prev_hand, prev_coins)
            self._opening_collect_pending = False
            self._trigger_event_anim("phase", duration=22, sound="phase_change", label="YOUR DEPLOY")
            return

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

        # B/ESC skips the current animation (and drains the queue)
        if self._current_anim is not None:
            if inp["cancel"]:
                self._current_anim = None
                self._anim_queue.clear()
            return

        # Keep game-state interactions serialized while card transitions are flying.
        if self._card_anims or self._pending_draw_anims:
            if inp["cancel"]:
                self._card_anims.clear()
                self._pending_draw_anims.clear()
                self._hidden_field_cards.clear()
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
                        if getattr(g, "qol_settings", {}).get("auto_save_after_duels", False):
                            try:
                                from systems.save_system import save_game
                                save_game(g)
                                g.dialogue_lines.append("Progress auto-saved.")
                            except Exception:
                                pass
                        g.state = STATE_DIALOGUE
            return

        if e.active_player_idx == 1:
            # Phase banners for opponent side.
            if self._ai_phase_marker != e.phase:
                self._ai_phase_marker = e.phase
                if e.phase == Phase.DEVELOP:
                    self._trigger_event_anim("phase", duration=28, sound="phase_change",
                                             label=f"{self.opp_name.upper()} DEPLOY")
                elif e.phase == Phase.ACTIVATE:
                    self._trigger_event_anim("phase", duration=28, sound="phase_change",
                                             label=f"{self.opp_name.upper()} BATTLE")

            # Keep AI strictly stepwise: wait until all visuals from prior step finish.
            if self._card_anims or self._pending_draw_anims:
                return
            if self._ai_action_cooldown > 0:
                self._ai_action_cooldown -= 1
                return

            # Brief wind-up before the first action of the AI turn.
            self._ai_pre_delay += 1
            if self._ai_pre_delay < AI_TURN_START_DELAY_FRAMES:
                return
            # Snapshot opponent state so we can diff after the action
            opp = e.players[1]
            opp_defending_ids = {id(u) for u in opp.field_units if u.is_defending}
            opp_activated_ids = {id(u) for u in opp.field_units if u.activated_this_turn}
            # Snapshot player state to detect collect-phase draw/coins after AI turn ends
            prev_p_hand  = len(e.players[0].hand)
            prev_p_coins = e.players[0].coins

            prev_len  = len(e.combat_log)
            turn_over = self._run_engine_step(self.ai.take_one_action)

            # --- Per-unit animations inferred from state diff ---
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
                    if is_attack_action:
                        self._queue_unit_anim(
                            u, "attack", 34,
                            target_pos=(SCREEN_WIDTH // 2, PLAYER_FIELD_Y + FIELD_CARD_H // 2),
                            return_to_origin=True,
                        )
                    else:
                        self._queue_unit_anim(u, "ability", 40)

            # Animate player collect phase (runs when AI's turn ends)
            if turn_over and not e.game_over:
                self._ai_phase_marker = None
                self._trigger_event_anim("phase", duration=22, sound="phase_change",
                                         label=f"{self.opp_name.upper()} END")
                self._animate_collect_phase(0, prev_p_hand, prev_p_coins)

            if turn_over:
                self._ai_pre_delay = 0   # reset for the next AI turn
                self._your_turn_timer = YOUR_TURN_BANNER_FRAMES
                self._sound.play("your_turn")
            else:
                self._ai_action_cooldown = AI_ACTION_COOLDOWN_FRAMES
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

    # ---------------------------------------------------------------
    # BROWSE ZONE HELPERS
    # ---------------------------------------------------------------
    def _zone_cards(self):
        """Return the card list for the current browse zone."""
        e = self.engine
        if not e:
            return []
        if self.browse_zone == 0:
            return e.players[0].hand
        if self.browse_zone == 1:
            return e.players[0].field_units
        if self.browse_zone == 2:
            return e.players[1].field_units
        return []

    def _zone_cursor(self):
        if self.browse_zone == 0:
            return self.hand_cursor
        if self.browse_zone == 1:
            return self.field_cursor
        return self._opp_field_cursor

    def _set_zone_cursor(self, val):
        if self.browse_zone == 0:
            self.hand_cursor = val
        elif self.browse_zone == 1:
            self.field_cursor = val
        else:
            self._opp_field_cursor = val

    def _navigate_zone(self, dy):
        """dy=-1 → up toward opponent (zone 0→1→2); dy=+1 → down toward player."""
        self.browse_zone = max(0, min(2, self.browse_zone + (-dy)))
        cards = self._zone_cards()
        if cards:
            self._set_zone_cursor(max(0, min(len(cards) - 1, self._zone_cursor())))
        self._sound.play("select")

    # ---------------------------------------------------------------
    # DEVELOP PHASE
    # ---------------------------------------------------------------
    def _handle_develop(self, inp, p):
        e = self.engine

        if inp["start"]:
            e.end_develop()
            self._sound.play("phase_change")
            self._trigger_event_anim("phase", duration=22, sound="phase_change", label="YOUR BATTLE")
            self._floating_texts.append(FloatingText(
                "→ ACTIVATE", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2,
                color=(120, 200, 255), life=70, vy=-0.25, font_size='stat'))
            self.mode = "hand"
            self.browse_zone = 1   # enter ACTIVATE focused on player field
            return

        # Zone navigation: dy=-1 up (toward opp), dy=+1 down (toward player)
        if inp["dy"] != 0:
            self._navigate_zone(inp["dy"])
            return

        zone_cards = self._zone_cards()

        if inp["dx"] != 0 and zone_cards:
            cur = max(0, min(len(zone_cards) - 1, self._zone_cursor() + inp["dx"]))
            self._set_zone_cursor(cur)
            self._sound.play("select")

        if inp["interact"] and zone_cards:
            cur = self._zone_cursor()
            if cur < len(zone_cards):
                card = zone_cards[cur]
                if self.browse_zone == 0:
                    # Player hand: open card preview (can play)
                    self.preview_card = card
                    self.preview_card_idx = cur
                    self._sound.play("confirm")
                else:
                    # Player/opp field: inspect only
                    self._inspect_card = card
                    self._sound.play("inspect")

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
                self._run_engine_step(lambda: e.play_card(idx))

                # Dispatch any player choice requested by an ENTER trigger effect
                self._check_and_dispatch_pending_choice()

                if self.hand_cursor >= len(p.hand):
                    self.hand_cursor = max(0, len(p.hand) - 1)
                self._sound.play("deploy")
            self.preview_card = None
            self.preview_card_idx = -1

    # ---------------------------------------------------------------
    # ACTIVATE PHASE
    # ---------------------------------------------------------------
    def _handle_activate(self, inp, p, opp):
        e = self.engine

        if inp["cancel"]:
            if self.mode == "target":
                self._sound.play("cancel")
                self.mode = "field"
                self.browse_zone = 1
                return
            # B no longer ends the activate phase — only cancels target selection
            return

        if inp["start"]:
            self._player_end_activate()
            self._sound.play("phase_change")
            self._floating_texts.append(FloatingText(
                "→ END TURN", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2,
                color=(220, 160, 80), life=70, vy=-0.25, font_size='stat'))
            self.mode = "hand"
            self.browse_zone = 0
            return

        # --- Target mode: choosing who to attack ---
        if self.mode == "target":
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
                self._sound.play("select")

            if inp["interact"]:
                sel = valid_indices[self.target_cursor] if self.target_cursor < len(valid_indices) else -1
                attacker = p.field_units[self.field_cursor] if self.field_cursor < len(p.field_units) else None
                target_pos = (SCREEN_WIDTH // 2, 80) if sel == -1 else self._field_unit_center(1, sel)
                if sel == -1:
                    result = self._run_engine_step(lambda: e.declare_attack(self.field_cursor, None))
                else:
                    result = self._run_engine_step(lambda: e.declare_attack(self.field_cursor, sel))
                if result and attacker is not None:
                    survived = not result.attacker_destroyed
                    self._queue_unit_anim(
                        attacker, "attack", 36,
                        target_pos=target_pos, return_to_origin=survived
                    )
                    self._spawn_hit_particles(target_pos[0], target_pos[1], count=16)
                if result:
                    self._on_combat_result(result)
                self.mode = "field"
                self.browse_zone = 1
                self._check_and_dispatch_pending_choice()
                self.field_cursor = min(self.field_cursor, max(0, len(p.field_units) - 1))
            return

        # --- Free browse mode (all zones) ---
        if inp["dy"] != 0:
            self._navigate_zone(inp["dy"])
            return

        zone_cards = self._zone_cards()

        if inp["dx"] != 0 and zone_cards:
            cur = max(0, min(len(zone_cards) - 1, self._zone_cursor() + inp["dx"]))
            self._set_zone_cursor(cur)
            self._sound.play("select")

        if inp["interact"] and zone_cards:
            cur = self._zone_cursor()
            if cur < len(zone_cards):
                card = zone_cards[cur]
                if self.browse_zone == 1:
                    # Player field: open action popup
                    self.mode = "field"
                    self._open_action_popup(card, cur)
                    self._sound.play("confirm")
                else:
                    # Hand or opp field: inspect
                    self._inspect_card = card
                    self._sound.play("inspect")

    def _begin_target_selection(self, valid_indices, is_opp_field=True, multi=False, callback=None, min_count=1, max_count=1):
        self.selecting_targets = True
        self.valid_target_indices = valid_indices
        self.selected_targets = []
        self.target_cursor = 0
        self.multi_select = multi
        self.target_max_count = max(1, max_count)
        self.target_min_count = max(0, min_count)
        self.target_callback = callback

    def _handle_target_selection(self, inp):
        valid = self.valid_target_indices
        if not valid:
            self._end_target_selection()
            return

        if inp["cancel"]:
            if self.selected_targets:
                self.selected_targets.pop()
            elif self.target_min_count == 0:
                if self.target_callback:
                    self._run_engine_step(lambda: self.target_callback([]))
                self._end_target_selection()
                self._check_and_dispatch_pending_choice()
            else:
                self._sound.play("cancel")
            return

        if inp["dx"] != 0:
            self.target_cursor += inp["dx"]
            self.target_cursor = max(0, min(len(valid) - 1, self.target_cursor))

        if inp["interact"]:
            idx = valid[self.target_cursor]
            if idx in self.selected_targets:
                self.selected_targets.remove(idx)
            else:
                if len(self.selected_targets) < self.target_max_count:
                    self.selected_targets.append(idx)
                if not self.multi_select:
                    if self.target_callback:
                        picked = list(self.selected_targets)
                        self._run_engine_step(lambda: self.target_callback(picked))
                    self._end_target_selection()
                    self._check_and_dispatch_pending_choice()
                    return

        if inp["start"] and self.multi_select and len(self.selected_targets) >= self.target_min_count:
            if self.target_callback:
                picked = list(self.selected_targets)
                self._run_engine_step(lambda: self.target_callback(picked))
            self._end_target_selection()
            self._check_and_dispatch_pending_choice()

    def _end_target_selection(self):
        self.selecting_targets = False
        self.selected_targets = []
        self.valid_target_indices = []
        self.target_max_count = 1
        self.target_min_count = 1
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
            opp = e.players[1]
            valid_indices = [i for i, u in enumerate(opp.field_units) if u in req.candidates]

            def _cb(selected_indices):
                chosen = [opp.field_units[i] for i in selected_indices if i < len(opp.field_units)]
                try:
                    req.callback(chosen)
                except Exception:
                    pass
                self._sound.play("ability")

            self._begin_target_selection(
                valid_indices,
                is_opp_field=True,
                multi=(req.count > 1),
                callback=_cb,
                min_count=getattr(req, "min_count", req.count),
                max_count=req.count,
            )
            self._sound.play("confirm")

        elif kind == "target_own_field":
            self.selecting_own_targets = True
            self.valid_own_target_cards = list(req.candidates)
            self.own_target_cursor = 0
            self._own_target_prompt = req.prompt
            self._own_target_count = req.count
            self._own_target_min_count = getattr(req, "min_count", req.count)
            self._own_target_selected = []
            self.own_target_callback = req.callback
            self._sound.play("confirm")

        elif kind == "target_deck":
            if req.revealed is not None:
                self._open_deck_gallery(
                    req.revealed, req.count, req.prompt, req.callback,
                    selectable=req.candidates,
                    min_count=getattr(req, "min_count", req.count),
                )
            else:
                self._open_deck_gallery(
                    req.candidates, req.count, req.prompt, req.callback,
                    min_count=getattr(req, "min_count", req.count),
                )

        elif kind == "target_reserve":
            if req.revealed is not None:
                self._open_deck_gallery(
                    req.revealed, req.count, req.prompt, req.callback,
                    selectable=req.candidates,
                    min_count=getattr(req, "min_count", req.count),
                )
            else:
                self._open_deck_gallery(
                    req.candidates, req.count, req.prompt, req.callback,
                    min_count=getattr(req, "min_count", req.count),
                )

        elif kind in ("target_hand", "discard_multi"):
            self.selecting_hand_targets = True
            self.hand_target_cursor = 0
            self.hand_target_selected = []
            self.hand_target_count = req.count
            self.hand_target_min_count = getattr(req, "min_count", req.count)
            self.hand_target_callback = req.callback
            self.hand_target_prompt = req.prompt
            self.hand_target_up_to = self.hand_target_min_count < self.hand_target_count
            self._sound.play("confirm")

        elif kind == "target_graveyard":
            self._open_deck_gallery(
                req.candidates, req.count, req.prompt, req.callback,
                min_count=getattr(req, "min_count", req.count),
            )

        elif kind == "target_damage":
            opp = e.players[1]
            unit_cands = [c for c in req.candidates if hasattr(c, 'card_type')]
            valid_units = [i for i, u in enumerate(opp.field_units) if u in unit_cands]
            can_target_player = opp in req.candidates
            valid_indices = list(valid_units)
            if can_target_player:
                valid_indices.append(-1)

            def _cb(selected_indices):
                chosen = []
                for idx in selected_indices:
                    if idx == -1:
                        chosen.append(opp)
                    elif 0 <= idx < len(opp.field_units):
                        chosen.append(opp.field_units[idx])
                try:
                    req.callback(chosen)
                except Exception:
                    pass
                self._sound.play("ability")

            self._begin_target_selection(
                valid_indices,
                is_opp_field=True,
                multi=(req.count > 1),
                callback=_cb,
                min_count=getattr(req, "min_count", req.count),
                max_count=req.count,
            )
            self._sound.play("confirm")

    def _open_deck_gallery(self, cards, count, prompt, callback, selectable=None, min_count=None):
        """Open the deck gallery popup for the player to choose among revealed cards.

        selectable: optional list of CardInstance objects the player may actually
        select.  Cards not in this set are displayed but greyed-out and cannot be
        chosen.  If None, all displayed cards are selectable.
        """
        self._deck_gallery = {
            "cards": list(cards),
            "count": count,
            "min_count": count if min_count is None else max(0, min(min_count, count)),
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
            if len(self._own_target_selected) >= self._own_target_min_count:
                callback = self.own_target_callback
                chosen = list(self._own_target_selected)
                self._end_own_target_selection()
                try:
                    if callback:
                        self._run_engine_step(lambda: callback(chosen))
                except Exception:
                    pass
                self._sound.play("ability")
                self._check_and_dispatch_pending_choice()
            elif self._own_target_selected:
                self._own_target_selected.pop()
            else:
                self._sound.play("cancel")
            return
        if inp["dx"] != 0:
            self.own_target_cursor = (self.own_target_cursor + inp["dx"]) % len(cards)
            self._sound.play("navigate")
        if inp["interact"]:
            chosen = cards[self.own_target_cursor]
            if chosen in self._own_target_selected:
                self._own_target_selected.remove(chosen)
            else:
                if len(self._own_target_selected) < self._own_target_count:
                    self._own_target_selected.append(chosen)

            if len(self._own_target_selected) >= self._own_target_count:
                callback = self.own_target_callback
                picked = list(self._own_target_selected)
                self._end_own_target_selection()
                try:
                    if callback:
                        self._run_engine_step(lambda: callback(picked))
                except Exception:
                    pass
                self._sound.play("ability")
                self._check_and_dispatch_pending_choice()
        if inp["start"] and len(self._own_target_selected) >= self._own_target_min_count:
            callback = self.own_target_callback
            picked = list(self._own_target_selected)
            self._end_own_target_selection()
            try:
                if callback:
                    self._run_engine_step(lambda: callback(picked))
            except Exception:
                pass
            self._sound.play("ability")
            self._check_and_dispatch_pending_choice()

    def _end_own_target_selection(self):
        self.selecting_own_targets = False
        self.valid_own_target_cards = []
        self.own_target_cursor = 0
        self._own_target_count = 1
        self._own_target_min_count = 1
        self._own_target_selected = []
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
            if len(self.hand_target_selected) >= self.hand_target_min_count:
                # Confirm when minimum required picks are met.
                chosen = list(self.hand_target_selected)
                callback = self.hand_target_callback
                self._end_hand_target_selection()
                try:
                    if callback:
                        self._run_engine_step(lambda: callback(chosen))
                except Exception:
                    pass
                self._sound.play("ability")
                self._check_and_dispatch_pending_choice()
            else:
                self._sound.play("cancel")
            return
        if inp["dx"] != 0:
            self.hand_target_cursor = (self.hand_target_cursor + inp["dx"]) % len(hand)
            self._sound.play("navigate")
        if inp["interact"]:
            card = hand[self.hand_target_cursor]
            if card in self.hand_target_selected:
                self.hand_target_selected.remove(card)
            else:
                if len(self.hand_target_selected) < self.hand_target_count:
                    self.hand_target_selected.append(card)
            if len(self.hand_target_selected) >= self.hand_target_count:
                chosen = list(self.hand_target_selected)
                callback = self.hand_target_callback
                self._end_hand_target_selection()
                try:
                    if callback:
                        self._run_engine_step(lambda: callback(chosen))
                except Exception:
                    pass
                self._sound.play("ability")
                self._check_and_dispatch_pending_choice()
        if inp["start"] and len(self.hand_target_selected) >= self.hand_target_min_count:
            chosen = list(self.hand_target_selected)
            callback = self.hand_target_callback
            self._end_hand_target_selection()
            try:
                if callback:
                    self._run_engine_step(lambda: callback(chosen))
            except Exception:
                pass
            self._sound.play("ability")
            self._check_and_dispatch_pending_choice()

    def _end_hand_target_selection(self):
        self.selecting_hand_targets = False
        self.hand_target_cursor = 0
        self.hand_target_selected = []
        self.hand_target_count = 0
        self.hand_target_min_count = 1
        self.hand_target_callback = None
        self.hand_target_prompt = ""
        self.hand_target_up_to = False

    # ---------------------------------------------------------------
    # DECK GALLERY POPUP
    # ---------------------------------------------------------------
    def _handle_deck_gallery(self, inp):
        gal = self._deck_gallery
        if gal is None:
            return
        cards = gal["cards"]
        min_count = gal.get("min_count", gal["count"])
        cols = 5
        if not cards:
            self._close_deck_gallery()
            return
        if inp["cancel"]:
            if len(gal["selected"]) >= min_count:
                chosen = list(gal["selected"])
                callback = gal["callback"]
                self._close_deck_gallery()
                try:
                    if callback:
                        self._run_engine_step(lambda: callback(chosen))
                except Exception:
                    pass
                self._sound.play("ability")
                self._check_and_dispatch_pending_choice()
            else:
                self._sound.play("cancel")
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
                if len(sel) < gal["count"]:
                    sel.append(card)
            if len(sel) >= gal["count"] and gal["count"] > 0:
                chosen = list(sel)
                callback = gal["callback"]
                self._close_deck_gallery()
                try:
                    if callback:
                        self._run_engine_step(lambda: callback(chosen))
                except Exception:
                    pass
                self._sound.play("ability")
                self._check_and_dispatch_pending_choice()
        if inp["start"] and len(gal["selected"]) >= min_count:
            chosen = list(gal["selected"])
            callback = gal["callback"]
            self._close_deck_gallery()
            try:
                if callback:
                    self._run_engine_step(lambda: callback(chosen))
            except Exception:
                pass
            self._sound.play("ability")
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
                self._run_engine_step(lambda: e.declare_defend(idx))
                self._sound.play("defend")
                if idx < len(e.active_player.field_units):
                    self._queue_unit_anim(e.active_player.field_units[idx], "defend", 45)
                self._close_action_popup()
                self._check_and_dispatch_pending_choice()
            elif choice == "Ability":
                if idx < len(e.active_player.field_units):
                    self._queue_unit_anim(e.active_player.field_units[idx], "ability", 40)
                self._run_engine_step(lambda: e.use_ability(idx))
                self._sound.play("ability")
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

    def _zone_anchor(self, owner_idx, zone, idx, count, card=None):
        """Return on-screen anchor for a card in a zone."""
        is_player = owner_idx == 0
        if zone == "deck":
            return _DECK_POS_PLAYER if is_player else _DECK_POS_OPP
        if zone == "hand":
            y_base = HAND_Y if is_player else OPP_HAND_Y
            spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
            start_x = (SCREEN_WIDTH - count * spacing) // 2
            return (start_x + idx * spacing + MINI_W // 2, y_base + MINI_H // 2)
        if zone == "field_units":
            y_base = PLAYER_FIELD_Y if is_player else OPP_FIELD_Y
            if self.engine:
                units = self.engine.players[owner_idx].field_units
                if card in units:
                    idx = units.index(card)
                    count = len(units)
            spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(count, 1))
            start_x = (SCREEN_WIDTH - count * spacing) // 2
            return (start_x + idx * spacing + FIELD_CARD_W // 2, y_base + FIELD_CARD_H // 2)
        if zone == "graveyard":
            return (SCREEN_WIDTH - 62, SCREEN_HEIGHT - 16) if is_player else (SCREEN_WIDTH - 62, 44)
        if zone == "reserve":
            base = _DECK_POS_PLAYER if is_player else _DECK_POS_OPP
            return (base[0] - 52, base[1] + (10 if is_player else -10))
        if zone == "oblivion":
            return (-40, SCREEN_HEIGHT // 2) if is_player else (SCREEN_WIDTH + 40, SCREEN_HEIGHT // 2)
        return None

    def _snapshot_zones(self):
        """Snapshot all card locations for transition animation diffing."""
        if not self.engine:
            return {}
        snap = {}
        for pi, p in enumerate(self.engine.players):
            zones = (
                ("deck", p.deck),
                ("hand", p.hand),
                ("field_units", p.field_units),
                ("graveyard", p.graveyard),
                ("reserve", p.reserve),
                ("oblivion", p.oblivion),
            )
            for zone_name, cards in zones:
                total = len(cards)
                for idx, card in enumerate(cards):
                    snap[id(card)] = {
                        "card": card,
                        "owner": pi,
                        "zone": zone_name,
                        "idx": idx,
                        "count": total,
                    }
        return snap

    def _queue_zone_transition_anims(self, before, after):
        """Queue flying-card animations for cards that changed zones."""
        if not before or not after:
            return
        for cid, src in before.items():
            dst = after.get(cid)
            if dst is None:
                continue
            if src["owner"] == dst["owner"] and src["zone"] == dst["zone"]:
                continue
            card = dst.get("card") or src.get("card")
            if card is None:
                continue
            start = self._zone_anchor(src["owner"], src["zone"], src["idx"], src["count"], card=card)
            end = self._zone_anchor(dst["owner"], dst["zone"], dst["idx"], dst["count"], card=card)
            if start is None or end is None:
                continue

            # Use card-size cues based on destination zone.
            mini_dest = dst["zone"] in ("hand", "deck", "graveyard", "reserve", "oblivion")
            anim_type = "field_to_hand" if dst["zone"] == "hand" else "play"
            hide_to_field = dst["zone"] == "field_units"
            if hide_to_field:
                self._hidden_field_cards.add(id(card))
            self._card_anims.append(CardAnim(
                anim_type, card, start, end,
                duration=24 if mini_dest else 28,
                arc=True,
                scale_start=0.85 if mini_dest else 1.0,
                scale_end=0.95 if mini_dest else 1.0,
                priority=5,
                hide_field_on_end=hide_to_field,
            ))

        # Spawn-in animation for newly created tokens.
        for cid, dst in after.items():
            if cid in before:
                continue
            card = dst.get("card")
            if card is None or not getattr(card, "is_token", False):
                continue
            end = self._zone_anchor(dst["owner"], dst["zone"], dst["idx"], dst["count"], card=card)
            if end is None:
                continue
            start = (end[0], end[1] - 32)
            self._hidden_field_cards.add(id(card))
            self._card_anims.append(CardAnim(
                "play", card, start, end, duration=20, arc=False,
                scale_start=0.6, scale_end=1.0, priority=4, hide_field_on_end=True
            ))

    def _run_engine_step(self, fn):
        """Run engine mutation with zone-diff animations and log-trigger animations."""
        before = self._snapshot_zones()
        prev_len = len(self.engine.combat_log)
        result = fn()
        after = self._snapshot_zones()
        self._queue_zone_transition_anims(before, after)
        self._capture_and_queue_events(prev_len)
        if len(self.engine.combat_log) == prev_len and before != after:
            self._trigger_event_anim("info")
        return result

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
        if "collect" in combined:
            return "phase"
        if "token" in combined:
            return "token"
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
        if "deploys" in combined or "casts" in combined:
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
        "token":     "token",
        "phase":     "phase_change",
        "info":      "navigate",
    }

    def _trigger_event_anim(self, anim_type, log_index=None, duration=28, sound=None, label=None):
        """Push one animation onto the sequential queue. Sound plays when it starts.
        log_index ties this animation to a specific combat_log entry so the log
        display stays gated at that message while the animation is on screen."""
        _ANIM_DURATION = _mframes(duration)
        self._anim_queue.append({
            "type":      anim_type,
            "timer":     _ANIM_DURATION,
            "max":       _ANIM_DURATION,
            "sound":     sound or self._SOUND_MAP.get(anim_type, "navigate"),
            "label":     label,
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
            elif atype == "token":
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
            elif atype == "phase":
                self._spawn_deploy_particles()

    def _field_unit_center(self, owner_idx, unit_idx):
        if not self.engine:
            return (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        units = self.engine.players[owner_idx].field_units
        if not units:
            return (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        unit_idx = max(0, min(len(units) - 1, unit_idx))
        spacing = min(FIELD_CARD_W + 10, (SCREEN_WIDTH - 100) // max(len(units), 1))
        total_w = len(units) * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2
        y_base = PLAYER_FIELD_Y if owner_idx == 0 else OPP_FIELD_Y
        return (
            start_x + unit_idx * spacing + FIELD_CARD_W // 2,
            y_base + FIELD_CARD_H // 2,
        )

    def _queue_unit_anim(self, unit, anim_type, duration=30, target_pos=None, return_to_origin=False):
        """Attach a per-unit animation (attack lunge/crash, defend ring, ability pulse)."""
        duration = _mframes(duration)
        data = {"type": anim_type, "timer": duration, "max": duration}
        if anim_type == "attack" and target_pos is not None:
            if unit.owner_index == 0 and unit in self.engine.players[0].field_units:
                idx = self.engine.players[0].field_units.index(unit)
                ox, oy = self._field_unit_center(0, idx)
            elif unit.owner_index == 1 and unit in self.engine.players[1].field_units:
                idx = self.engine.players[1].field_units.index(unit)
                ox, oy = self._field_unit_center(1, idx)
            else:
                ox, oy = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
            tx, ty = target_pos
            dx = tx - ox
            dy = ty - oy
            dist = max(1.0, math.hypot(dx, dy))
            max_lunge = 190.0
            if dist > max_lunge:
                s = max_lunge / dist
                dx *= s
                dy *= s
            data["dx"] = dx
            data["dy"] = dy
            data["return"] = bool(return_to_origin)
        self._unit_anims[id(unit)] = data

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
            shake_scale = float(self._qol("screen_shake_scale", 1.0))
            if shake_scale <= 0.0:
                self.shake_timer = 0
                self.shake_intensity = 0
            else:
                scaled_intensity = max(1, int(round(intensity * shake_scale)))
                self.shake_timer = _mframes(scaled_intensity + 4)
                self.shake_intensity = max(2, scaled_intensity // 2)
            self.flash_timer = _mframes(6 if self._reduced_motion() else 10)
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

        # Player hand: one card every stagger step after setup shuffle.
        hand  = p.hand
        count = len(hand)
        if count:
            spacing = min(MINI_W + 6, (SCREEN_WIDTH - 80) // max(count, 1))
            start_x = (SCREEN_WIDTH - count * spacing) // 2
            for i, card in enumerate(hand):
                hx = start_x + i * spacing + MINI_W // 2
                hy = HAND_Y + MINI_H // 2
                self._pending_draw_anims.append({
                    "delay": i * SETUP_DEAL_STAGGER_FRAMES,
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
                    "delay": i * SETUP_DEAL_STAGGER_FRAMES,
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

    def _animate_collect_phase(self, player_idx, prev_hand, prev_coins):
        """Animate draw/coin gains from collect phase for the requested player."""
        if not self.engine:
            return
        p = self.engine.players[player_idx]
        gained_cards = max(0, len(p.hand) - prev_hand)
        gained_coins = max(0, p.coins - prev_coins)

        self._collect_phase_timer = max(self._collect_phase_timer, COLLECT_PHASE_FRAMES)
        who = "YOUR" if player_idx == 0 else f"{self.opp_name.upper()}'S"
        self._trigger_event_anim(
            "phase",
            duration=COLLECT_PHASE_FRAMES,
            sound="collect",
            label=f"{who} COLLECT",
        )

        if gained_cards > 0:
            # Draw movement is already animated by zone-transition diffs in _run_engine_step.
            self._sound.play("draw")

        if gained_coins > 0:
            tx = 90
            ty = HAND_Y - 22 if player_idx == 0 else OPP_HAND_Y + MINI_H + 14
            self._floating_texts.append(FloatingText(
                f"+{gained_coins}", tx, ty,
                color=COLOR_COIN_GOLD, life=65, vy=-0.5,
            ))
            self._sound.play("coin")

        label_y = HAND_Y - 36 if player_idx == 0 else OPP_HAND_Y + MINI_H + 24
        self._floating_texts.append(FloatingText(
            "COLLECT", SCREEN_WIDTH // 2, label_y,
            color=(220, 190, 120), life=50, vy=-0.35, font_size='tiny'
        ))

    def _player_end_activate(self):
        """End the player's activate phase and animate the opponent's collect phase."""
        e   = self.engine
        opp = e.players[1]
        prev_opp_hand  = len(opp.hand)
        prev_opp_coins = opp.coins
        self._trigger_event_anim("phase", duration=22, sound="phase_change", label="YOUR END")
        self._run_engine_step(e.end_activate)
        if e.game_over:
            return
        self._ai_phase_marker = None
        self._animate_collect_phase(1, prev_opp_hand, prev_opp_coins)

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
        threshold = _mframes(20)
        if timer > threshold:
            alpha = min(255, (timer - threshold) * 9)
            txt = r.fonts.tiny.render("SHUFFLING", True, (200, 175, 100))
            txt.set_alpha(alpha)
            screen.blit(txt, (dx - txt.get_width() // 2, dy + 28))

    def _spawn_ambient_dust(self):
        spawn_r = 0.02 if self._reduced_motion() else 0.04
        if random.random() < spawn_r:
            self.particles.append(MatchParticle(
                random.randint(0, SCREEN_WIDTH), SCREEN_HEIGHT + 5,
                sprite=random.choice(self._dust_sprites),
                life=random.randint(60, 120),
                vx=random.uniform(-0.3, 0.3), vy=random.uniform(-0.8, -0.3)
            ))

    def _spawn_deploy_particles(self):
        cx, cy = SCREEN_WIDTH // 2, PLAYER_FIELD_Y + FIELD_CARD_H // 2
        for _ in range(self._fx_count(18)):
            self.particles.append(MatchParticle(
                cx + random.randint(-30, 30), cy + random.randint(-10, 10),
                sprite=random.choice(self._spark_sprites),
                life=random.randint(20, 35),
                vx=random.uniform(-2, 2), vy=random.uniform(-3, -0.5)
            ))

    def _spawn_combat_particles(self):
        cx, cy = SCREEN_WIDTH // 2, DIVIDER_Y
        for _ in range(self._fx_count(22)):
            self.particles.append(MatchParticle(
                cx + random.randint(-60, 60), cy + random.randint(-20, 20),
                sprite=random.choice(self._hit_sprites),
                life=random.randint(20, 40),
                vx=random.uniform(-3, 3), vy=random.uniform(-4, 1)
            ))

    def _spawn_hit_particles(self, cx=None, cy=None, count=12):
        if cx is None or cy is None:
            cx, cy = SCREEN_WIDTH // 2, OPP_FIELD_Y + FIELD_CARD_H
        for _ in range(self._fx_count(count)):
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
        for _ in range(self._fx_count(14)):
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
            for _ in range(self._fx_count(14)):
                self.particles.append(MatchParticle(
                    cx + random.randint(-60, 60), cy + random.randint(-10, 20),
                    sprite=random.choice(self._poison_sprites),
                    life=random.randint(30, 55),
                    vx=random.uniform(-0.8, 0.8), vy=random.uniform(-2.5, -0.3),
                ))

    def _spawn_burn_particles(self):
        cx = SCREEN_WIDTH // 2
        for _ in range(self._fx_count(24)):
            self.particles.append(MatchParticle(
                cx + random.randint(-80, 80), DIVIDER_Y + random.randint(-30, 30),
                sprite=random.choice(self._fire_sprites),
                life=random.randint(20, 45),
                vx=random.uniform(-2.5, 2.5), vy=random.uniform(-4.5, -1.0),
            ))

    def _spawn_heal_particles(self):
        cx, cy = SCREEN_WIDTH // 2, PLAYER_FIELD_Y + FIELD_CARD_H // 2
        for _ in range(self._fx_count(16)):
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
                if anim.hide_field_on_end and anim.card is not None:
                    self._hidden_field_cards.discard(id(anim.card))
        # Cap at 6 simultaneous animations to avoid visual noise
        if len(self._card_anims) > 6:
            dropped = self._card_anims[:-6]
            self._card_anims = self._card_anims[-6:]
            for anim in dropped:
                if anim.hide_field_on_end and anim.card is not None:
                    self._hidden_field_cards.discard(id(anim.card))

    def _draw_card_anims(self, screen, r):
        """Render all active flying card animations sorted by priority."""
        if not self._card_anims:
            return

        # Draw lower priority (higher number) first so important ones render on top
        for anim in sorted(self._card_anims, key=lambda a: -a.priority):
            card = getattr(anim, "card", None)

            cx, cy = anim.pos
            scale = anim.scale
            alpha = anim.alpha

            if card is None and anim.type == "draw_opp":
                w = max(24, int(MINI_W * scale))
                h = max(36, int(MINI_H * scale))
                card_surf = pygame.Surface((w, h), pygame.SRCALPHA)
                pygame.draw.rect(card_surf, (20, 18, 30), (0, 0, w, h), border_radius=5)
                pygame.draw.rect(card_surf, (90, 75, 120), (2, 2, w - 4, h - 4), border_radius=4)
                pygame.draw.rect(card_surf, (40, 35, 55), (6, 6, w - 12, h - 12), border_radius=3)
                pygame.draw.rect(card_surf, (120, 105, 150), (0, 0, w, h), 1, border_radius=5)
            elif card is None:
                continue
            elif anim.type in ("draw", "draw_initial", "draw_opp", "field_to_hand"):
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
        label = a.get("label") or EVENT_ANIM_LABELS.get(atype, "EVENT")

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
        elif atype == "phase":
            alpha = int(frac * 55)
            band = pygame.Surface((SCREEN_WIDTH, 56), pygame.SRCALPHA)
            band.fill((150, 130, 80, alpha))
            screen.blit(band, (0, SCREEN_HEIGHT // 2 - 28))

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
        self._draw_turn_spotlight(screen, sx, sy)
        self._draw_board_ornaments(screen, sx, sy)
        self._draw_desert_heat(screen, sx, sy)

        p0, p1 = e.players[0], e.players[1]

        self._draw_player_info(screen, r, p0, bottom=True, sx=sx, sy=sy)
        self._draw_player_info(screen, r, p1, bottom=False, sx=sx, sy=sy)

        # Deck piles — always-visible face-down stacks at corners
        self._draw_deck_pile(screen, r, len(p0.deck), _DECK_POS_PLAYER, sx, sy)
        self._draw_deck_pile(screen, r, len(p1.deck), _DECK_POS_OPP,    sx, sy)

        self._draw_field_with_auras(screen, r, p1.field_units, OPP_FIELD_Y, False, sx, sy)
        self._draw_field_with_auras(screen, r, p0.field_units, PLAYER_FIELD_Y, True, sx, sy)

        self._draw_hand(screen, r, p0.hand, HAND_Y, True, sx, sy)
        _opp_pending = sum(1 for _e in self._pending_draw_anims if _e.get("for") == "opponent")
        self._draw_opp_hand(screen, r, max(0, len(p1.hand) - _opp_pending), OPP_HAND_Y, sx, sy)

        # Flying card animations (draws, plays, destroys)
        self._draw_card_anims(screen, r)

        # Deck shuffle visual during game setup
        if self._shuffle_timer_p > 0:
            self._draw_deck_shuffle(screen, r, (_DECK_POS_PLAYER[0] + sx, _DECK_POS_PLAYER[1] + sy),
                                    self._shuffle_timer_p, SETUP_SHUFFLE_FRAMES)
        if self._shuffle_timer_o > 0:
            self._draw_deck_shuffle(screen, r, (_DECK_POS_OPP[0] + sx, _DECK_POS_OPP[1] + sy),
                                    self._shuffle_timer_o, SETUP_SHUFFLE_FRAMES)

        self._draw_phase_bar(screen, r, e.phase, sx, sy)
        self._draw_status_ribbon(screen, r, e, sx, sy)
        self._draw_end_phase_button(screen, r, e.phase, sx, sy)

        for p in self.particles:
            p.draw(screen, sx, sy)

        # Draw full-screen effect animations (on top of board, under popup)
        self._draw_effect_anims(screen, r)

        if self.flash_timer > 0:
            flash_base = max(1, _mframes(10))
            flash_alpha = int((self.flash_timer / flash_base) * 70)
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
        if e.active_player_idx == 1 and 0 < self._ai_pre_delay < AI_TURN_START_DELAY_FRAMES and not e.game_over:
            dot_step = max(1, _mframes(15))
            dots = "." * int(1 + (self._ai_pre_delay // dot_step) % 3)
            think_surf = r.fonts.stat.render(f"{self.opp_name} thinking{dots}", True, (200, 180, 140))
            think_alpha = min(255, int(self._ai_pre_delay * (255 / max(1, AI_TURN_START_DELAY_FRAMES))))
            think_surf.set_alpha(think_alpha)
            tx = SCREEN_WIDTH // 2 - think_surf.get_width() // 2
            ty = OPP_FIELD_Y - 24
            draw_rect_alpha(screen, (0, 0, 0, 100), (tx - 8, ty - 4, think_surf.get_width() + 16, think_surf.get_height() + 8), border_radius=6)
            screen.blit(think_surf, (tx, ty))

        if e.game_over:
            self._draw_result(screen, r)
        elif self.preview_card is None and self.action_popup_unit is None and self._collect_phase_timer <= 0:
            self._draw_controls_hint(screen, r, e.phase)

        # "YOUR TURN" flash banner
        if self._your_turn_timer > 0 and not e.game_over:
            self._draw_your_turn_banner(screen, r)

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
        min_needed = gal.get("min_count", count_needed)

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
        if min_needed < count_needed:
            hint = f"[A] Select  [Start/B] Confirm  ({n_sel}/{min_needed}-{count_needed})"
        else:
            hint = f"[A] Select  [B] Cancel  ({n_sel}/{count_needed})"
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
                if unit in self._own_target_selected:
                    _draw_aura(screen, card_rect, (80, 220, 120), self.anim_timer)
                elif unit is current_target:
                    _draw_aura(screen, card_rect, (220, 200, 80), self.anim_timer)
                else:
                    _draw_aura(screen, card_rect, (180, 160, 60), self.anim_timer)

        n_sel = len(self._own_target_selected)
        if self._own_target_min_count < self._own_target_count:
            hint_txt = (
                f"[A] Pick  [Start/B] Confirm "
                f"({n_sel}/{self._own_target_min_count}-{self._own_target_count})"
            )
        else:
            hint_txt = f"[A] Pick  [B] Cancel  ({n_sel}/{self._own_target_count})"
        hint = r.fonts.tiny.render(hint_txt, True, (140, 130, 100))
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
        if self.hand_target_min_count < self.hand_target_count:
            hint_txt = (
                f"[A] Pick  [Start/B] Confirm "
                f"({n_sel}/{self.hand_target_min_count}-{self.hand_target_count})"
            )
        else:
            hint_txt = f"[A] Pick  [B] Cancel  ({n_sel}/{self.hand_target_count})"
        hint = r.fonts.tiny.render(hint_txt, True, (140, 130, 100))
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
        pf_fill   = (160, 125, 45, 14) if is_player_turn else (80, 62, 28, 8)
        pf_border = (180, 145, 55, 32) if is_player_turn else (90, 70, 32, 18)
        _zone_border(pf_rect, pf_fill, pf_border)

        # Opponent unit field zone
        of_rect = (sx + 18, OPP_FIELD_Y + sy - 4, SCREEN_WIDTH - 36, FIELD_CARD_H + 8)
        of_fill   = (200, 80, 70, 14) if not is_player_turn else (100, 60, 55, 8)
        of_border = (210, 90, 80, 32) if not is_player_turn else (110, 70, 65, 18)
        _zone_border(of_rect, of_fill, of_border)

        # Relic zones — gold tint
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

    def _draw_turn_spotlight(self, screen, sx, sy):
        """Subtle top/bottom emphasis to show whose turn it is at a glance."""
        e = self.engine
        if not e:
            return
        player_turn = (e.active_player_idx == 0)
        top_alpha = 12 if player_turn else 26
        bot_alpha = 26 if player_turn else 12

        top_tint = pygame.Surface((SCREEN_WIDTH, DIVIDER_Y), pygame.SRCALPHA)
        top_tint.fill((150, 80, 60, top_alpha))
        screen.blit(top_tint, (sx, sy))

        bot_tint = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT - DIVIDER_Y), pygame.SRCALPHA)
        bot_tint.fill((170, 120, 50, bot_alpha))
        screen.blit(bot_tint, (sx, DIVIDER_Y + sy))

        focus_y = PLAYER_FIELD_Y if player_turn else OPP_FIELD_Y
        band_alpha = 34 if player_turn else 28
        draw_rect_alpha(screen, (220, 180, 90, band_alpha),
                        (sx + 14, focus_y + sy - 6, SCREEN_WIDTH - 28, FIELD_CARD_H + 12),
                        border_radius=10)

    def _draw_board_ornaments(self, screen, sx, sy):
        """Frame polish: vignette, corners, and soft divider glow."""
        # Edge vignette
        edge = 28
        for i in range(edge):
            a = int((1.0 - i / edge) * 20)
            draw_rect_alpha(screen, (0, 0, 0, a), (sx + i, sy + i, SCREEN_WIDTH - i * 2, SCREEN_HEIGHT - i * 2))

        # Corner ornaments
        corner_col = (165, 130, 70)
        shadow_col = (35, 24, 14)
        size = 16
        corners = [
            (sx + 8, sy + 8, 1, 1),
            (sx + SCREEN_WIDTH - 8, sy + 8, -1, 1),
            (sx + 8, sy + SCREEN_HEIGHT - 8, 1, -1),
            (sx + SCREEN_WIDTH - 8, sy + SCREEN_HEIGHT - 8, -1, -1),
        ]
        for cx, cy, dx, dy in corners:
            pygame.draw.line(screen, shadow_col, (cx, cy), (cx + dx * size, cy), 4)
            pygame.draw.line(screen, shadow_col, (cx, cy), (cx, cy + dy * size), 4)
            pygame.draw.line(screen, corner_col, (cx, cy), (cx + dx * size, cy), 2)
            pygame.draw.line(screen, corner_col, (cx, cy), (cx, cy + dy * size), 2)

        # Animated center divider haze
        pulse = (math.sin(self.anim_timer * 0.06) + 1) * 0.5
        haze_a = int(22 + pulse * 18)
        draw_rect_alpha(screen, (180, 145, 70, haze_a),
                        (sx, DIVIDER_Y + sy - 10, SCREEN_WIDTH, 20),
                        border_radius=6)

    def _draw_desert_heat(self, screen, sx, sy):
        """Subtle desert mirage shimmer for theme cohesion."""
        t = self.anim_timer / 22.0
        for i in range(4):
            wave_y = int(SCREEN_HEIGHT * (0.18 + i * 0.18))
            amp = 8 + i * 2
            alpha = 10 + i * 4
            pts = []
            for x in range(0, SCREEN_WIDTH + 24, 24):
                y = wave_y + int(math.sin(t + i * 1.7 + x * 0.018) * amp)
                pts.append((sx + x, sy + y))
            if len(pts) >= 2:
                surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                pygame.draw.lines(surf, (255, 210, 130, alpha), False, pts, 2)
                screen.blit(surf, (0, 0))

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
        # Count badge below pile — red if low (≤4), gold otherwise
        if deck_count <= 4:
            pulse_a = int(180 + math.sin(_mticks() / 200.0) * 75)
            cnt_color = (255, 80, 80)
        else:
            pulse_a = 255
            cnt_color = (220, 200, 160)
        cnt_surf = r.fonts.small.render(str(deck_count), True, cnt_color)
        cnt_surf.set_alpha(pulse_a)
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
            t_ms = _mticks()
            pulse = (math.sin(t_ms / 400.0) + 1) * 0.5
            ga    = int(40 + pulse * 50)
            gc    = (180, 145, 55) if bottom else (220, 100, 80)
            draw_rect_alpha(screen, (*gc, ga), panel_rect.inflate(4, 4), border_radius=10)

        # Damage-targeting highlight: red pulse when player chooses this opponent as target
        if (not bottom and self.selecting_targets and -1 in self.valid_target_indices
                and self.target_cursor < len(self.valid_target_indices)
                and self.valid_target_indices[self.target_cursor] == -1):
            t_ms = _mticks()
            pulse = (math.sin(t_ms / 200.0) + 1) * 0.5
            ra = int(80 + pulse * 120)
            draw_rect_alpha(screen, (220, 60, 60, ra), panel_rect.inflate(6, 6), border_radius=10)

        # Panel body: dark fill + warm gradient + gold border
        draw_rect_alpha(screen, (0, 0, 0, 205), panel_rect, border_radius=8)
        inner_r = panel_rect.inflate(-2, -2)
        draw_gradient_rect(screen, inner_r, (48, 36, 24), (28, 18, 8))
        border_col = (120, 95, 55) if is_active else (75, 62, 42)
        pygame.draw.rect(screen, border_col, panel_rect, 1, border_radius=8)

        # Player name
        name_surf = r.fonts.stat.render(player.name, True, (240, 225, 185))
        screen.blit(name_surf, (panel_rect.x + 8, panel_rect.y + 4))

        # ── Giant LP number ───────────────────────────────────────────────
        ticks = _mticks()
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
            if id(unit) in self._hidden_field_cards:
                continue
            x = start_x + i * spacing + sx
            y = y_base + sy

            # --- Per-unit animation: attack lunge ---
            ua = self._unit_anims.get(id(unit))
            if ua and ua["type"] == "attack":
                progress = 1.0 - ua["timer"] / ua["max"]
                if "dx" in ua and "dy" in ua:
                    dx = ua["dx"]
                    dy = ua["dy"]
                    if ua.get("return", False):
                        # Crash to target, then retreat to origin.
                        if progress < 0.55:
                            t = progress / 0.55
                            ease = 1.0 - (1.0 - t) ** 3
                            x += int(dx * ease)
                            y += int(dy * ease)
                        else:
                            t = (progress - 0.55) / 0.45
                            ease = t * t * (3.0 - 2.0 * t)
                            x += int(dx * (1.0 - ease))
                            y += int(dy * (1.0 - ease))
                    else:
                        t = min(1.0, progress / 0.7)
                        ease = 1.0 - (1.0 - t) ** 2
                        x += int(dx * ease)
                        y += int(dy * ease)
                else:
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

            # Browse cursor: gold for player field (zone 1), silver for opp field (zone 2)
            if is_player:
                hover = (self.browse_zone == 1 and i == self.field_cursor)
            else:
                hover = (self.browse_zone == 2 and i == self._opp_field_cursor
                         and self.mode != "target" and not self.selecting_targets)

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
                aura_col = COLOR_AURA_CURSOR if is_player else (160, 200, 255)
                _draw_aura(screen, card_rect, aura_col, self.anim_timer)
                arrow = "▼" if is_player else "▲"
                marker = r.fonts.tiny.render(arrow, True, (255, 215, 60) if is_player else (180, 220, 255))
                my = y - 13 if is_player else y + FIELD_CARD_H + 2
                screen.blit(marker, (x + FIELD_CARD_W // 2 - marker.get_width() // 2, my))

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
                    if 0.45 <= progress <= 0.7:
                        ring_t = (progress - 0.45) / 0.25
                        ring_r = int(10 + ring_t * 34)
                        ring_a = int((1.0 - ring_t) * 180)
                        ring = pygame.Surface((ring_r * 2 + 4, ring_r * 2 + 4), pygame.SRCALPHA)
                        pygame.draw.circle(ring, (255, 205, 110, ring_a),
                                           (ring_r + 2, ring_r + 2), ring_r, 3)
                        screen.blit(ring, (cx_u - ring_r - 2, cy_u - ring_r - 2))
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
        """Render a card to a surface using the same draw_card() path as the hand,
        so the flying animation looks identical to the card that lands in hand."""
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        r.draw_card(card, 0, 0, w=w, h=h, surface=surf)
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
        animating = {id(a.card) for a in self._card_anims if a.type in ("draw_initial", "draw", "field_to_hand")} | _pending_ids

        for i, card in enumerate(hand):
            if id(card) in animating:
                continue
            x = start_x + i * spacing + sx
            y = y_base + sy
            hover = is_player and i == self.hand_cursor and self.browse_zone == 0
            if hover:
                y -= 14
            draw_x, draw_y = x, y
            draw_w, draw_h = MINI_W, MINI_H
            if hover:
                scale = 1.08
                draw_w = int(MINI_W * scale)
                draw_h = int(MINI_H * scale)
                draw_x = x - (draw_w - MINI_W) // 2
                draw_y = y - (draw_h - MINI_H) // 2 - 2

            # Green "can play" glow behind affordable cards (player only, during deploy)
            if is_player and self.engine and self.engine.phase == Phase.DEVELOP:
                can_play = self.engine.players[0].coins >= card.cost
                if can_play:
                    glow_pulse = (math.sin(self.anim_timer * 0.10 + i * 0.8) + 1) * 0.5
                    glow_a = int(18 + glow_pulse * 22)
                    draw_rect_alpha(screen, (60, 200, 80, glow_a),
                                    (draw_x - 3, draw_y - 3, draw_w + 6, draw_h + 6), border_radius=6)
                    pygame.draw.rect(screen, (60, 180, 70),
                                     (draw_x - 1, draw_y - 1, draw_w + 2, draw_h + 2), 1, border_radius=4)

            shadow_a = 90 if hover else 55
            draw_rect_alpha(screen, (0, 0, 0, shadow_a),
                            (draw_x + 2, draw_y + 3, draw_w, draw_h), border_radius=6)

            # Use standard draw_card() for consistent rendering (art, name, cost, stats)
            r.draw_card(card, draw_x, draw_y, draw_w, draw_h, hover=hover, surface=screen)

            # Dim un-affordable cards
            if is_player and self.engine.players[0].coins < card.cost:
                dim = pygame.Surface((draw_w, draw_h), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 90))
                screen.blit(dim, (draw_x, draw_y))

            if hover and is_player:
                self._draw_hand_tooltip(screen, r, card, draw_x, draw_y)

    # Short prefix per trigger type for the compact hover tooltip
    _TRIGGER_SHORT = {
        "ATTACK": "Atk", "DEFEND": "Def", "ABILITY": "Abil", "GRUDGE": "Grudge",
        "RUSH": "Rush", "SURVIVOR": "Surv", "LOOT": "Loot", "ENTER": "Enter",
        "DEATH": "Death", "HARVEST": "Harv", "CLOSURE": "EndPh",
        "START_TURN": "TurnSt", "NONE": "",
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
        spacing = min(32, (SCREEN_WIDTH - 100) // max(count, 1))
        total_w = count * spacing
        start_x = (SCREEN_WIDTH - total_w) // 2
        center_idx = (count - 1) / 2.0
        for i in range(count):
            fan = i - center_idx
            y_off = int(abs(fan) * 1.4)
            x, y = start_x + i * spacing + sx, y_base + sy + y_off
            card_rect = pygame.Rect(x, y, 30, 40)
            draw_rect_alpha(screen, (0, 0, 0, 95), (x + 1, y + 2, 30, 40), border_radius=4)
            pygame.draw.rect(screen, (52, 38, 30), card_rect, border_radius=4)
            pygame.draw.rect(screen, (105, 82, 58), card_rect, 1, border_radius=4)
            pygame.draw.rect(screen, (72, 54, 40), (x + 4, y + 4, 22, 32), border_radius=3)
            pygame.draw.circle(screen, (126, 96, 58), (x + 15, y + 20), 6)
            pygame.draw.circle(screen, (170, 140, 86), (x + 14, y + 19), 3)

        hand_txt = r.fonts.tiny.render(f"Opponent hand: {count}", True, (150, 130, 95))
        tx = SCREEN_WIDTH // 2 - hand_txt.get_width() // 2
        ty = y_base + sy + 45
        draw_rect_alpha(screen, (0, 0, 0, 100),
                        (tx - 8, ty - 2, hand_txt.get_width() + 16, hand_txt.get_height() + 4),
                        border_radius=4)
        screen.blit(hand_txt, (tx, ty))

    def _draw_phase_bar(self, screen, r, phase, sx, sy):
        bar_w, bar_h = 260, 24
        bar_x = (SCREEN_WIDTH - bar_w) // 2 + sx
        bar_y = DIVIDER_Y - bar_h // 2 + sy

        draw_rect_alpha(screen, (0, 0, 0, 200), (bar_x, bar_y, bar_w, bar_h), border_radius=12)
        pygame.draw.rect(screen, COLOR_FIELD_LINE, (bar_x, bar_y, bar_w, bar_h), 1, border_radius=12)

        phases = [Phase.COLLECT, Phase.DEVELOP, Phase.ACTIVATE, Phase.END]
        seg_w = bar_w // len(phases)
        pulse = (math.sin(self.anim_timer * 0.08) + 1) * 0.5   # 0..1
        for i, ph in enumerate(phases):
            px = bar_x + i * seg_w
            is_active = (ph == phase)
            color = COLOR_HIGHLIGHT if is_active else COLOR_PHASE_DIM
            name = PHASE_NAMES.get(ph, "?")
            txt = r.fonts.tiny.render(name, True, color)
            if is_active:
                fill_a = int(24 + pulse * 20)
                draw_rect_alpha(screen, (180, 145, 60, fill_a),
                                (px + 3, bar_y + 3, seg_w - 6, bar_h - 6), border_radius=9)
                # Subtle scale pulse on active segment
                scale = 1.0 + pulse * 0.08
                tw = int(txt.get_width() * scale)
                th = int(txt.get_height() * scale)
                if tw > 0 and th > 0:
                    txt = pygame.transform.smoothscale(txt, (tw, th))
                cx = px + seg_w // 2
                screen.blit(txt, (cx - txt.get_width() // 2, bar_y + 5 - (txt.get_height() - 14) // 2))
                pygame.draw.rect(screen, COLOR_HIGHLIGHT, (px + 5, bar_y + bar_h - 3, seg_w - 10, 2))
            else:
                screen.blit(txt, (px + seg_w // 2 - txt.get_width() // 2, bar_y + 5))

        # Turn counter — small label to the left of the phase bar
        if self.engine:
            turn_txt = r.fonts.tiny.render(f"T{self.engine.turn_number}", True, (140, 120, 90))
            screen.blit(turn_txt, (bar_x - turn_txt.get_width() - 6,
                                   bar_y + bar_h // 2 - turn_txt.get_height() // 2))

    def _draw_status_ribbon(self, screen, r, engine, sx, sy):
        if not engine:
            return
        player_turn = (engine.active_player_idx == 0)
        actor = "YOUR TURN" if player_turn else f"{self.opp_name.upper()} TURN"
        phase = PHASE_NAMES.get(engine.phase, "?")
        info = f"{actor}  |  {phase}"

        if self.selecting_targets or self.selecting_own_targets or self.selecting_hand_targets:
            info += "  |  CHOOSING TARGETS"
        elif self._card_anims or self._current_anim is not None:
            info += "  |  RESOLVING"

        txt_col = (240, 220, 160) if player_turn else (220, 185, 150)
        txt = r.fonts.tiny.render(info, True, txt_col)
        rx = SCREEN_WIDTH // 2 - txt.get_width() // 2 + sx
        ry = DIVIDER_Y - 34 + sy

        glow_a = 24 + int((math.sin(self.anim_timer * 0.08) + 1) * 0.5 * 24)
        glow_col = (190, 150, 65, glow_a) if player_turn else (180, 100, 70, glow_a)
        draw_rect_alpha(screen, glow_col,
                        (rx - 10, ry - 2, txt.get_width() + 20, txt.get_height() + 4),
                        border_radius=6)
        draw_rect_alpha(screen, (0, 0, 0, 145),
                        (rx - 8, ry - 1, txt.get_width() + 16, txt.get_height() + 2),
                        border_radius=6)
        screen.blit(txt, (rx, ry))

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
        pulse = (math.sin(t * 2.5) + 1) * 0.5
        glow_a = int(25 + pulse * 40)
        # Gold pulse glow for player's turn
        draw_rect_alpha(screen, (220, 170, 40, glow_a),
                        (btn_x - 4, btn_y - 4, btn_w + 8, btn_h + 8), border_radius=16)
        draw_rect_alpha(screen, (40, 30, 10, 220), (btn_x, btn_y, btn_w, btn_h), border_radius=14)
        gold_border = (int(180 + pulse * 75), int(140 + pulse * 60), int(20 + pulse * 30))
        pygame.draw.rect(screen, gold_border, (btn_x, btn_y, btn_w, btn_h), 1, border_radius=14)

        txt = r.fonts.tiny.render(label, True, (200, 230, 255))
        screen.blit(txt, (btn_x + btn_w // 2 - txt.get_width() // 2, btn_y + 7))
        key_txt = r.fonts.tiny.render("[Space/Start]", True, (100, 150, 180))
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
            # Fade in/out using scaled popup timing.
            t = self.popup_min_timer
            fade_frames = max(1, _mframes(10))
            if t > EVENT_POPUP_BASE_FRAMES - fade_frames:
                alpha = int((EVENT_POPUP_BASE_FRAMES - t) / max(1.0, float(fade_frames)) * 255)
            elif t < fade_frames:
                alpha = int(t / max(1.0, float(fade_frames)) * 255)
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
        target_y = SCREEN_HEIGHT // 2 - box_h // 2 - 20

        # Slide-in from top with scaled animation timing.
        elapsed = max(0, EVENT_POPUP_BASE_FRAMES - self.popup_min_timer)
        slide_t = min(1.0, elapsed / float(max(1, _mframes(8))))
        slide_t_eased = 1.0 - (1.0 - slide_t) ** 2  # ease-out quadratic
        box_y = int((-box_h - 20) + (target_y - (-box_h - 20)) * slide_t_eased)

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 4, 2, 100))
        screen.blit(overlay, (0, 0))

        # Parchment background with gradient
        bg_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        for y_off in range(box_h):
            t_g = y_off / max(box_h - 1, 1)
            c = (int(52 - t_g * 20), int(36 - t_g * 16), int(16 - t_g * 8), 235)
            pygame.draw.line(bg_surf, c, (0, y_off), (box_w, y_off))
        bg_mask = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(bg_mask, (255, 255, 255, 255), (0, 0, box_w, box_h), border_radius=10)
        bg_surf.blit(bg_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        screen.blit(bg_surf, (box_x, box_y))

        # Gold border + inner border
        pygame.draw.rect(screen, (185, 150, 72), (box_x, box_y, box_w, box_h), 2, border_radius=10)
        pygame.draw.rect(screen, (140, 112, 55), (box_x + 3, box_y + 3, box_w - 6, box_h - 6), 1, border_radius=8)

        # Amber header stripe
        draw_rect_alpha(screen, (68, 48, 22, 200), (box_x + 2, box_y + 2, box_w - 4, 24), border_radius=8)
        draw_rect_alpha(screen, (*accent, 70), (box_x + 2, box_y + 2, box_w - 4, 24), border_radius=8)
        hdr = r.fonts.stat.render(label, True, accent)
        screen.blit(hdr, (box_x + 12, box_y + 4))

        # Message lines
        for i, msg in enumerate(shown):
            col = (235, 215, 178) if i == len(shown) - 1 else (175, 160, 135)
            txt = r.fonts.small.render(msg[:56], True, col)
            screen.blit(txt, (box_x + 16, box_y + 28 + i * line_h))

        # Show "continue" hint only after the minimum display time
        if self.popup_min_timer > 0:
            # Progress bar + skip hint during countdown
            bar_w = int((1.0 - self.popup_min_timer / max(1, EVENT_POPUP_BASE_FRAMES)) * (box_w - 28))
            bar_rect = pygame.Rect(box_x + 14, box_y + box_h - 10, bar_w, 4)
            pygame.draw.rect(screen, (*accent, 180), bar_rect, border_radius=2)
            skip_txt = r.fonts.tiny.render("[B] Skip Anim", True, (120, 105, 80))
            screen.blit(skip_txt, (box_x + box_w - skip_txt.get_width() - 10, box_y + box_h - 18))
        else:
            t = _mticks() / 400.0
            hint_alpha = int((math.sin(t) * 0.35 + 0.65) * 210)
            hint = r.fonts.tiny.render("[A] Continue", True, (160, 145, 115))
            hint_s = hint.copy()
            hint_s.set_alpha(hint_alpha)
            screen.blit(hint_s, (box_x + box_w - hint.get_width() - 14, box_y + box_h - 18))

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
        _zone_labels = ["Hand", "Your Field", "Opp Field"]
        zone_label = _zone_labels[self.browse_zone] if 0 <= self.browse_zone <= 2 else "Field"
        if phase == Phase.DEVELOP:
            txt = f"↑↓ Zone ({zone_label}) | ←→ Card | A: View/Play | Space: End Deploy"
        elif phase == Phase.ACTIVATE:
            if self.mode == "target":
                txt = "←→ Target | A: Attack | B: Cancel"
            elif self.selecting_targets:
                txt = "←→ Select | A: Pick | B: Undo | Start: Confirm"
            else:
                txt = f"↑↓ Zone ({zone_label}) | ←→ Card | A: Act/Inspect | B: Skip Anim | Space: End Turn"
        else:
            txt = ""
        if txt:
            surf = r.fonts.tiny.render(txt, True, COLOR_TEXT_DIM)
            bg_w = surf.get_width() + 20
            bg_h = surf.get_height() + 6
            draw_rect_alpha(screen, (0, 0, 0, 100),
                            (SCREEN_WIDTH // 2 - bg_w // 2, SCREEN_HEIGHT - bg_h - 4, bg_w, bg_h), border_radius=5)
            screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, SCREEN_HEIGHT - surf.get_height() - 7))

    def _draw_your_turn_banner(self, screen, r):
        """Fade-in/out 'YOUR TURN' gold banner for 2 seconds after AI ends turn."""
        t = self._your_turn_timer
        fade_in = max(1, _mframes(20))
        fade_out = max(1, _mframes(30))
        if t > YOUR_TURN_BANNER_FRAMES - fade_in:
            alpha = int((YOUR_TURN_BANNER_FRAMES - t) / float(fade_in) * 255)
        elif t < fade_out:
            alpha = int(t / float(fade_out) * 255)
        else:
            alpha = 255
        alpha = max(0, min(255, alpha))

        gold = (255, 210, 60)
        title = r.fonts.large_title.render("YOUR TURN", True, gold)
        # Slight scale pulse
        scale = 1.0 + math.sin((YOUR_TURN_BANNER_FRAMES - t) * 0.12) * 0.03
        sw = int(title.get_width() * scale)
        sh = int(title.get_height() * scale)
        if sw > 0 and sh > 0:
            scaled = pygame.transform.smoothscale(title, (sw, sh))
            scaled.set_alpha(alpha)
            tx = SCREEN_WIDTH // 2 - sw // 2
            ty = SCREEN_HEIGHT // 2 - sh // 2
            # Dark backing strip
            draw_rect_alpha(screen, (0, 0, 0, int(alpha * 0.55)),
                            (tx - 20, ty - 8, sw + 40, sh + 16), border_radius=10)
            screen.blit(scaled, (tx, ty))
