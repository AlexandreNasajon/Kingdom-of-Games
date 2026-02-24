"""
Card Art Generator
==================
Generates pixel-style art for every card in ALL_CARDS using the same
block-pixel technique used for the battle-board sprite particles.

Each "virtual pixel" is PX×PX real pixels drawn as a filled rect on a
120×160 pygame Surface (matching the size used by the AssetManager).

Canvas layout:
  COLS = 24  (24 × PX = 120 wide)
  ROWS = 32  (32 × PX = 160 tall)
  PX   = 5   real pixels per virtual pixel

The renderer clips to the art area (roughly the centre 40% of the card
height), so the main subject should live in virtual rows 6–26.
"""

import random
import math
import pygame
from enums import CardSubtype, CardType

# ── canvas constants ──────────────────────────────────────────────────────────
PX   = 5        # real pixels per virtual pixel
COLS = 24       # virtual columns  → 120 real pixels wide
ROWS = 32       # virtual rows     → 160 real pixels tall
ART_W = COLS * PX   # 120
ART_H = ROWS * PX   # 160


# ─────────────────────────────────────────────────────────────────────────────
# Low-level pixel helpers
# ─────────────────────────────────────────────────────────────────────────────

def _p(surf, col, row, color):
    """Paint one virtual pixel (PX×PX block) at (col, row)."""
    if 0 <= col < COLS and 0 <= row < ROWS:
        surf.fill(color, (col * PX, row * PX, PX, PX))


def _rect(surf, col, row, w, h, color):
    """Paint a rectangle of virtual pixels."""
    for r in range(row, row + h):
        for c in range(col, col + w):
            _p(surf, c, r, color)


def _hline(surf, col, row, length, color):
    for c in range(col, col + length):
        _p(surf, c, row, color)


def _vline(surf, col, row, length, color):
    for r in range(row, row + length):
        _p(surf, col, r, color)


def _circle(surf, cx, cy, radius, color, hollow=False):
    for r in range(cy - radius, cy + radius + 1):
        for c in range(cx - radius, cx + radius + 1):
            dist2 = (c - cx) ** 2 + (r - cy) ** 2
            if hollow:
                if (radius - 1) ** 2 <= dist2 <= radius ** 2:
                    _p(surf, c, r, color)
            else:
                if dist2 <= radius ** 2:
                    _p(surf, c, r, color)


def _diamond(surf, cx, cy, size, color):
    for r in range(cy - size, cy + size + 1):
        for c in range(cx - size, cx + size + 1):
            if abs(c - cx) + abs(r - cy) <= size:
                _p(surf, c, r, color)


def _bg_gradient(surf, top_color, bot_color):
    """Fill background with a vertical gradient."""
    for r in range(ROWS):
        t = r / (ROWS - 1)
        c = tuple(int(top_color[i] * (1 - t) + bot_color[i] * t) for i in range(3))
        _hline(surf, 0, r, COLS, c)


def _dither(surf, col, row, w, h, color, density=0.5, rng=None):
    """Randomly scatter pixels (dithering texture)."""
    rng = rng or random.Random(42)
    for r in range(row, row + h):
        for c in range(col, col + w):
            if rng.random() < density:
                _p(surf, c, r, color)


def _blend(c1, c2, t):
    """Linear interpolate two colours."""
    return tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3))


def _lighter(color, amt=40):
    return tuple(min(255, c + amt) for c in color)


def _darker(color, amt=40):
    return tuple(max(0, c - amt) for c in color)


# ─────────────────────────────────────────────────────────────────────────────
# Rarity-tint helpers
# ─────────────────────────────────────────────────────────────────────────────

_RARITY_TINTS = {
    "COMMON": (180, 175, 170),
    "RARE":   (80,  150, 255),
    "EPIC":   (200, 80,  255),
    "UNIQUE": (255, 200, 50),
}


def _rarity_accent(rarity_name):
    return _RARITY_TINTS.get(rarity_name, _RARITY_TINTS["COMMON"])


# ─────────────────────────────────────────────────────────────────────────────
# Per-subtype / per-type drawing functions
# ─────────────────────────────────────────────────────────────────────────────

def _draw_rat(surf, rng, accent):
    # Background: sewer/dungeon browns
    _bg_gradient(surf, (35, 28, 20), (55, 45, 32))
    _dither(surf, 0, 0, COLS, ROWS, (50, 40, 28), 0.12, rng)

    fur   = (115, 98, 82)
    fur_l = _lighter(fur, 25)
    fur_d = _darker(fur, 25)
    pink  = (210, 140, 130)
    eye   = (220, 60, 60)
    tail  = (175, 130, 110)
    shadow= (40, 30, 20)

    # Body – fat oval in centre
    _circle(surf, 12, 19, 6, fur_d)
    _circle(surf, 12, 19, 5, fur)
    _circle(surf, 11, 18, 4, fur_l)

    # Head – circle top of body
    _circle(surf, 12, 12, 4, fur_d)
    _circle(surf, 12, 12, 3, fur)
    _circle(surf, 11, 11, 2, fur_l)

    # Ears
    _circle(surf,  9, 9, 3, fur_d)
    _circle(surf,  9, 9, 2, pink)
    _circle(surf, 15, 9, 3, fur_d)
    _circle(surf, 15, 9, 2, pink)

    # Snout
    _rect(surf, 13, 13, 3, 2, fur)
    _rect(surf, 15, 14, 2, 1, pink)

    # Eyes
    _p(surf, 10, 12, eye)
    _p(surf, 13, 12, eye)
    _p(surf, 10, 11, (255, 200, 200))  # eye shine

    # Front legs
    _vline(surf, 10, 22, 3, fur_d)
    _vline(surf, 14, 22, 3, fur_d)
    _p(surf, 9,  25, fur_d)
    _p(surf, 15, 25, fur_d)

    # Hind legs
    _vline(surf, 9,  24, 3, fur_d)
    _vline(surf, 15, 24, 3, fur_d)

    # Tail – curving down-right
    for i in range(8):
        c = 17 + (i // 2)
        r = 21 + i
        _p(surf, c, r, tail)

    # Accent glow
    _p(surf, 11, 11, accent)


def _draw_bird(surf, rng, accent):
    # Sky gradient
    _bg_gradient(surf, (40, 80, 140), (20, 40, 90))
    _dither(surf, 0, 0, COLS, ROWS, (80, 120, 180), 0.06, rng)

    body  = (200, 165, 80) if rng.random() < 0.5 else (220, 220, 230)
    body_d= _darker(body, 40)
    body_l= _lighter(body, 30)
    beak  = (255, 180, 30)
    eye   = (20, 20, 20)
    wing  = _darker(body, 20)

    # Left wing spread
    _rect(surf, 2, 14, 7, 2, wing)
    _rect(surf, 1, 15, 5, 2, _darker(wing, 20))
    _rect(surf, 3, 13, 4, 1, body_l)

    # Right wing spread
    _rect(surf, 16, 14, 7, 2, wing)
    _rect(surf, 18, 15, 5, 2, _darker(wing, 20))
    _rect(surf, 17, 13, 4, 1, body_l)

    # Body
    _circle(surf, 12, 17, 4, body_d)
    _circle(surf, 12, 17, 3, body)
    _circle(surf, 11, 16, 2, body_l)

    # Head
    _circle(surf, 12, 11, 3, body_d)
    _circle(surf, 12, 11, 2, body)
    _p(surf, 11, 10, body_l)

    # Eye
    _p(surf, 11, 10, eye)
    _p(surf, 10, 10, (255, 255, 255))

    # Beak
    _rect(surf, 13, 11, 3, 1, beak)
    _p(surf, 15, 12, beak)

    # Tail feathers
    _rect(surf, 10, 20, 5, 2, wing)
    _p(surf, 9,  21, _darker(wing, 20))
    _p(surf, 15, 21, _darker(wing, 20))

    # Feet
    _p(surf, 11, 22, body_d)
    _p(surf, 13, 22, body_d)
    _p(surf, 10, 23, body_d)
    _p(surf, 14, 23, body_d)

    # Accent feather tip
    _p(surf, 2, 14, accent)
    _p(surf, 21, 14, accent)


def _draw_beast(surf, rng, accent):
    # Forest/earth bg
    _bg_gradient(surf, (30, 55, 30), (15, 28, 15))
    _dither(surf, 0, 0, COLS, ROWS, (50, 80, 40), 0.10, rng)

    fur   = (160, 120, 70) if rng.random() < 0.5 else (110, 90, 60)
    fur_l = _lighter(fur, 30)
    fur_d = _darker(fur, 30)
    claw  = (220, 210, 190)
    eye   = (210, 150, 30)
    mane  = _darker(fur, 50)

    # Body – wide rect
    _rect(surf, 6, 17, 14, 8, fur_d)
    _rect(surf, 7, 16, 12, 8, fur)
    _rect(surf, 8, 15, 10, 7, fur_l)

    # Head
    _circle(surf, 12, 12, 5, fur_d)
    _circle(surf, 12, 12, 4, fur)
    _circle(surf, 11, 11, 3, fur_l)

    # Mane around head
    _circle(surf, 12, 12, 6, mane, hollow=True)

    # Ears/horns
    _vline(surf, 9,  7, 3, fur_d)
    _vline(surf, 15, 7, 3, fur_d)
    _p(surf, 9, 7, mane)
    _p(surf, 15, 7, mane)

    # Eyes
    _p(surf, 10, 11, eye)
    _p(surf, 14, 11, eye)
    _p(surf, 10, 10, (255, 255, 200))

    # Snout
    _rect(surf, 10, 13, 5, 2, fur_d)
    _p(surf, 11, 14, mane)
    _p(surf, 13, 14, mane)

    # Legs (4)
    _vline(surf, 8,  25, 5, fur_d)
    _vline(surf, 11, 25, 5, fur_d)
    _vline(surf, 14, 25, 5, fur_d)
    _vline(surf, 17, 25, 5, fur_d)

    # Claws
    for cx in (8, 11, 14, 17):
        _p(surf, cx, 30, claw)
        _p(surf, cx+1, 30, claw)

    # Tail
    for i in range(5):
        _p(surf, 19 + i, 22 - i, fur)

    # Accent eyes
    _p(surf, 10, 11, accent)
    _p(surf, 14, 11, accent)


def _draw_merchant(surf, rng, accent):
    # Market warmth
    _bg_gradient(surf, (130, 90, 40), (70, 45, 20))
    _dither(surf, 0, 0, COLS, ROWS, (160, 110, 50), 0.08, rng)

    skin  = (220, 180, 130)
    robe  = (140, 50, 50) if rng.random() < 0.5 else (60, 80, 140)
    robe_d= _darker(robe, 40)
    gold  = (220, 175, 30)
    bag   = (160, 130, 80)
    hat   = _darker(robe, 20)

    # Hat
    _rect(surf, 9, 4, 8, 2, hat)
    _rect(surf, 8, 6, 10, 1, hat)

    # Head
    _circle(surf, 12, 10, 3, skin)
    _p(surf, 11, 9, _lighter(skin, 20))

    # Eyes & smile
    _p(surf, 11, 9, (60, 30, 10))
    _p(surf, 13, 9, (60, 30, 10))
    _p(surf, 11, 11, robe_d)
    _p(surf, 13, 11, robe_d)

    # Body/robe
    _rect(surf, 8, 13, 10, 11, robe_d)
    _rect(surf, 9, 13,  8, 10, robe)
    _rect(surf, 10, 13, 6,  9, _lighter(robe, 20))

    # Belt
    _hline(surf, 8, 18, 10, gold)

    # Arms
    _vline(surf, 7, 14, 6, robe_d)
    _vline(surf, 17, 14, 6, robe_d)

    # Bags
    _rect(surf, 4, 16, 4, 5, bag)
    _rect(surf, 5, 17, 2, 3, _lighter(bag, 20))
    _rect(surf, 18, 16, 4, 5, bag)
    _rect(surf, 19, 17, 2, 3, _lighter(bag, 20))

    # Coin stacks
    _circle(surf, 6, 22, 2, gold)
    _p(surf, 5, 22, _lighter(gold, 30))

    # Legs
    _vline(surf, 10, 24, 5, robe_d)
    _vline(surf, 13, 24, 5, robe_d)

    # Shoes
    _rect(surf, 9,  29, 3, 1, (50, 35, 20))
    _rect(surf, 13, 29, 3, 1, (50, 35, 20))

    _p(surf, 12, 9, accent)


def _draw_soldier(surf, rng, accent):
    # Stone castle bg
    _bg_gradient(surf, (65, 65, 75), (35, 35, 45))
    _dither(surf, 0, 0, COLS, ROWS, (80, 80, 90), 0.10, rng)

    steel = (160, 168, 180)
    steel_d = _darker(steel, 40)
    steel_l = _lighter(steel, 40)
    red   = (180, 40, 40) if rng.random() < 0.5 else (40, 80, 180)
    gold  = (200, 170, 50)

    # Helm
    _circle(surf, 12, 9, 4, steel_d)
    _circle(surf, 12, 9, 3, steel)
    _rect(surf, 9, 10, 7, 2, steel)      # visor area
    _rect(surf, 10, 11, 5, 1, (30, 30, 30))  # visor slit
    _p(surf, 12, 6, gold)                    # plume base
    _vline(surf, 12, 3, 3, (200, 60, 60))    # plume feather

    # Gorget / neck
    _rect(surf, 10, 13, 6, 2, steel_d)

    # Torso / breastplate
    _rect(surf, 7, 15, 12, 8, steel_d)
    _rect(surf, 8, 15, 10, 7, steel)
    _rect(surf, 9, 15, 8, 6, _lighter(steel, 15))
    # Cloak/tabard
    _rect(surf, 9, 16, 8, 5, red)
    _p(surf, 12, 18, gold)  # crest

    # Shield (left side)
    _rect(surf, 3, 15, 5, 7, steel_d)
    _rect(surf, 4, 16, 3, 5, steel)
    _diamond(surf, 5, 18, 2, red)
    _p(surf, 5, 18, gold)

    # Sword (right side)
    _vline(surf, 19, 10, 14, steel_l)
    _hline(surf, 17, 16, 5, gold)  # crossguard
    _rect(surf, 18, 22, 3, 3, (100, 80, 40))  # handle

    # Legs
    _rect(surf, 9, 23, 5, 6, steel_d)
    _rect(surf, 13, 23, 4, 6, steel_d)
    _rect(surf, 9, 24, 4, 5, steel)
    _rect(surf, 13, 24, 3, 5, steel)

    # Boots
    _rect(surf, 8,  29, 6, 2, (40, 30, 20))
    _rect(surf, 13, 29, 5, 2, (40, 30, 20))

    _p(surf, 12, 6, accent)


def _draw_demon(surf, rng, accent):
    # Hellfire bg
    _bg_gradient(surf, (80, 10, 10), (20, 5, 5))
    _dither(surf, 0, 0, COLS, ROWS, (100, 20, 5), 0.10, rng)

    body  = (80, 30, 80)
    body_d= _darker(body, 30)
    body_l= _lighter(body, 30)
    wing  = (50, 15, 50)
    horn  = (200, 180, 140)
    eye   = (255, 80, 0)
    claw  = (180, 160, 120)

    # Bat wings (behind body)
    # Left wing
    for i in range(8):
        _p(surf, 4 - (i // 3), 14 + i, wing)
        _p(surf, 5 + i // 2, 13 + i, wing)
    # Right wing
    for i in range(8):
        _p(surf, 20 + (i // 3), 14 + i, wing)
        _p(surf, 19 - i // 2, 13 + i, wing)
    _rect(surf, 3, 14, 6, 8, wing)
    _rect(surf, 17, 14, 6, 8, wing)

    # Body
    _circle(surf, 12, 19, 6, body_d)
    _circle(surf, 12, 19, 5, body)
    _circle(surf, 11, 18, 4, body_l)

    # Head
    _circle(surf, 12, 12, 4, body_d)
    _circle(surf, 12, 12, 3, body)
    _circle(surf, 11, 11, 2, body_l)

    # Horns
    _vline(surf, 9,  6, 4, horn)
    _p(surf, 8, 5, horn)
    _p(surf, 8, 4, _lighter(horn, 20))
    _vline(surf, 15, 6, 4, horn)
    _p(surf, 16, 5, horn)
    _p(surf, 16, 4, _lighter(horn, 20))

    # Eyes (glowing)
    _p(surf, 10, 11, eye)
    _p(surf, 14, 11, eye)
    _p(surf, 10, 10, _lighter(eye, 60))
    _p(surf, 14, 10, _lighter(eye, 60))

    # Mouth/fangs
    _p(surf, 11, 14, (20, 5, 5))
    _p(surf, 12, 14, (20, 5, 5))
    _p(surf, 13, 14, (20, 5, 5))
    _p(surf, 11, 15, horn)  # left fang
    _p(surf, 13, 15, horn)  # right fang

    # Claws
    _vline(surf, 8,  23, 5, body_d)
    _vline(surf, 16, 23, 5, body_d)
    _p(surf, 7,  28, claw)
    _p(surf, 8,  28, claw)
    _p(surf, 16, 28, claw)
    _p(surf, 17, 28, claw)

    # Tail
    for i in range(6):
        _p(surf, 18 + i, 23 + i, body_d)
    _diamond(surf, 23, 29, 1, horn)

    _p(surf, 10, 11, accent)
    _p(surf, 14, 11, accent)


def _draw_noble(surf, rng, accent):
    # Velvet chamber bg
    _bg_gradient(surf, (55, 20, 75), (25, 8, 40))
    _dither(surf, 0, 0, COLS, ROWS, (80, 30, 100), 0.07, rng)

    skin  = (225, 185, 140)
    robe  = (110, 30, 130) if rng.random() < 0.5 else (20, 60, 140)
    robe_l= _lighter(robe, 40)
    gold  = (215, 175, 30)
    cape  = _darker(robe, 30)

    # Crown
    _hline(surf, 9, 5, 8, gold)
    for i in range(3):
        _p(surf, 9 + i*3, 4, gold)
        _p(surf, 9 + i*3, 3, gold)
    # Jewels on crown
    _p(surf, 10, 3, (200, 50, 50))
    _p(surf, 13, 3, (50, 180, 50))
    _p(surf, 16, 3, (50, 50, 200))

    # Head
    _circle(surf, 12, 10, 3, skin)
    _p(surf, 11, 9, _lighter(skin, 20))

    # Hair
    _hline(surf, 9, 7, 8, (80, 50, 20))
    _p(surf, 8, 8, (80, 50, 20))
    _p(surf, 16, 8, (80, 50, 20))

    # Eyes & features
    _p(surf, 11, 10, (60, 40, 20))
    _p(surf, 13, 10, (60, 40, 20))
    _p(surf, 12, 12, (160, 80, 60))  # mouth

    # Cape / cloak (wide, flowing)
    _rect(surf, 5, 13, 16, 14, cape)
    _rect(surf, 6, 14, 14, 12, robe)
    _rect(surf, 8, 14, 10, 11, robe_l)

    # Robe centre detail
    _vline(surf, 12, 15, 9, gold)
    _hline(surf, 9, 20, 7, gold)

    # Arms
    _vline(surf, 6, 14, 8, cape)
    _vline(surf, 18, 14, 8, cape)

    # Hands
    _circle(surf, 6, 22, 2, skin)
    _circle(surf, 18, 22, 2, skin)

    # Sceptre in right hand
    _vline(surf, 19, 15, 10, gold)
    _diamond(surf, 19, 14, 2, accent)

    # Legs
    _vline(surf, 10, 27, 4, robe)
    _vline(surf, 13, 27, 4, robe)

    # Shoes
    _rect(surf, 9,  31, 4, 1, (30, 20, 10))
    _rect(surf, 13, 31, 4, 1, (30, 20, 10))


def _draw_mage(surf, rng, accent):
    # Arcane starfield bg
    _bg_gradient(surf, (10, 20, 60), (5, 5, 30))
    # Stars
    for _ in range(20):
        c = rng.randint(0, COLS - 1)
        r = rng.randint(0, ROWS // 2)
        _p(surf, c, r, (220, 220, 255))

    skin  = (220, 190, 145)
    robe  = (30, 60, 160)
    robe_l= _lighter(robe, 50)
    hat_c = (20, 40, 120)
    gold  = (200, 180, 40)
    glow  = (180, 220, 255)
    staff = (110, 80, 40)

    # Pointy hat (tall)
    _vline(surf, 12, 1, 5, hat_c)          # tip
    _rect(surf, 10, 6, 6, 2, hat_c)
    _rect(surf, 9, 8, 8, 2, hat_c)
    _hline(surf, 8, 10, 10, hat_c)         # brim
    _p(surf, 12, 4, gold)                  # star on hat

    # Head
    _circle(surf, 12, 13, 3, skin)
    _p(surf, 11, 12, _lighter(skin, 20))

    # Beard
    _rect(surf, 10, 15, 5, 3, (200, 200, 200))
    _p(surf, 9, 16, (200, 200, 200))
    _p(surf, 15, 16, (200, 200, 200))

    # Eyes
    _p(surf, 11, 12, (50, 100, 200))
    _p(surf, 13, 12, (50, 100, 200))
    _p(surf, 11, 11, (255, 255, 255))

    # Robe body
    _rect(surf, 8, 17, 10, 12, _darker(robe, 20))
    _rect(surf, 9, 17, 8, 11, robe)
    _rect(surf, 10, 17, 6, 10, robe_l)

    # Star/rune on robe chest
    _p(surf, 12, 21, gold)
    _p(surf, 11, 20, gold)
    _p(surf, 13, 20, gold)
    _p(surf, 11, 22, gold)
    _p(surf, 13, 22, gold)

    # Staff (right side)
    _vline(surf, 19, 9, 20, staff)
    # Orb atop staff
    _circle(surf, 19, 8, 3, _darker(glow, 40))
    _circle(surf, 19, 8, 2, glow)
    _p(surf, 19, 7, (255, 255, 255))

    # Arms
    _vline(surf, 7, 18, 7, robe)
    _vline(surf, 18, 18, 7, robe)

    # Hands
    _p(surf, 7, 25, skin)
    _p(surf, 18, 25, skin)

    # Magic sparks from hand
    _p(surf, 6, 24, accent)
    _p(surf, 6, 26, accent)
    _p(surf, 5, 25, accent)

    # Legs
    _vline(surf, 10, 29, 3, _darker(robe, 20))
    _vline(surf, 14, 29, 3, _darker(robe, 20))


def _draw_angel(surf, rng, accent):
    # Heavenly glow bg
    _bg_gradient(surf, (240, 235, 210), (200, 190, 160))
    _dither(surf, 0, 0, COLS, ROWS, (255, 250, 230), 0.15, rng)

    white = (248, 248, 250)
    cream = (235, 225, 200)
    gold  = (210, 175, 30)
    wing  = (200, 215, 240)
    skin  = (230, 195, 155)
    glow  = (255, 250, 180)

    # Large feathered wings (behind body)
    # Left wing
    for i in range(10):
        for j in range(max(0, 4 - i // 2)):
            _p(surf, 4 - j, 13 + i, wing)
    _rect(surf, 2, 13, 7, 10, wing)
    # Feather tips
    for i in range(0, 10, 2):
        _p(surf, 2, 13 + i, cream)
        _p(surf, 1, 14 + i, cream)

    # Right wing
    _rect(surf, 17, 13, 7, 10, wing)
    for i in range(0, 10, 2):
        _p(surf, 21, 13 + i, cream)
        _p(surf, 22, 14 + i, cream)

    # Halo
    _circle(surf, 12, 7, 4, gold, hollow=True)
    _p(surf, 12, 7, glow)

    # Head
    _circle(surf, 12, 11, 3, skin)
    _p(surf, 11, 10, _lighter(skin, 20))

    # Hair (golden)
    _hline(surf, 9, 8, 8, gold)
    _p(surf, 9, 9, gold)
    _p(surf, 15, 9, gold)

    # Eyes (serene)
    _p(surf, 11, 11, (80, 100, 180))
    _p(surf, 13, 11, (80, 100, 180))
    _p(surf, 11, 10, (255, 255, 255))

    # Robe body
    _rect(surf, 8, 14, 10, 14, cream)
    _rect(surf, 9, 14, 8, 13, white)
    _rect(surf, 10, 15, 6, 12, _lighter(white, 10))

    # Belt (gold)
    _hline(surf, 9, 20, 8, gold)

    # Cross / symbol on chest
    _vline(surf, 12, 16, 5, gold)
    _hline(surf, 11, 18, 3, gold)

    # Arms (white)
    _vline(surf, 7, 15, 7, white)
    _vline(surf, 17, 15, 7, white)

    # Hands (praying / reaching up)
    _circle(surf, 7, 22, 2, skin)
    _circle(surf, 17, 22, 2, skin)

    # Glow aura
    _circle(surf, 12, 18, 8, (*glow[:3],), hollow=True)

    _p(surf, 12, 7, accent)


def _draw_wurm(surf, rng, accent):
    # Underground earth bg
    _bg_gradient(surf, (45, 35, 20), (20, 15, 8))
    _dither(surf, 0, 0, COLS, ROWS, (60, 45, 25), 0.12, rng)

    scale_c = (80, 120, 50) if rng.random() < 0.5 else (60, 100, 60)
    scale_d = _darker(scale_c, 30)
    scale_l = _lighter(scale_c, 30)
    belly   = _lighter(scale_c, 50)
    eye     = (200, 200, 30)

    # Head (top-centre)
    _circle(surf, 12, 7, 5, scale_d)
    _circle(surf, 12, 7, 4, scale_c)
    _circle(surf, 11, 6, 3, scale_l)

    # Jaws / fangs
    _rect(surf, 9, 9, 7, 3, scale_d)
    _p(surf, 9, 12, belly)
    _p(surf, 14, 12, belly)
    _p(surf, 9, 12, scale_c)   # left fang
    _p(surf, 15, 12, scale_c)  # right fang

    # Eyes (slitted)
    _p(surf, 10, 6, eye)
    _p(surf, 14, 6, eye)
    _p(surf, 10, 5, _lighter(eye, 40))

    # Spine ridge
    _vline(surf, 12, 2, 4, scale_d)
    _p(surf, 11, 2, scale_d)
    _p(surf, 13, 2, scale_d)

    # Body – S-curve
    # Segment 1 (left)
    for r in range(13, 18):
        c = 12 - (r - 13) * 2
        _circle(surf, max(4, c), r, 3, scale_d)
        _circle(surf, max(4, c), r, 2, scale_c)
        _p(surf, max(4, c), r, belly)

    # Segment 2 (right)
    for r in range(18, 24):
        c = 4 + (r - 18) * 2
        _circle(surf, min(20, c), r, 3, scale_d)
        _circle(surf, min(20, c), r, 2, scale_c)
        _p(surf, min(20, c), r, belly)

    # Tail
    for i in range(4):
        _p(surf, 20 - i, 24 + i, scale_c)
        _p(surf, 21 - i, 24 + i, scale_d)

    # Scale pattern dots
    for r in range(14, 24, 2):
        for c in range(4, 20, 3):
            if rng.random() < 0.4:
                _p(surf, c, r, scale_l)

    _p(surf, 10, 6, accent)


def _draw_plant(surf, rng, accent):
    # Garden bg
    _bg_gradient(surf, (40, 80, 30), (15, 45, 15))
    _dither(surf, 0, 0, COLS, ROWS, (60, 100, 40), 0.10, rng)

    stem  = (50, 130, 40)
    leaf  = (70, 170, 50)
    leaf_l= _lighter(leaf, 30)
    petal = (220, 60, 80) if rng.random() < 0.5 else (220, 190, 30)
    petal_l= _lighter(petal, 30)
    centre= (240, 200, 30)
    dirt  = (90, 65, 40)

    # Dirt mound
    _rect(surf, 7, 27, 12, 4, dirt)
    _rect(surf, 8, 26, 10, 1, _lighter(dirt, 20))

    # Main stem
    _vline(surf, 12, 12, 15, stem)
    _p(surf, 11, 13, stem)
    _p(surf, 13, 14, stem)

    # Leaves
    # Left leaf
    _rect(surf, 6, 16, 6, 4, leaf)
    _rect(surf, 7, 15, 4, 4, leaf_l)
    _hline(surf, 6, 18, 5, stem)  # leaf vein

    # Right leaf
    _rect(surf, 13, 19, 6, 4, leaf)
    _rect(surf, 13, 18, 5, 4, leaf_l)
    _hline(surf, 13, 21, 5, stem)  # leaf vein

    # Flower (at top)
    # Petals
    for angle_idx in range(6):
        angle = angle_idx * math.pi / 3
        pc = int(12 + 4 * math.cos(angle))
        pr = int(8  + 4 * math.sin(angle))
        _circle(surf, pc, pr, 2, petal)
        _p(surf, pc, pr, petal_l)

    # Flower centre
    _circle(surf, 12, 8, 2, centre)
    _p(surf, 12, 8, _lighter(centre, 30))

    _p(surf, 12, 8, accent)


def _draw_relic(surf, rng, accent, name=""):
    """Generic artifact/item art; picks one of several shapes by card name hash."""
    _bg_gradient(surf, (30, 25, 40), (10, 8, 20))
    _dither(surf, 0, 0, COLS, ROWS, (50, 40, 60), 0.08, rng)

    metal   = (170, 168, 175)
    metal_d = _darker(metal, 50)
    metal_l = _lighter(metal, 50)
    gold    = (210, 180, 40)
    glow    = accent
    gem     = (60, 200, 255) if rng.random() < 0.33 else (200, 60, 200)

    kind = hash(name) % 6

    if kind == 0:  # Sword
        # Blade
        _vline(surf, 12, 4, 18, metal)
        _vline(surf, 11, 4, 17, metal_d)
        _vline(surf, 13, 4, 17, metal_l)
        _p(surf, 12, 3, metal_l)   # tip
        # Crossguard
        _hline(surf, 8, 18, 9, gold)
        _rect(surf, 9, 17, 7, 1, _lighter(gold, 20))
        # Handle
        _rect(surf, 11, 19, 3, 5, (100, 75, 40))
        _hline(surf, 11, 21, 3, gold)
        # Pommel
        _circle(surf, 12, 25, 2, gold)
        _p(surf, 12, 24, _lighter(gold, 30))
        # Gem on crossguard
        _p(surf, 12, 17, gem)

    elif kind == 1:  # Shield
        _circle(surf, 12, 16, 8, metal_d)
        _circle(surf, 12, 16, 7, metal)
        _circle(surf, 12, 16, 6, _lighter(metal, 10))
        # Boss
        _circle(surf, 12, 16, 2, gold)
        # Rim details
        _circle(surf, 12, 16, 8, gold, hollow=True)
        # Emblem
        _vline(surf, 12, 10, 12, gold)
        _hline(surf, 8, 16, 9, gold)
        _p(surf, 12, 16, gem)

    elif kind == 2:  # Orb / crystal
        _circle(surf, 12, 14, 7, (50, 20, 80))
        _circle(surf, 12, 14, 6, (100, 50, 150))
        _circle(surf, 12, 14, 5, (150, 80, 200))
        _circle(surf, 11, 12, 3, _lighter((150, 80, 200), 40))
        _p(surf, 10, 11, (255, 255, 255))
        # Stand
        _rect(surf, 10, 21, 5, 2, metal_d)
        _rect(surf, 9, 23, 6, 1, gold)
        # Glow rays
        for i in range(6):
            angle = i * math.pi / 3
            rc = int(12 + 9 * math.cos(angle))
            rr = int(14 + 9 * math.sin(angle))
            _p(surf, rc, rr, glow)

    elif kind == 3:  # Scroll
        _rect(surf, 8, 8, 10, 16, (200, 175, 120))
        _rect(surf, 9, 9, 8, 14, (230, 210, 160))
        # Rolled ends
        _circle(surf, 12, 8, 3, (160, 130, 80))
        _circle(surf, 12, 24, 3, (160, 130, 80))
        # Text lines
        for row in range(11, 22, 2):
            _hline(surf, 10, row, 6, (130, 100, 60))
        # Seal
        _circle(surf, 12, 16, 2, gold)
        _p(surf, 12, 16, gem)

    elif kind == 4:  # Coin / medallion
        _circle(surf, 12, 16, 8, (120, 100, 20))
        _circle(surf, 12, 16, 7, gold)
        _circle(surf, 12, 16, 6, _lighter(gold, 20))
        _circle(surf, 12, 16, 4, (160, 130, 20))
        # Face embossed
        _circle(surf, 12, 14, 2, _lighter(gold, 30))
        _hline(surf, 10, 18, 5, (160, 130, 20))
        # Rim notches
        for i in range(12):
            angle = i * math.pi / 6
            rc = int(12 + 8 * math.cos(angle))
            rr = int(16 + 8 * math.sin(angle))
            _p(surf, rc, rr, _lighter(gold, 40))

    else:  # Helm
        _circle(surf, 12, 14, 7, metal_d)
        _circle(surf, 12, 14, 6, metal)
        _circle(surf, 12, 12, 5, _lighter(metal, 15))
        # Visor
        _rect(surf, 8, 16, 10, 3, (30, 30, 30))
        _hline(surf, 9, 17, 8, (50, 50, 50))
        # Plume
        _vline(surf, 12, 5, 4, (180, 40, 40))
        _rect(surf, 11, 4, 3, 2, (200, 60, 60))
        # Cheek guards
        _rect(surf, 6, 16, 3, 5, metal_d)
        _rect(surf, 17, 16, 3, 5, metal_d)
        _p(surf, 12, 11, gold)  # crest gem

    # Glow outline around the relic
    _circle(surf, 12, 16, 9, glow, hollow=True)


def _draw_support(surf, rng, accent, name=""):
    """Spell / support card art (book, runic circle, potion, etc.)."""
    _bg_gradient(surf, (15, 15, 50), (8, 5, 30))
    # Arcane mist dither
    _dither(surf, 0, 0, COLS, ROWS, (40, 20, 80), 0.12, rng)

    gold  = (210, 180, 40)
    glow  = accent
    light = (180, 220, 255)

    kind = hash(name) % 5

    if kind == 0:  # Open spell book
        # Book body
        _rect(surf, 4, 11, 18, 14, (100, 75, 40))
        _rect(surf, 5, 12, 8, 12, (230, 210, 160))   # left page
        _rect(surf, 13, 12, 8, 12, (220, 200, 150))  # right page
        # Spine
        _rect(surf, 12, 11, 2, 14, (70, 50, 25))
        # Text lines left page
        for r in range(14, 23, 2):
            _hline(surf, 6, r, 5, (160, 130, 80))
        # Rune circle right page
        _circle(surf, 17, 18, 4, gold, hollow=True)
        _p(surf, 17, 18, glow)
        # Cover decorations
        _p(surf, 4, 11, glow)
        _p(surf, 21, 11, glow)
        _p(surf, 4, 24, gold)
        _p(surf, 21, 24, gold)
        # Magic emanating upward
        for c in (9, 12, 15):
            for r in range(4, 11, 2):
                if rng.random() < 0.6:
                    _p(surf, c, r, glow)

    elif kind == 1:  # Runic circle
        # Outer circle
        _circle(surf, 12, 16, 10, gold, hollow=True)
        _circle(surf, 12, 16, 8,  glow, hollow=True)
        # Inner star / pentagram
        for i in range(5):
            angle = i * 2 * math.pi / 5 - math.pi / 2
            rc = int(12 + 6 * math.cos(angle))
            rr = int(16 + 6 * math.sin(angle))
            _p(surf, rc, rr, gold)
            _p(surf, rc, rr - 1, light)
        # Runes around circle
        for i in range(8):
            angle = i * math.pi / 4
            rc = int(12 + 9 * math.cos(angle))
            rr = int(16 + 9 * math.sin(angle))
            _p(surf, rc, rr, light)
        # Central gem
        _circle(surf, 12, 16, 2, glow)
        _p(surf, 12, 15, (255, 255, 255))

    elif kind == 2:  # Potion / vial
        # Vial body
        _rect(surf, 9, 13, 8, 13, (50, 50, 80))
        _rect(surf, 10, 14, 6, 11, (80, 80, 120))
        _rect(surf, 10, 15, 6, 9, glow)        # glowing liquid
        _rect(surf, 10, 14, 6, 3, (120, 120, 180))  # neck
        # Cork
        _rect(surf, 10, 12, 6, 2, (130, 100, 60))
        # Highlights
        _vline(surf, 11, 15, 8, _lighter(glow[:3], 50))
        _p(surf, 11, 15, (255, 255, 255))
        # Bubbles
        for _ in range(5):
            bc = rng.randint(11, 14)
            br = rng.randint(16, 22)
            _p(surf, bc, br, _lighter(glow[:3], 60))
        # Vapour wisps above
        for c in (9, 12, 15):
            for r in range(6, 12, 2):
                if rng.random() < 0.5:
                    _p(surf, c, r, glow)
        # Stand
        _rect(surf, 8, 26, 10, 2, (80, 60, 30))

    elif kind == 3:  # Lightning bolt spell
        bolt = (255, 220, 50)
        # Background glow
        _circle(surf, 12, 16, 10, (40, 30, 0))
        # Bolt shape (Z-shape)
        _hline(surf, 9, 7, 7, bolt)
        for r in range(7, 16):
            _p(surf, 15 - r + 7, r, bolt)
            _p(surf, 16 - r + 7, r, bolt)
        _hline(surf, 7, 16, 7, bolt)
        # Glow around bolt
        for r in range(6, 18):
            for c in range(6, 18):
                vc = (c - 12)
                vr = (r - 12)
                if 0 < abs(vc) + abs(vr) <= 2:
                    _p(surf, c, r, _blend(bolt, (0, 0, 0), 0.7))
        # Sparks
        for _ in range(8):
            sc = rng.randint(5, 18)
            sr = rng.randint(5, 20)
            _p(surf, sc, sr, bolt)

    else:  # Coin / treasure pile
        _bg_gradient(surf, (70, 55, 20), (40, 30, 8))
        _dither(surf, 0, 0, COLS, ROWS, (90, 70, 25), 0.10, rng)
        coin_g = (215, 180, 30)
        # Coin pile rows
        for i in range(3):
            row_c = 10 + i * 3
            count = 3 + i * 2
            start_c = (COLS - count * 2) // 2
            for j in range(count):
                _circle(surf, start_c + j * 2, row_c, 2, coin_g)
                _p(surf, start_c + j * 2, row_c - 1, _lighter(coin_g, 40))
        # Gems scattered
        for _ in range(5):
            gc = rng.randint(5, 18)
            gr = rng.randint(19, 24)
            _circle(surf, gc, gr, 1, glow)

    # Arcane glow ring
    _circle(surf, 12, 16, 11, glow, hollow=True)


def _draw_null_unit(surf, rng, accent):
    """Generic humanoid / creature for NULL-subtype units."""
    _bg_gradient(surf, (45, 40, 55), (20, 18, 28))
    _dither(surf, 0, 0, COLS, ROWS, (60, 55, 70), 0.08, rng)

    body_c = (100, 80, 60) if rng.random() < 0.5 else (60, 80, 100)
    body_d = _darker(body_c, 30)
    body_l = _lighter(body_c, 30)
    skin   = (210, 175, 130)

    # Simple silhouette: head + body
    # Head
    _circle(surf, 12, 11, 4, body_d)
    _circle(surf, 12, 11, 3, body_c)
    _circle(surf, 11, 10, 2, body_l)
    # Eyes
    _p(surf, 11, 11, accent)
    _p(surf, 13, 11, accent)
    # Body
    _rect(surf, 8, 15, 10, 10, body_d)
    _rect(surf, 9, 15, 8, 9, body_c)
    _rect(surf, 10, 15, 6, 8, body_l)
    # Arms
    _vline(surf, 7, 16, 7, body_d)
    _vline(surf, 17, 16, 7, body_d)
    # Hands
    _circle(surf, 7, 23, 2, skin)
    _circle(surf, 17, 23, 2, skin)
    # Legs
    _vline(surf, 10, 25, 6, body_d)
    _vline(surf, 14, 25, 6, body_d)
    # Feet
    _hline(surf, 9, 31, 3, _darker(body_c, 40))
    _hline(surf, 14, 31, 3, _darker(body_c, 40))
    # Belt / detail
    _hline(surf, 9, 20, 8, accent)


# ─────────────────────────────────────────────────────────────────────────────
# Main dispatcher
# ─────────────────────────────────────────────────────────────────────────────

def _make_surface():
    surf = pygame.Surface((ART_W, ART_H), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    return surf


def generate_card_art(card):
    """
    Generate pixel art for a single CardTemplate.
    Returns a 120×160 pygame.Surface.
    Deterministic: same card → same art.
    """
    rng = random.Random(hash(card.name) & 0xFFFFFFFF)
    surf = _make_surface()

    rarity_name = card.rarity.name if hasattr(card, "rarity") else "COMMON"
    accent = _rarity_accent(rarity_name)

    subtype = card.subtype.name if hasattr(card, "subtype") else "NULL"
    ctype   = card.card_type.name if hasattr(card, "card_type") else "UNIT"

    if ctype == "RELIC":
        _draw_relic(surf, rng, accent, card.name)
    elif ctype == "SUPPORT":
        _draw_support(surf, rng, accent, card.name)
    elif subtype == "RAT":
        _draw_rat(surf, rng, accent)
    elif subtype == "BIRD":
        _draw_bird(surf, rng, accent)
    elif subtype == "BEAST":
        _draw_beast(surf, rng, accent)
    elif subtype == "MERCHANT":
        _draw_merchant(surf, rng, accent)
    elif subtype == "SOLDIER":
        _draw_soldier(surf, rng, accent)
    elif subtype == "DEMON":
        _draw_demon(surf, rng, accent)
    elif subtype == "NOBLE":
        _draw_noble(surf, rng, accent)
    elif subtype == "MAGE":
        _draw_mage(surf, rng, accent)
    elif subtype == "ANGEL":
        _draw_angel(surf, rng, accent)
    elif subtype == "WURM":
        _draw_wurm(surf, rng, accent)
    elif subtype == "PLANT":
        _draw_plant(surf, rng, accent)
    else:
        _draw_null_unit(surf, rng, accent)

    # Add a subtle rarity-tint highlight at top (affects perceived colour warmth)
    _dither(surf, 0, 0, COLS, 4, accent, 0.08, rng)

    return surf


def populate_card_assets(card_assets: dict, all_cards):
    """
    Fill card_assets with generated pixel art for every card in all_cards.
    Only generates art if the key isn't already present (real PNG takes priority).
    """
    for card in all_cards:
        if card.name not in card_assets:
            card_assets[card.name] = generate_card_art(card)
