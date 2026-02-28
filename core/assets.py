import pygame
import os
from core.constants import TILE_SIZE, TILE_VILLAGE_START
from cards import ALL_CARDS


class Animation:
    def __init__(self, frames, duration, loop=True):
        self.frames = frames
        self.duration = duration
        self.loop = loop
        self.current_frame = 0
        self.timer = 0

    def update(self, dt):
        self.timer += dt
        if self.timer >= self.duration:
            self.timer = 0
            self.current_frame += 1
            if self.current_frame >= len(self.frames):
                self.current_frame = 0 if self.loop else len(self.frames) - 1

    def get_frame(self):
        if not self.frames:
            return None
        return self.frames[self.current_frame]


class AssetManager:
    def __init__(self):
        self.assets = {}
        self.asset_id_map = {}
        self.player_anims = {}
        self.card_assets = {}
        self.current_anim = None

    def load_all(self):
        self._load_sprites()
        self._load_card_icons()
        self._build_id_map()
        self._load_player_anims()
        self._load_card_art()
        self._generate_missing_card_art()

    def _load_card_icons(self):
        base_path = os.path.join("assets", "icons", "card_icons")
        if not os.path.exists(base_path):
            return

        # Map internal keys to filenames
        icon_map = {
            "icon_atk": "atk_sword.svg",
            "icon_def": "def_shielf.svg",
            "icon_coin": "coin.svg",
            "card_bg": "background.png"
        }

        for key, filename in icon_map.items():
            path = os.path.join(base_path, filename)
            if os.path.exists(path):
                try:
                    img = pygame.image.load(path).convert_alpha()
                    self.assets[key] = img
                except Exception as e:
                    print(f"Failed to load icon {filename}: {e}")


    def _load_sprite(self, name, size=None):
        path = os.path.join("assets", "sprites", f"{name}.png")
        if os.path.exists(path):
            try:
                img = pygame.image.load(path).convert_alpha()
                if size:
                    img = pygame.transform.scale(img, size)
                return img
            except Exception:
                pass
        return None

    def _load_sprites(self):
        ts = (TILE_SIZE, TILE_SIZE)

        for name in ["tent_tl", "tent_tm", "tent_tr", "tent_bl", "tent_ent", "tent_br"]:
            self.assets[name] = self._load_sprite(name, ts)

        self.assets["cactus"] = self._load_sprite("env_cactus", ts) or self._load_sprite("cactus", ts)

        self._env_asset_names = [
            "rock1", "rock2", "rock3", "rock4", "rock5", "rock6", "rock7", "rock8", "rock9", "rock10",
            "bush1", "bush2", "grass1", "grass2", "flower1", "cactus2", "cactus3", "cactus4", "palm_base", "palm_top",
            "pillar_base", "pillar_mid", "pillar_top", "wall_horiz", "wall_vert", "corner", "floor_tile1", "floor_tile2", "statue_head", "rubble",
            "skull", "ribcage", "bone1", "bone2", "fossil",
            "pot1", "pot2", "crate", "barrel", "sign", "fence_h", "fence_v", "campfire", "bedroll", "jug",
            "water1", "water2", "water_edge1", "water_edge2", "lilypad"
        ]

        village_names = []
        for s in ["wall_adobe", "wall_brick", "wall_stone"]:
            for suffix in ["_tl", "_tm", "_tr", "_ml", "_mm", "_mr", "_bl", "_bm", "_br"]:
                village_names.append(s + suffix)
        for r in ["roof_thatch", "roof_tile"]:
            for suffix in ["_tl", "_tm", "_tr"]:
                village_names.append(r + suffix)
        village_names.extend([
            "floor_wood", "floor_tile_w", "floor_tile_b", "floor_rug_r", "floor_rug_b",
            "floor_dirt", "floor_grass", "floor_water", "floor_lava", "floor_gold",
            "win_wood", "win_iron", "win_gold", "door_wood", "door_iron", "door_gold",
            "goods_apple", "goods_fish", "goods_bread", "goods_gem", "goods_potion", "stall_canopy",
            "table_round", "chair_front", "bed_top", "bed_bot",
            "pillar_gold", "altar", "trap_spikes", "cliff_v", "tree_dead",
            "item_key", "item_scroll", "item_heart", "item_mana", "item_coin"
        ])
        for i in range(19):
            village_names.append(f"gen_pot_{i}")
            village_names.append(f"gen_block_{i}")
            village_names.append(f"gen_tile_{i}")

        self._all_tile_names = self._env_asset_names + village_names

        for name in self._all_tile_names:
            sprite = self._load_sprite(name, ts)
            if sprite:
                self.assets[name] = sprite

        # Fill any tile that had no PNG with a procedurally generated surface
        self._generate_village_tiles(ts)

        self.assets["card_back"] = self._load_sprite("card_back", (120, 160))
        self.assets["npc_traveler"] = self._load_sprite("npc_traveler", (32, 32))
        self.assets["npc_merchant"] = self._load_sprite("npc_merchant", (32, 32))
        self.assets["npc_guard"] = self._load_sprite("npc_guard", (32, 32))
        self.assets["coin"] = self._load_sprite("coin", (24, 24))
        self.assets["cursor"] = self._load_sprite("cursor", (24, 24))
        self.assets["ui_panel"] = self._load_sprite("ui_panel")

    # ─────────────────────────────────────────────────────────────────────
    # PROCEDURAL TILE GENERATOR
    # Creates surfaces for every village tile that has no PNG on disk.
    # ─────────────────────────────────────────────────────────────────────
    def _generate_village_tiles(self, ts):
        import random as _rnd, math as _math, hashlib
        # ts may be passed as (w, h) tuple from _load_sprites; we need scalar
        if isinstance(ts, tuple):
            ts = ts[0]

        def rng_for(name):
            seed = int(hashlib.md5(name.encode()).hexdigest(), 16) % (2 ** 31)
            return _rnd.Random(seed)

        def lc(c1, c2, t):
            return tuple(max(0, min(255, int(c1[i] + (c2[i] - c1[i]) * t))) for i in range(3))

        def grad_v(s, c1, c2, x0=0, x1=None):
            if x1 is None:
                x1 = ts
            for x in range(x0, x1):
                t = (x - x0) / max(1, x1 - x0 - 1)
                pygame.draw.line(s, lc(c1, c2, t), (x, 0), (x, ts - 1))

        def grad_h(s, c1, c2, y0=0, y1=None):
            if y1 is None:
                y1 = ts
            for y in range(y0, y1):
                t = (y - y0) / max(1, y1 - y0 - 1)
                pygame.draw.line(s, lc(c1, c2, t), (0, y), (ts - 1, y))

        # ── helper: build a wall tile for one style+position ──────────────
        def make_wall(style, pos):
            s = pygame.Surface((ts, ts))

            # Palette per style
            if style == "adobe":
                base   = (195, 158, 105)
                dark   = (145, 108, 65)
                shadow = (110, 80, 48)
                mortar = (170, 135, 88)
            elif style == "brick":
                base   = (148, 72, 52)
                dark   = (108, 48, 32)
                shadow = ( 80, 32, 20)
                mortar = (185, 158, 138)
            else:  # stone
                base   = (118, 118, 122)
                dark   = ( 82,  82,  88)
                shadow = ( 60,  60,  66)
                mortar = (148, 148, 152)

            s.fill(base)

            # Texture: horizontal mortar lines + brick/stone blocks
            r = rng_for(f"wall_{style}_{pos}")
            if style == "brick":
                bh = 8   # brick height
                for row in range(ts // bh + 1):
                    y = row * bh
                    pygame.draw.line(s, mortar, (0, y), (ts, y), 1)
                    offset = (row % 2) * (ts // 4)
                    bw = ts // 2
                    for col in range(-1, ts // bw + 2):
                        x = col * bw + offset
                        pygame.draw.line(s, mortar, (x, y), (x, min(ts - 1, y + bh - 1)), 1)
                        # Slight highlight on each brick
                        if 0 <= x + 1 < ts:
                            pygame.draw.line(s, lc(base, (255, 255, 255), 0.12),
                                             (x + 1, y + 1), (x + bw - 2, y + 1), 1)
            elif style == "adobe":
                # Horizontal mud-brick lines every 7px
                for row in range(ts // 7 + 1):
                    y = row * 7
                    pygame.draw.line(s, mortar, (0, y), (ts, y), 1)
                # Occasional vertical cracks
                for _ in range(2):
                    cx = r.randint(4, ts - 4)
                    cy = r.randint(0, ts // 2)
                    ch = r.randint(4, 10)
                    pygame.draw.line(s, dark, (cx, cy), (cx + r.randint(-2, 2), cy + ch), 1)
            else:  # stone
                # Irregular stone blocks
                stone_h = 10
                for row in range(ts // stone_h + 1):
                    y = row * stone_h
                    pygame.draw.line(s, mortar, (0, y), (ts, y), 1)
                    sw = r.randint(10, 18)
                    x = 0
                    while x < ts:
                        pygame.draw.line(s, mortar, (x, y), (x, min(ts - 1, y + stone_h - 1)), 1)
                        # Highlight top-left of each stone
                        pygame.draw.line(s, lc(base, (255, 255, 255), 0.15),
                                         (x + 1, y + 1), (x + sw - 2, y + 1), 1)
                        x += sw
                        sw = r.randint(10, 18)

            # Position-specific overlays (edges, shadows, chamfers)
            top_edge    = pos in ("tl", "tm", "tr")
            bot_edge    = pos in ("bl", "bm", "br")
            left_edge   = pos in ("tl", "ml", "bl")
            right_edge  = pos in ("tr", "mr", "br")

            edge_dark = shadow

            if top_edge:
                # Thick top wall cap
                pygame.draw.rect(s, dark, (0, 0, ts, 4))
                pygame.draw.line(s, lc(dark, (255, 255, 255), 0.2), (0, 4), (ts, 4), 1)
            if left_edge:
                pygame.draw.rect(s, dark, (0, 0, 3, ts))
                pygame.draw.line(s, lc(dark, (255, 255, 255), 0.2), (3, 0), (3, ts), 1)
            if right_edge:
                pygame.draw.rect(s, shadow, (ts - 3, 0, 3, ts))
            if bot_edge:
                pygame.draw.rect(s, shadow, (0, ts - 3, ts, 3))

            return s

        # ── door tiles ────────────────────────────────────────────────────
        def make_door(style):
            s = pygame.Surface((ts, ts))
            if style == "wood":
                frame_col = (80, 52, 22)
                panel_col = (115, 72, 32)
                strip_col = (148, 95, 42)
                knob_col  = (200, 175, 80)
            elif style == "iron":
                frame_col = (55, 55, 60)
                panel_col = (80, 80, 88)
                strip_col = (105, 108, 115)
                knob_col  = (185, 185, 195)
            else:  # gold
                frame_col = (130, 95, 15)
                panel_col = (188, 142, 22)
                strip_col = (218, 175, 42)
                knob_col  = (255, 235, 80)

            s.fill(frame_col)
            # Door body (inset 4px from edges, bottom 2 to ground)
            dw, dh = ts - 8, ts - 6
            dx, dy = 4, 4
            pygame.draw.rect(s, panel_col, (dx, dy, dw, dh))
            # Two vertical panels
            mid = dx + dw // 2
            pygame.draw.line(s, strip_col, (mid, dy + 2), (mid, dy + dh - 2), 2)
            pygame.draw.line(s, strip_col, (dx + 2, dy + dh // 2), (dx + dw - 2, dy + dh // 2), 1)
            # Highlight along top of each panel
            pygame.draw.line(s, lc(panel_col, (255, 255, 255), 0.3),
                             (dx + 1, dy + 1), (dx + dw - 1, dy + 1), 1)
            # Door knob
            pygame.draw.circle(s, knob_col, (dx + dw - 5, dy + dh // 2 + 2), 3)
            pygame.draw.circle(s, lc(knob_col, (255, 255, 255), 0.5),
                               (dx + dw - 6, dy + dh // 2 + 1), 1)
            # Top arch / lintel
            pygame.draw.rect(s, frame_col, (0, 0, ts, dy))
            pygame.draw.line(s, lc(frame_col, (255, 255, 255), 0.2), (0, dy), (ts, dy), 1)
            return s

        # ── floor tiles ───────────────────────────────────────────────────
        def make_floor(name):
            s = pygame.Surface((ts, ts))
            r = rng_for(name)

            if name == "floor_tile_w":
                # Light cream stone tile with subtle grid
                base = (215, 205, 180)
                grout = (185, 175, 150)
                s.fill(base)
                half = ts // 2
                pygame.draw.line(s, grout, (half, 0), (half, ts), 1)
                pygame.draw.line(s, grout, (0, half), (ts, half), 1)
                pygame.draw.rect(s, grout, (0, 0, ts, ts), 1)
                # Subtle noise
                for _ in range(8):
                    pygame.draw.circle(s, lc(base, grout, r.random() * 0.3),
                                       (r.randint(0, ts), r.randint(0, ts)), 1)

            elif name == "floor_tile_b":
                # Dark cobblestone for roads
                base   = (58, 58, 70)
                grout  = (38, 38, 50)
                bright = (75, 75, 90)
                s.fill(base)
                # Cobblestone grid: staggered 8-wide rows
                cw, ch = ts // 4, ts // 3
                for row in range(6):
                    y = row * ch
                    pygame.draw.line(s, grout, (0, y), (ts, y), 1)
                    off = (row % 2) * (cw // 2)
                    for col in range(-1, ts // cw + 2):
                        x = col * cw + off
                        pygame.draw.line(s, grout, (x, y), (x, min(ts - 1, y + ch - 1)), 1)
                        if 0 <= x + 1 < ts:
                            pygame.draw.line(s, bright, (x + 1, y + 1),
                                             (min(ts - 2, x + cw - 2), y + 1), 1)

            elif name == "floor_wood":
                base  = (115, 80, 42)
                grain = ( 95, 65, 32)
                s.fill(base)
                # Horizontal wood grain planks
                ph = ts // 4
                for row in range(4):
                    y = row * ph
                    pygame.draw.line(s, grain, (0, y), (ts, y), 1)
                    for gx in range(ts):
                        gy = y + 2 + r.randint(-1, 1)
                        if 0 <= gy < ts:
                            s.set_at((gx, gy), lc(base, grain, 0.3 + r.random() * 0.2))

            elif name == "floor_dirt":
                base = (155, 110, 68)
                s.fill(base)
                for _ in range(25):
                    px, py = r.randint(0, ts - 1), r.randint(0, ts - 1)
                    s.set_at((px, py), lc(base, (100, 68, 32), r.random() * 0.5))
                    s.set_at((px, py), lc(base, (200, 165, 110), r.random() * 0.25))

            elif name == "floor_grass":
                base  = (78, 138, 52)
                dark  = (55, 100, 35)
                light = (102, 168, 68)
                s.fill(base)
                for _ in range(18):
                    px, py = r.randint(0, ts - 1), r.randint(0, ts - 1)
                    c = lc(dark, light, r.random())
                    pygame.draw.circle(s, c, (px, py), r.randint(1, 3))

            elif name in ("floor_rug_r", "floor_rug_b"):
                col = (160, 40, 40) if name == "floor_rug_r" else (40, 60, 160)
                dark_c = lc(col, (0, 0, 0), 0.35)
                s.fill(col)
                # Border
                pygame.draw.rect(s, dark_c, (0, 0, ts, ts), 3)
                # Diamond in center
                mid = ts // 2
                pts = [(mid, 4), (ts - 4, mid), (mid, ts - 4), (4, mid)]
                pygame.draw.polygon(s, dark_c, pts, 2)
                pygame.draw.circle(s, dark_c, (mid, mid), 4)

            elif name in ("floor_water", "floor_lava", "floor_gold"):
                if name == "floor_water":
                    c1, c2 = (30, 80, 180), (50, 110, 220)
                elif name == "floor_lava":
                    c1, c2 = (180, 40, 0), (240, 120, 0)
                else:
                    c1, c2 = (160, 120, 0), (220, 185, 40)
                grad_h(s, c1, c2)
                for _ in range(5):
                    wx = r.randint(0, ts)
                    wy = r.randint(0, ts)
                    pygame.draw.ellipse(s, lc(c1, c2, 0.7 + r.random() * 0.3),
                                        (wx - 8, wy - 3, 16, 6), 1)

            else:
                s.fill((130, 120, 110))
            return s

        # ── stall canopy (fallback if PNG missing) ────────────────────────
        def make_stall_canopy():
            s = pygame.Surface((ts, ts))
            stripe_w = ts // 5
            colors = [(210, 60, 60), (230, 220, 200)]
            for i in range(5):
                pygame.draw.rect(s, colors[i % 2], (i * stripe_w, 0, stripe_w, ts))
            pygame.draw.rect(s, (80, 40, 20), (0, 0, ts, ts), 2)
            fringe_col = (200, 55, 55)
            for fx in range(0, ts, 5):
                pygame.draw.line(s, fringe_col, (fx, ts - 1), (fx + 2, ts - 6), 1)
            return s

        # ── generate all missing tiles ────────────────────────────────────
        for name in self._all_tile_names:
            if name in self.assets:
                continue  # already loaded from disk

            surf = None

            # Wall tiles: wall_<style>_<pos>
            if name.startswith("wall_"):
                parts = name.split("_")   # ["wall", style, pos]
                if len(parts) == 3:
                    _, style, pos = parts
                    surf = make_wall(style, pos)

            # Door tiles
            elif name.startswith("door_"):
                style = name.split("_")[1]
                surf = make_door(style)

            # Floor tiles
            elif name.startswith("floor_"):
                surf = make_floor(name)

            # Stall canopy
            elif name == "stall_canopy":
                surf = make_stall_canopy()

            # gen_* tiles: procedural colour blocks
            elif name.startswith("gen_block_"):
                idx = int(name.split("_")[-1])
                r2 = rng_for(name)
                s = pygame.Surface((ts, ts))
                base = (r2.randint(60, 180), r2.randint(50, 160), r2.randint(40, 140))
                s.fill(base)
                pygame.draw.rect(s, lc(base, (0, 0, 0), 0.3), (0, 0, ts, ts), 2)
                surf = s

            elif name.startswith("gen_tile_"):
                r2 = rng_for(name)
                s = pygame.Surface((ts, ts))
                base = (r2.randint(100, 200), r2.randint(100, 200), r2.randint(80, 180))
                s.fill(base)
                half = ts // 2
                grout = lc(base, (0, 0, 0), 0.2)
                pygame.draw.line(s, grout, (half, 0), (half, ts), 1)
                pygame.draw.line(s, grout, (0, half), (ts, half), 1)
                surf = s

            elif name.startswith("gen_pot_"):
                r2 = rng_for(name)
                s = pygame.Surface((ts, ts), pygame.SRCALPHA)
                col = (r2.randint(100, 200), r2.randint(60, 120), r2.randint(30, 80))
                cx2, cy2 = ts // 2, ts // 2 + 4
                pygame.draw.ellipse(s, col, (cx2 - 10, cy2 - 12, 20, 22))
                pygame.draw.ellipse(s, lc(col, (255, 255, 255), 0.25),
                                    (cx2 - 8, cy2 - 10, 9, 8))
                pygame.draw.ellipse(s, col, (cx2 - 9, cy2 - 14, 18, 5))
                surf = s

            if surf is not None:
                self.assets[name] = surf

    def _build_id_map(self):
        for i in range(min(50, len(self._all_tile_names))):
            name = self._all_tile_names[i]
            tid = 30 + i
            self.asset_id_map[name] = tid
            self.asset_id_map[tid] = name

        for i in range(50, len(self._all_tile_names)):
            name = self._all_tile_names[i]
            tid = TILE_VILLAGE_START + (i - 50)
            self.asset_id_map[name] = tid
            self.asset_id_map[tid] = name

    def _load_player_anims(self):
        def load_anim(frame_names, duration=150):
            frames = []
            for fn in frame_names:
                img = self._load_sprite(fn, (32, 32))
                if not img:
                    img = pygame.Surface((32, 32), pygame.SRCALPHA)
                    img.fill((56, 189, 248))
                frames.append(img)
            return Animation(frames, duration)

        self.player_anims["down_stand"] = load_anim(["player_00"])
        self.player_anims["down_walk"] = load_anim(["player_01", "player_02", "player_03", "player_00"])
        self.player_anims["up_stand"] = load_anim(["player_12"])
        self.player_anims["up_walk"] = load_anim(["player_13", "player_14", "player_15", "player_12"])
        self.player_anims["side_stand"] = load_anim(["player_04"])
        self.player_anims["side_walk"] = load_anim(["player_05", "player_06", "player_07", "player_04"])
        self.current_anim = self.player_anims["down_stand"]

    def _load_card_art(self):
        for card in ALL_CARDS:
            safe_name = "".join(c for c in card.name if c.isalnum() or c in (' ', '_', '-')).strip()
            path = os.path.join("assets", "cards", f"{safe_name}.png")
            if os.path.exists(path):
                try:
                    img = pygame.image.load(path).convert()
                    self.card_assets[card.name] = pygame.transform.scale(img, (120, 160))
                except Exception:
                    pass

    def _generate_missing_card_art(self):
        """Rich 120×160 fantasy art with 16 keyword-detected themes and additive glow."""
        import hashlib
        import random as _rnd
        import math

        W, H = 120, 160

        # Per-theme palette: s1/s2=sky gradient, g1/g2=ground gradient,
        # f1/f2/f3=figure dark/mid/bright, a1/a2=accent, pt=particle, gl=glow color
        _THEMES = {
            "DEMONIC":   dict(s1=(15,0,25),    s2=(55,8,70),    g1=(35,8,8),    g2=(15,2,2),    f1=(100,15,15), f2=(180,35,25), f3=(240,80,50),  a1=(255,70,0),   a2=(200,20,0),  pt=(255,130,0),  gl=(255,60,0)),
            "ANGELIC":   dict(s1=(160,205,255), s2=(255,252,220),g1=(215,238,255),g2=(235,252,238),f1=(200,208,228),f2=(238,242,255),f3=(255,255,255),a1=(255,238,100),a2=(255,215,0), pt=(255,248,185),gl=(255,252,155)),
            "FIRE":      dict(s1=(25,5,0),      s2=(92,28,0),    g1=(72,18,0),   g2=(132,35,0),  f1=(200,45,0),  f2=(242,95,15), f3=(255,188,32), a1=(255,228,0),  a2=(255,148,0), pt=(255,212,62), gl=(255,162,0)),
            "LIGHTNING": dict(s1=(5,8,35),      s2=(18,22,92),   g1=(22,28,68),  g2=(32,45,112), f1=(55,85,192), f2=(112,152,248),f3=(212,228,255),a1=(255,255,82), a2=(182,228,255),pt=(255,255,142),gl=(212,212,255)),
            "POISON":    dict(s1=(5,22,5),      s2=(18,55,12),   g1=(18,38,12),  g2=(8,22,5),    f1=(22,85,22),  f2=(45,168,32), f3=(85,228,55),  a1=(188,255,65), a2=(105,208,22),pt=(158,255,85), gl=(105,255,55)),
            "BLOOD":     dict(s1=(18,0,0),      s2=(55,6,6),     g1=(32,5,5),    g2=(14,0,0),    f1=(125,12,12), f2=(208,22,22), f3=(248,55,32),  a1=(255,85,45),  a2=(208,0,0),   pt=(255,108,55), gl=(255,35,0)),
            "UNDEAD":    dict(s1=(8,14,8),      s2=(28,38,22),   g1=(20,25,15),  g2=(9,12,7),    f1=(55,65,42),  f2=(95,115,72), f3=(148,168,112),a1=(125,208,82), a2=(82,158,52), pt=(158,228,102),gl=(82,208,52)),
            "SERPENT":   dict(s1=(5,18,5),      s2=(22,50,18),   g1=(18,32,12),  g2=(8,16,5),    f1=(22,105,22), f2=(45,188,42), f3=(85,248,82),  a1=(208,255,105),a2=(162,228,62),pt=(228,255,125),gl=(102,255,82)),
            "AERIAL":    dict(s1=(95,158,218),  s2=(178,220,252),g1=(138,198,230),g2=(198,230,250),f1=(178,200,230),f2=(220,235,252),f3=(255,255,255),a1=(255,230,100),a2=(255,200,50),pt=(255,240,150),gl=(200,220,255)),
            "BEAST":     dict(s1=(32,22,5),     s2=(75,52,22),   g1=(52,36,15),  g2=(82,62,26),  f1=(105,68,26), f2=(165,112,46),f3=(215,162,82), a1=(255,182,62), a2=(222,142,22),pt=(255,202,82), gl=(222,162,52)),
            "NATURE":    dict(s1=(22,65,12),    s2=(42,108,22),  g1=(28,72,16),  g2=(16,46,8),   f1=(32,105,22), f2=(62,168,36), f3=(102,228,62), a1=(202,255,82), a2=(152,222,42),pt=(222,255,102),gl=(122,222,62)),
            "SHADOW":    dict(s1=(5,0,18),      s2=(18,6,48),    g1=(12,3,22),   g2=(5,0,12),    f1=(32,10,65),  f2=(62,22,128), f3=(105,42,188), a1=(182,102,255),a2=(122,62,205),pt=(205,142,255),gl=(142,82,255)),
            "ARCANE":    dict(s1=(8,5,28),      s2=(22,16,75),   g1=(16,10,48),  g2=(8,5,28),    f1=(52,22,148), f2=(92,52,218), f3=(162,102,255),a1=(102,225,255),a2=(62,182,245),pt=(182,245,255),gl=(102,205,255)),
            "WARRIOR":   dict(s1=(20,14,5),     s2=(48,34,15),   g1=(36,25,10),  g2=(22,15,5),   f1=(82,56,25),  f2=(142,96,41), f3=(202,158,66), a1=(255,205,52), a2=(222,162,22),pt=(255,225,82), gl=(255,182,32)),
            "GOLD":      dict(s1=(32,24,5),     s2=(85,62,16),   g1=(62,46,12),  g2=(92,72,20),  f1=(142,102,22),f2=(202,162,42),f3=(255,222,82), a1=(255,245,122),a2=(222,182,42),pt=(255,252,152),gl=(255,222,52)),
            "RELIC":     dict(s1=(24,15,32),    s2=(58,40,84),   g1=(36,23,52),  g2=(19,10,30),  f1=(82,52,122), f2=(142,92,205),f3=(202,152,255),a1=(255,205,102),a2=(222,162,62),pt=(255,225,142),gl=(202,162,255)),
        }

        _KEYWORDS = {
            "DEMONIC":   ["dead demon","devourer demon","dealer demon","demon of","corrupt","oblivion behemoth","void","grudge","doom","wither","dark bargain"],
            "UNDEAD":    ["grave-caller","graveyard","gravedigger","reanimator","shemet","carrion","resurrection","undead","tomb-hardened","mass resurrection","dead demon"],
            "ANGELIC":   ["angel","isfarael","refael","divine","holy","sacred","bless","guardian angel of","banner of victory","crown of glory","ark of victory"],
            "FIRE":      ["fire unit","flame bolt","dragons breath","spinning sword of fire","fire","flame","burn","phoenix","blaze","ember"],
            "LIGHTNING": ["twin lightning","static burst","lightning","static","thunder","electric","spark"],
            "POISON":    ["vipers fang","plague cloud","plague spawn","poison","venom","plague","toxic","venomous","triple affliction"],
            "BLOOD":     ["blood ritual","blood phoenix","blood-gold","sacrificial altar","runic sacrifice","blood","sacrifice","ritual","dark bargain"],
            "SERPENT":   ["the great wurm","duality wurm","wurm tyrant","wurm of","cripple-claw","sprouting hydra","serpent","hydra","dragon","drake","wurm","snake","viper"],
            "AERIAL":    ["cloud-peak","high-sky","bird fly","bird make","bird merchant","omen owl","visionary eagle","messenger falcon","scavenging vulture","mass flight","soaring spirit","bird","eagle","falcon","heron","wings of icarus","soaring"],
            "BEAST":     ["oblivion behemoth","wild ravager","enraged tusker","pack devourer","haunted beast","scary beast","violent beast","protector beast","friendly beast","venomous beast","growing beast","mountain terror","beast"],
            "NATURE":    ["black rose garden","blue rose garden","green rose garden","red rose garden","white rose garden","yellow rose garden","rose garden","mystical botanist","primal healer","organic battle armor","golden harvest","lord of roses","sprouting","plant","flower","garden","rose","harvest"],
            "SHADOW":    ["cursed gateway","secret portal","golden slumber","mental collapse","dominate mind","mind control","soul exchange","pact of war","pact of wisdom","shadow serpent","shadow"],
            "ARCANE":    ["coin of destiny","cycle of fate","divination flare","mirror of foretelling","chronicle of ages","curious insight","ultimate knowledge","library visit","versatile sorcery","elemental curse","grimoire","pact of","summoning","arcane","mystical","sorcery","knowledge","insight","divination","mirror","mage","rune","magic"],
            "WARRIOR":   ["hiu honored","sef unstoppable","hodon champion","remek fabled","lone survivor","siege commander","rebel captain","battalion captain","lieutenant","sergeant","sargent","knight","soldier","guard","captain","champion","sword","blade","armor","warr","hammer","tactician"],
            "GOLD":      ["black market","merchants dilemma","merchants investment","hagglers gamble","chalice of exchange","infinite pouch","taxation ledger","imperial toll","royal tribute","sovereigns treasure","coin","treasure","merchant","gold","wealth","market","silver"],
            "RELIC":     ["the ark of victory","the crown of glory","the holy book of law","the spinning sword","the throne of","the tower of","heros monument","recruiters drum","war horn","beacon of","whetstone","dragon armor","juggernaut plating","steadfast greaves","reinforced bracers","slayers mantle","champions mail","saphire armor","blade of haste","executioners blade","wurm blade","relic hunt","relic hoarder","amulet","scepter","chalice","grimoire","altar","relic"],
        }

        _DETECT_ORDER = ["DEMONIC","UNDEAD","ANGELIC","FIRE","LIGHTNING","POISON","BLOOD",
                         "SERPENT","AERIAL","BEAST","NATURE","SHADOW","ARCANE","WARRIOR","GOLD","RELIC"]

        def _detect_theme(name):
            nl = name.lower()
            for theme in _DETECT_ORDER:
                for kw in _KEYWORDS[theme]:
                    if kw in nl:
                        return theme
            return "WARRIOR"

        def _lc(c1, c2, t):
            return tuple(max(0, min(255, int(c1[i] + (c2[i] - c1[i]) * t))) for i in range(3))

        def _grad(surf, c1, c2, y0, y1):
            span = max(1, y1 - y0)
            for y in range(y0, y1):
                pygame.draw.line(surf, _lc(c1, c2, (y - y0) / span), (0, y), (W - 1, y))

        def _glow(surf, gx, gy, radius, color, strength=160):
            gs = pygame.Surface((W, H))
            gs.fill((0, 0, 0))
            for r in range(radius, 0, -2):
                t = 1 - r / radius
                c = tuple(min(255, int(color[i] * t * strength / 255)) for i in range(3))
                pygame.draw.circle(gs, c, (gx, gy), r)
            surf.blit(gs, (0, 0), special_flags=pygame.BLEND_ADD)

        for card in ALL_CARDS:
            if card.name in self.card_assets:
                continue

            seed = int(hashlib.md5(card.name.encode()).hexdigest(), 16) % (2 ** 32)
            rng  = _rnd.Random(seed)

            theme = _detect_theme(card.name)
            p     = _THEMES[theme]

            surf  = pygame.Surface((W, H))
            sky_h = H * 3 // 5   # 96 px sky, 64 px ground
            gnd_y = sky_h
            cx    = W // 2        # 60

            # ── Sky + ground gradients ───────────────────────────────────────
            _grad(surf, p["s1"], p["s2"], 0, sky_h)
            _grad(surf, p["g1"], p["g2"], gnd_y, H)

            # ── Theme background elements ────────────────────────────────────
            if theme == "DEMONIC":
                for i in range(3):
                    mx = rng.randint(10, W - 10)
                    mh = rng.randint(28, 48)
                    pts = [(mx - mh, gnd_y), (mx, gnd_y - mh), (mx + mh, gnd_y)]
                    pygame.draw.polygon(surf, (25, 5, 5), pts)
                    pygame.draw.circle(surf, (180, 30, 0), (mx, gnd_y - mh + 6), 4)
                for _ in range(3):
                    _glow(surf, rng.randint(10, W - 10), rng.randint(20, sky_h - 20),
                          rng.randint(14, 28), (180, 20, 0), 55)

            elif theme == "ANGELIC":
                for i in range(18):
                    ang = math.radians(i * 20 - 90)
                    rl  = rng.randint(35, 68)
                    ex  = cx + int(math.cos(ang) * rl)
                    ey  = 28 + int(math.sin(ang) * rl)
                    pygame.draw.line(surf, (255, 248, 185), (cx, 28), (ex, ey), 1)
                _glow(surf, cx, 28, 32, (255, 245, 150), 60)
                for _ in range(4):
                    ccx = rng.randint(12, W - 12)
                    ccy = rng.randint(12, sky_h // 2)
                    for _ in range(5):
                        pygame.draw.circle(surf, (242, 250, 255),
                            (ccx + rng.randint(-10, 10), ccy + rng.randint(-4, 4)),
                            rng.randint(6, 13))

            elif theme == "FIRE":
                for i in range(5):
                    fx = rng.randint(5, W - 5)
                    fh = rng.randint(15, 38)
                    for j in range(fh):
                        c = _lc((255, 80, 0), (255, 220, 0), 1 - j / fh)
                        pygame.draw.line(surf, c, (fx - 2, gnd_y - j), (fx + 2, gnd_y - j))
                _grad(surf, (255, 80, 0), p["s2"], sky_h - 18, sky_h)

            elif theme == "LIGHTNING":
                for i in range(3):
                    ccx = rng.randint(10, W - 10)
                    ccy = rng.randint(5, 22)
                    pygame.draw.ellipse(surf, (30, 35, 82), (ccx - 25, ccy - 10, 50, 20))
                    pygame.draw.ellipse(surf, (42, 50, 105), (ccx - 18, ccy - 14, 36, 14))
                lx, ly = rng.randint(W // 4, 3 * W // 4), 8
                for _ in range(7):
                    nx = lx + rng.randint(-10, 10)
                    ny = ly + 14
                    pygame.draw.line(surf, (210, 225, 255), (lx, ly), (nx, ny), 2)
                    lx, ly = nx, ny

            elif theme == "POISON":
                for i in range(3):
                    px = rng.randint(10, W - 10)
                    pygame.draw.ellipse(surf, (30, 120, 15), (px - 12, gnd_y - 8, 24, 12))
                    pygame.draw.ellipse(surf, (50, 182, 25), (px - 8, gnd_y - 5, 16, 8))
                for i in range(2):
                    tx = rng.randint(10, W - 10)
                    pygame.draw.line(surf, (25, 35, 15), (tx, gnd_y), (tx, gnd_y - 42), 3)
                    for _ in range(4):
                        bx = tx + rng.randint(-18, 18)
                        by = gnd_y - rng.randint(12, 36)
                        pygame.draw.line(surf, (25, 35, 15), (tx, by), (bx, by - 10), 2)

            elif theme == "BLOOD":
                for i in range(3):
                    bpx = rng.randint(10, W - 10)
                    pygame.draw.ellipse(surf, (120, 0, 0), (bpx - 10, gnd_y - 6, 20, 10))
                    pygame.draw.ellipse(surf, (180, 10, 10), (bpx - 6, gnd_y - 4, 12, 7))
                pygame.draw.circle(surf, (100, 0, 0), (cx, gnd_y - 2), 22, 1)
                pygame.draw.circle(surf, (100, 0, 0), (cx, gnd_y - 2), 15, 1)
                for i in range(6):
                    ang = math.radians(i * 60)
                    pygame.draw.line(surf, (80, 0, 0), (cx, gnd_y - 2),
                        (cx + int(math.cos(ang) * 22), gnd_y - 2 + int(math.sin(ang) * 22)))

            elif theme == "UNDEAD":
                for i in range(4):
                    gsx = 10 + i * 28 + rng.randint(-5, 5)
                    gsy = gnd_y - rng.randint(14, 22)
                    pygame.draw.rect(surf, (40, 45, 32), (gsx - 5, gsy, 10, 14))
                    pygame.draw.rect(surf, (55, 62, 42), (gsx - 6, gsy - 9, 12, 10), border_radius=3)
                _grad(surf, _lc(p["g1"], (80, 105, 65), 0.4), p["g1"], gnd_y, gnd_y + 14)

            elif theme == "SERPENT":
                for i in range(2):
                    sx = rng.randint(5, W - 20)
                    pygame.draw.rect(surf, (35, 50, 25), (sx, gnd_y - 16, 15, 16))
                    pygame.draw.rect(surf, (45, 65, 32), (sx - 2, gnd_y - 22, 19, 6))
                pygame.draw.rect(surf, (8, 35, 10), (0, gnd_y + 5, W, H - gnd_y - 5))
                pygame.draw.line(surf, (20, 80, 25), (0, gnd_y + 5), (W, gnd_y + 5), 2)

            elif theme == "AERIAL":
                for _ in range(7):
                    ccx = rng.randint(5, W - 5)
                    ccy = rng.randint(8, sky_h - 14)
                    for _ in range(4):
                        pygame.draw.circle(surf, (228, 242, 255),
                            (ccx + rng.randint(-8, 8), ccy + rng.randint(-3, 3)),
                            rng.randint(5, 12))
                _grad(surf, _lc(p["s2"], (255, 222, 155), 0.28), p["s2"], sky_h - 14, sky_h)

            elif theme == "BEAST":
                for i in range(5):
                    tx = 5 + i * 22 + rng.randint(-5, 5)
                    th = rng.randint(26, 46)
                    pygame.draw.line(surf, (20, 30, 10), (tx, gnd_y), (tx, gnd_y - th), 4)
                    pygame.draw.circle(surf, (18, 26, 8), (tx, gnd_y - th), 12)
                for _ in range(3):
                    rx = rng.randint(5, W - 5)
                    pygame.draw.ellipse(surf, (45, 38, 22), (rx - 8, gnd_y - 8, 16, 10))

            elif theme == "NATURE":
                for _ in range(8):
                    fx = rng.randint(5, W - 5)
                    fy = gnd_y - rng.randint(4, 14)
                    pygame.draw.circle(surf, (35, 120, 20), (fx, fy), 7)
                    petal_cols = [(255, 80, 120), (255, 200, 80), (200, 80, 255), (80, 200, 255), (255, 80, 200)]
                    for i in range(5):
                        ang = math.radians(i * 72)
                        pygame.draw.circle(surf, petal_cols[i],
                            (fx + int(math.cos(ang) * 8), fy + int(math.sin(ang) * 8)), 4)
                for _ in range(3):
                    vx = rng.randint(10, W - 10)
                    vl = rng.randint(22, 42)
                    for j in range(vl):
                        pygame.draw.circle(surf, (25, 100, 15), (vx + rng.randint(-1, 1), j), 1)

            elif theme == "SHADOW":
                for _ in range(5):
                    tx = rng.randint(0, W)
                    for j in range(20):
                        c = _lc((40, 10, 80), p["s2"], j / 20)
                        pygame.draw.circle(surf, c, (tx + rng.randint(-3, 3), gnd_y - j * 3), 3)
                for _ in range(4):
                    ox = rng.randint(10, W - 10)
                    oy = rng.randint(20, sky_h - 10)
                    pygame.draw.circle(surf, (80, 30, 152), (ox, oy), rng.randint(4, 9))
                    pygame.draw.circle(surf, (152, 80, 255), (ox, oy), rng.randint(2, 4))

            elif theme == "ARCANE":
                for _ in range(32):
                    sx = rng.randint(0, W)
                    sy = rng.randint(0, sky_h)
                    pygame.draw.circle(surf, (200, 222, 255), (sx, sy), rng.randint(0, 1))
                for _ in range(2):
                    rx = rng.randint(15, W - 15)
                    ry = rng.randint(15, sky_h - 15)
                    rs = rng.randint(10, 18)
                    pygame.draw.circle(surf, (80, 142, 222), (rx, ry), rs, 1)
                    pygame.draw.circle(surf, (80, 142, 222), (rx, ry), rs - 4, 1)
                    for i in range(6):
                        ang = math.radians(i * 60)
                        pygame.draw.line(surf, (80, 142, 222), (rx, ry),
                            (rx + int(math.cos(ang) * rs), ry + int(math.sin(ang) * rs)))

            elif theme == "WARRIOR":
                for i in range(4):
                    tx = 8 + i * 28
                    th = rng.randint(16, 32)
                    pygame.draw.rect(surf, (30, 22, 8), (tx, sky_h - th, 18, th))
                    for j in range(3):
                        pygame.draw.rect(surf, (22, 16, 4), (tx + j * 6, sky_h - th - 4, 4, 4))

            elif theme == "GOLD":
                for _ in range(12):
                    gx = rng.randint(5, W - 5)
                    gy = gnd_y - rng.randint(2, 9)
                    pygame.draw.circle(surf, (180, 130, 0), (gx, gy), 4)
                    pygame.draw.circle(surf, (255, 215, 0), (gx, gy), 3)
                    pygame.draw.circle(surf, (255, 242, 122), (gx - 1, gy - 1), 1)
                pygame.draw.rect(surf, (100, 60, 15), (W // 4, sky_h - 22, W // 2, 22))
                pygame.draw.line(surf, (180, 80, 20), (W // 4, sky_h - 22), (W - W // 4, sky_h - 22), 2)

            elif theme == "RELIC":
                pygame.draw.rect(surf, (50, 35, 62), (cx - 18, gnd_y - 32, 36, 32))
                pygame.draw.rect(surf, (65, 45, 82), (cx - 22, gnd_y - 36, 44, 8))
                pygame.draw.rect(surf, (65, 45, 82), (cx - 26, gnd_y - 8, 52, 8))
                for i in range(3):
                    pygame.draw.line(surf, (122, 82, 182),
                        (cx - 12 + i * 10, gnd_y - 28), (cx - 12 + i * 10, gnd_y - 12))
                _glow(surf, cx, gnd_y - 32, 26, p["gl"], 48)

            # ── Central figure ───────────────────────────────────────────────
            if theme == "DEMONIC":
                by = sky_h - 56
                pygame.draw.rect(surf, p["f2"], (cx - 12, by, 24, 36))
                pygame.draw.rect(surf, p["f1"], (cx - 10, by + 3, 20, 30))
                pygame.draw.rect(surf, p["f2"], (cx - 10, by + 36, 8, 16))
                pygame.draw.rect(surf, p["f2"], (cx + 2,  by + 36, 8, 16))
                pygame.draw.circle(surf, p["f2"], (cx, by - 8), 13)
                pygame.draw.circle(surf, p["f3"], (cx, by - 9), 10)
                pygame.draw.polygon(surf, p["a1"], [(cx - 8, by - 20), (cx - 13, by - 42), (cx - 4, by - 20)])
                pygame.draw.polygon(surf, p["a1"], [(cx + 8, by - 20), (cx + 13, by - 42), (cx + 4, by - 20)])
                pygame.draw.circle(surf, p["a1"], (cx - 4, by - 10), 3)
                pygame.draw.circle(surf, p["a1"], (cx + 4, by - 10), 3)
                pygame.draw.circle(surf, (255, 200, 50), (cx - 4, by - 10), 1)
                pygame.draw.circle(surf, (255, 200, 50), (cx + 4, by - 10), 1)
                pygame.draw.polygon(surf, p["f1"],
                    [(cx - 12, by + 8), (cx - 48, by - 18), (cx - 36, by + 6), (cx - 52, by + 22), (cx - 12, by + 26)])
                pygame.draw.polygon(surf, p["f1"],
                    [(cx + 12, by + 8), (cx + 48, by - 18), (cx + 36, by + 6), (cx + 52, by + 22), (cx + 12, by + 26)])
                pygame.draw.polygon(surf, p["f2"],
                    [(cx - 12, by + 8), (cx - 48, by - 18), (cx - 36, by + 6), (cx - 52, by + 22), (cx - 12, by + 26)], 1)
                pygame.draw.polygon(surf, p["f2"],
                    [(cx + 12, by + 8), (cx + 48, by - 18), (cx + 36, by + 6), (cx + 52, by + 22), (cx + 12, by + 26)], 1)
                pygame.draw.lines(surf, p["f2"], False,
                    [(cx, by + 52), (cx + 8, by + 42), (cx + 14, by + 48), (cx + 12, by + 54)], 2)
                pygame.draw.polygon(surf, p["a1"], [(cx + 12, by + 54), (cx + 17, by + 60), (cx + 19, by + 52)])
                _glow(surf, cx - 4, by - 10, 9, p["gl"], 100)
                _glow(surf, cx + 4, by - 10, 9, p["gl"], 100)

            elif theme == "ANGELIC":
                by = sky_h - 60
                pygame.draw.polygon(surf, p["f3"], [(cx, by), (cx - 15, by + 52), (cx + 15, by + 52)])
                pygame.draw.polygon(surf, p["f2"], [(cx, by + 2), (cx - 11, by + 50), (cx + 11, by + 50)])
                pygame.draw.rect(surf, p["f3"], (cx - 9, by, 18, 28))
                pygame.draw.circle(surf, p["f3"], (cx, by - 10), 12)
                pygame.draw.circle(surf, (255, 238, 212), (cx, by - 10), 9)
                pygame.draw.circle(surf, p["a1"], (cx, by - 26), 13, 2)
                pygame.draw.circle(surf, p["a2"], (cx, by - 26), 10, 1)
                pygame.draw.circle(surf, (80, 60, 40), (cx - 3, by - 11), 2)
                pygame.draw.circle(surf, (80, 60, 40), (cx + 3, by - 11), 2)
                for i in range(7):
                    wl = 30 + i * 4
                    pygame.draw.line(surf, p["f3"], (cx - 8, by + 8),
                        (cx - 8 + int(math.cos(math.radians(120 + i * 14)) * wl),
                         by + 8 + int(math.sin(math.radians(120 + i * 14)) * wl)), 2 + i // 3)
                    pygame.draw.line(surf, p["f3"], (cx + 8, by + 8),
                        (cx + 8 + int(math.cos(math.radians(60 - i * 14)) * wl),
                         by + 8 + int(math.sin(math.radians(60 - i * 14)) * wl)), 2 + i // 3)
                _glow(surf, cx, by - 26, 20, p["gl"], 80)

            elif theme == "FIRE":
                by = sky_h - 62
                pygame.draw.ellipse(surf, p["f2"], (cx - 16, by + 5, 32, 36))
                pygame.draw.ellipse(surf, p["f3"], (cx - 12, by + 9, 24, 27))
                pygame.draw.circle(surf, p["f3"], (cx, by), 13)
                pygame.draw.circle(surf, p["a1"], (cx, by), 9)
                pygame.draw.polygon(surf, (255, 180, 0), [(cx, by - 5), (cx + 15, by), (cx, by + 5)])
                pygame.draw.circle(surf, (255, 255, 80), (cx + 5, by - 2), 3)
                pygame.draw.circle(surf, (0, 0, 0), (cx + 5, by - 2), 1)
                for i in range(9):
                    ang = math.radians(i * 12 + 130)
                    wl = 26 + i * 5
                    c = _lc(p["a2"], p["a1"], i / 8)
                    pygame.draw.line(surf, c, (cx - 10, by + 15),
                        (cx - 10 + int(math.cos(ang) * wl), by + 15 + int(math.sin(ang) * wl)), 3)
                for i in range(9):
                    ang = math.radians(180 - i * 12 - 130)
                    wl = 26 + i * 5
                    c = _lc(p["a2"], p["a1"], i / 8)
                    pygame.draw.line(surf, c, (cx + 10, by + 15),
                        (cx + 10 + int(math.cos(ang) * wl), by + 15 + int(math.sin(ang) * wl)), 3)
                for j in range(28):
                    fw = max(1, 11 - j // 2)
                    c = _lc(p["a1"], (100, 20, 0), j / 28)
                    pygame.draw.ellipse(surf, c, (cx - fw, by + 40 + j * 2, fw * 2, 4))
                _glow(surf, cx, by, 26, p["gl"], 125)

            elif theme == "LIGHTNING":
                by = sky_h - 56
                pygame.draw.rect(surf, p["f2"], (cx - 9, by, 18, 32))
                pygame.draw.rect(surf, p["f3"], (cx - 7, by + 2, 14, 28))
                pygame.draw.circle(surf, p["f2"], (cx, by - 10), 12)
                pygame.draw.circle(surf, p["f3"], (cx, by - 11), 8)
                for i in range(8):
                    ang = math.radians(i * 45)
                    el = rng.randint(9, 20)
                    pygame.draw.line(surf, p["a1"], (cx, by - 10),
                        (cx + int(math.cos(ang) * el), by - 10 + int(math.sin(ang) * el)))
                pygame.draw.circle(surf, p["a1"], (cx - 3, by - 12), 3)
                pygame.draw.circle(surf, p["a1"], (cx + 3, by - 12), 3)
                for side in (-1, 1):
                    lx0, ly0 = cx + side * 10, by + 18
                    for _ in range(6):
                        lx1 = lx0 + side * rng.randint(5, 12) + rng.randint(-3, 3)
                        ly1 = ly0 + rng.randint(-4, 4)
                        pygame.draw.line(surf, p["a1"], (lx0, ly0), (lx1, ly1), 2)
                        lx0, ly0 = lx1, ly1
                _glow(surf, cx, by - 10, 22, p["gl"], 105)

            elif theme == "POISON":
                by = sky_h - 56
                pygame.draw.polygon(surf, p["f1"], [(cx, by - 5), (cx - 14, by + 30), (cx + 14, by + 30)])
                pygame.draw.polygon(surf, p["f2"], [(cx, by - 3), (cx - 10, by + 28), (cx + 10, by + 28)])
                pygame.draw.circle(surf, p["f2"], (cx, by - 8), 12)
                pygame.draw.circle(surf, p["f3"], (cx, by - 9), 8)
                pygame.draw.polygon(surf, p["f1"], [(cx - 13, by - 5), (cx, by - 26), (cx + 13, by - 5)])
                pygame.draw.rect(surf, p["a2"], (cx + 8, by + 10, 8, 14))
                pygame.draw.circle(surf, p["a1"], (cx + 12, by + 8), 5)
                for i in range(3):
                    dx = cx + 8 + i * 3
                    pygame.draw.line(surf, p["a1"], (dx, by + 24),
                        (dx + rng.randint(-2, 2), by + 24 + rng.randint(4, 9)))
                pygame.draw.circle(surf, (200, 255, 100), (cx - 3, by - 9), 2)
                pygame.draw.circle(surf, (200, 255, 100), (cx + 3, by - 9), 2)
                _glow(surf, cx, by - 5, 22, p["gl"], 80)

            elif theme == "BLOOD":
                by = sky_h - 56
                pygame.draw.rect(surf, p["f2"], (cx - 10, by, 20, 32))
                pygame.draw.rect(surf, p["f3"], (cx - 8, by + 2, 16, 28))
                pygame.draw.line(surf, p["f2"], (cx - 10, by + 10), (cx - 26, by - 10), 4)
                pygame.draw.line(surf, p["f2"], (cx + 10, by + 10), (cx + 26, by - 10), 4)
                pygame.draw.circle(surf, p["f2"], (cx, by - 10), 12)
                pygame.draw.circle(surf, p["f3"], (cx, by - 10), 9)
                pygame.draw.circle(surf, (10, 0, 0), (cx - 3, by - 11), 2)
                pygame.draw.circle(surf, (10, 0, 0), (cx + 3, by - 11), 2)
                for hx, hy in [(cx - 26, by - 10), (cx + 26, by - 10)]:
                    for j in range(5):
                        pygame.draw.circle(surf, (200, 0, 0), (hx, hy + j * 5), 2)
                pygame.draw.rect(surf, (120, 80, 15), (cx - 6, by + 28, 12, 10))
                pygame.draw.polygon(surf, (180, 130, 20),
                    [(cx - 8, by + 28), (cx + 8, by + 28), (cx + 5, by + 22), (cx - 5, by + 22)])
                pygame.draw.ellipse(surf, (200, 10, 10), (cx - 5, by + 22, 10, 5))
                _glow(surf, cx, by, 22, p["gl"], 82)

            elif theme == "UNDEAD":
                by = sky_h - 56
                for i in range(4):
                    ry = by + 8 + i * 6
                    pygame.draw.arc(surf, p["f3"], (cx - 12, ry, 12, 8), 0, math.pi, 2)
                    pygame.draw.arc(surf, p["f3"], (cx, ry, 12, 8), 0, math.pi, 2)
                pygame.draw.line(surf, p["f2"], (cx, by + 8), (cx, by + 42), 2)
                pygame.draw.ellipse(surf, p["f2"], (cx - 8, by + 38, 16, 8))
                pygame.draw.line(surf, p["f2"], (cx - 4, by + 46), (cx - 6, by + 62), 3)
                pygame.draw.line(surf, p["f2"], (cx + 4, by + 46), (cx + 6, by + 62), 3)
                pygame.draw.circle(surf, p["f2"], (cx, by - 4), 13)
                pygame.draw.circle(surf, p["f3"], (cx, by - 5), 10)
                pygame.draw.circle(surf, (5, 8, 4), (cx - 4, by - 7), 4)
                pygame.draw.circle(surf, (5, 8, 4), (cx + 4, by - 7), 4)
                pygame.draw.circle(surf, p["a1"], (cx - 4, by - 7), 2)
                pygame.draw.circle(surf, p["a1"], (cx + 4, by - 7), 2)
                pygame.draw.line(surf, (200, 200, 182), (cx + 15, by - 6), (cx + 24, by + 36), 3)
                pygame.draw.line(surf, (215, 215, 195), (cx + 10, by + 10), (cx + 24, by + 10), 2)
                _glow(surf, cx - 4, by - 7, 10, p["gl"], 82)
                _glow(surf, cx + 4, by - 7, 10, p["gl"], 82)

            elif theme == "SERPENT":
                by = sky_h - 32
                coil_pts = []
                for i in range(62):
                    ang = math.radians(i * 6)
                    r   = 30 - i * 0.35
                    coil_pts.append((cx + int(math.cos(ang) * r),
                                     by - int(math.sin(ang) * r * 0.58)))
                if len(coil_pts) > 1:
                    pygame.draw.lines(surf, p["f2"], False, coil_pts, 9)
                    pygame.draw.lines(surf, p["f3"], False, coil_pts, 5)
                hx, hy = cx + 30, by - 16
                pygame.draw.ellipse(surf, p["f2"], (hx - 15, hy - 8, 30, 16))
                pygame.draw.ellipse(surf, p["f3"], (hx - 12, hy - 6, 24, 12))
                pygame.draw.polygon(surf, (200, 20, 20), [(hx, hy - 4), (hx + 15, hy), (hx, hy + 4)])
                pygame.draw.line(surf, (255, 80, 80), (hx + 11, hy), (hx + 20, hy), 2)
                pygame.draw.circle(surf, p["a1"], (hx - 4, hy - 3), 4)
                pygame.draw.circle(surf, (0, 0, 0), (hx - 4, hy - 3), 2)
                pygame.draw.polygon(surf, p["a2"], [(hx - 8, hy - 8), (hx - 13, hy - 24), (hx - 4, hy - 8)])
                pygame.draw.polygon(surf, p["a2"], [(hx - 3, hy - 8), (hx - 2, hy - 22), (hx + 4, hy - 8)])
                _glow(surf, hx - 4, hy - 3, 10, p["gl"], 82)

            elif theme == "AERIAL":
                by = sky_h - 52
                pygame.draw.ellipse(surf, p["f2"], (cx - 10, by, 20, 30))
                pygame.draw.ellipse(surf, p["f3"], (cx - 7, by + 3, 14, 22))
                pygame.draw.circle(surf, p["f3"], (cx, by - 6), 11)
                pygame.draw.circle(surf, (242, 242, 222), (cx, by - 7), 8)
                pygame.draw.polygon(surf, (255, 182, 0), [(cx + 5, by - 9), (cx + 20, by - 6), (cx + 5, by - 3)])
                pygame.draw.circle(surf, (30, 20, 0), (cx + 4, by - 8), 3)
                pygame.draw.circle(surf, (255, 202, 0), (cx + 4, by - 8), 1)
                pygame.draw.polygon(surf, p["f2"],
                    [(cx - 8, by + 5), (cx - 38, by - 14), (cx - 52, by + 6), (cx - 40, by + 19), (cx - 8, by + 19)])
                pygame.draw.polygon(surf, p["f2"],
                    [(cx + 8, by + 5), (cx + 38, by - 14), (cx + 52, by + 6), (cx + 40, by + 19), (cx + 8, by + 19)])
                pygame.draw.polygon(surf, p["f3"],
                    [(cx - 8, by + 5), (cx - 38, by - 14), (cx - 52, by + 6), (cx - 40, by + 19), (cx - 8, by + 19)], 1)
                pygame.draw.polygon(surf, p["f3"],
                    [(cx + 8, by + 5), (cx + 38, by - 14), (cx + 52, by + 6), (cx + 40, by + 19), (cx + 8, by + 19)], 1)
                for i in range(5):
                    pygame.draw.line(surf, p["f2"], (cx - 4 + i * 2, by + 28), (cx - 8 + i * 4, by + 42))
                _glow(surf, cx, by + 10, 18, p["gl"], 55)

            elif theme == "BEAST":
                by = sky_h - 32
                pygame.draw.ellipse(surf, p["f2"], (cx - 22, by - 15, 44, 30))
                pygame.draw.ellipse(surf, p["f3"], (cx - 18, by - 11, 36, 22))
                pygame.draw.ellipse(surf, p["f2"], (cx + 16, by - 22, 28, 22))
                pygame.draw.ellipse(surf, p["f3"], (cx + 19, by - 20, 22, 18))
                pygame.draw.ellipse(surf, (180, 20, 20), (cx + 22, by - 12, 20, 10))
                for i in range(3):
                    pygame.draw.polygon(surf, (242, 232, 222),
                        [(cx + 24 + i * 5, by - 12), (cx + 22 + i * 5, by - 5), (cx + 27 + i * 5, by - 5)])
                pygame.draw.circle(surf, p["a1"], (cx + 21, by - 18), 4)
                pygame.draw.circle(surf, (0, 0, 0), (cx + 21, by - 18), 2)
                for lx, ly in [(cx - 18, by + 15), (cx - 5, by + 15), (cx + 5, by + 15), (cx + 18, by + 15)]:
                    pygame.draw.rect(surf, p["f2"], (lx - 4, ly, 8, 16))
                    for co in (-3, 0, 3):
                        pygame.draw.line(surf, p["f1"], (lx + co, ly + 16), (lx + co, ly + 22))
                for _ in range(22):
                    fx = rng.randint(cx - 22, cx + 22)
                    fy = rng.randint(by - 15, by + 8)
                    pygame.draw.line(surf, p["f1"], (fx, fy), (fx + rng.randint(-3, 3), fy + rng.randint(-4, -1)))
                for i in range(6):
                    sx = cx - 22 + i * 8
                    pygame.draw.polygon(surf, p["f1"], [(sx - 3, by - 12), (sx, by - 26), (sx + 3, by - 12)])
                _glow(surf, cx + 21, by - 18, 10, p["gl"], 82)

            elif theme == "NATURE":
                by = sky_h - 56
                pygame.draw.polygon(surf, p["f2"],
                    [(cx - 8, by + 5), (cx - 12, by + 46), (cx + 12, by + 46), (cx + 8, by + 5)])
                pygame.draw.polygon(surf, p["f3"],
                    [(cx - 5, by + 8), (cx - 8, by + 43), (cx + 8, by + 43), (cx + 5, by + 8)])
                pygame.draw.circle(surf, p["f2"], (cx, by - 6), 15)
                pygame.draw.circle(surf, p["f3"], (cx, by - 7), 12)
                pygame.draw.circle(surf, p["a1"], (cx - 4, by - 8), 3)
                pygame.draw.circle(surf, p["a1"], (cx + 4, by - 8), 3)
                petal_cols = [(255, 80, 122), (255, 182, 42), (122, 222, 62), (82, 182, 255)]
                for i in range(8):
                    ang = math.radians(i * 45)
                    px2 = cx + int(math.cos(ang) * 15)
                    py2 = by - 6 + int(math.sin(ang) * 15)
                    pygame.draw.circle(surf, petal_cols[i % 4], (px2, py2), 4)
                arm_l = [(cx - 8, by + 12)]
                arm_r = [(cx + 8, by + 12)]
                for j in range(5):
                    arm_l.append((cx - 8 - j * 6 + rng.randint(-2, 2), by + 12 - j * 5))
                    arm_r.append((cx + 8 + j * 6 + rng.randint(-2, 2), by + 12 - j * 5))
                pygame.draw.lines(surf, p["f2"], False, arm_l, 3)
                pygame.draw.lines(surf, p["f2"], False, arm_r, 3)
                for pt in arm_l[1:] + arm_r[1:]:
                    pygame.draw.circle(surf, p["a1"], pt, 5)
                for j in range(4):
                    rx = cx - 6 + j * 4
                    pygame.draw.line(surf, p["f2"], (rx, by + 46),
                        (rx + rng.randint(-6, 6), by + 58), 3)
                _glow(surf, cx, by - 6, 20, p["gl"], 72)

            elif theme == "SHADOW":
                by = sky_h - 56
                pygame.draw.polygon(surf, p["f1"],
                    [(cx, by - 15), (cx - 15, by + 5), (cx - 18, by + 42), (cx + 18, by + 42), (cx + 15, by + 5)])
                pygame.draw.polygon(surf, p["f2"],
                    [(cx, by - 12), (cx - 11, by + 7), (cx - 14, by + 38), (cx + 14, by + 38), (cx + 11, by + 7)])
                pygame.draw.circle(surf, p["f1"], (cx, by - 9), 14)
                pygame.draw.circle(surf, p["f2"], (cx, by - 9), 11)
                pygame.draw.circle(surf, p["a1"], (cx - 4, by - 10), 4)
                pygame.draw.circle(surf, p["a1"], (cx + 4, by - 10), 4)
                pygame.draw.circle(surf, p["a2"], (cx - 4, by - 10), 2)
                pygame.draw.circle(surf, p["a2"], (cx + 4, by - 10), 2)
                for i in range(6):
                    ang = math.radians(180 + i * 30 + rng.randint(-10, 10))
                    tl  = rng.randint(16, 36)
                    for j in range(0, tl, 3):
                        tx = cx + int(math.cos(ang) * j) + rng.randint(-2, 2)
                        ty = by + 38 + int(math.sin(ang) * j)
                        pygame.draw.circle(surf, p["f2"], (tx, ty), 2)
                _glow(surf, cx - 4, by - 10, 13, p["gl"], 125)
                _glow(surf, cx + 4, by - 10, 13, p["gl"], 125)

            elif theme == "ARCANE":
                by = sky_h - 60
                pygame.draw.polygon(surf, p["f1"], [(cx, by), (cx - 17, by + 52), (cx + 17, by + 52)])
                pygame.draw.polygon(surf, p["f2"], [(cx, by + 2), (cx - 13, by + 50), (cx + 13, by + 50)])
                pygame.draw.rect(surf, p["f2"], (cx - 9, by, 18, 24))
                pygame.draw.circle(surf, p["f3"], (cx, by - 7), 12)
                pygame.draw.circle(surf, (202, 182, 152), (cx, by - 8), 9)
                pygame.draw.polygon(surf, p["f1"],
                    [(cx - 13, by - 14), (cx, by - 42), (cx + 13, by - 14)])
                pygame.draw.ellipse(surf, p["f2"], (cx - 15, by - 18, 30, 8))
                pygame.draw.circle(surf, p["a1"], (cx, by - 32), 3)
                pygame.draw.line(surf, (100, 72, 32), (cx + 15, by + 50), (cx + 20, by - 20), 3)
                pygame.draw.circle(surf, p["a1"], (cx + 20, by - 26), 8)
                pygame.draw.circle(surf, p["a2"], (cx + 20, by - 26), 5)
                pygame.draw.circle(surf, p["a1"], (cx - 3, by - 9), 2)
                pygame.draw.circle(surf, p["a1"], (cx + 3, by - 9), 2)
                for i in range(3):
                    ang = math.radians(i * 120)
                    rx  = cx + int(math.cos(ang) * 30)
                    ry  = by + 20 + int(math.sin(ang) * 15)
                    pygame.draw.circle(surf, p["a2"], (rx, ry), 6, 1)
                    pygame.draw.circle(surf, p["a2"], (rx, ry), 3, 1)
                _glow(surf, cx + 20, by - 26, 15, p["gl"], 125)

            elif theme == "WARRIOR":
                by = sky_h - 56
                pygame.draw.rect(surf, p["f2"], (cx - 10, by + 30, 8, 22))
                pygame.draw.rect(surf, p["f2"], (cx + 2,  by + 30, 8, 22))
                pygame.draw.rect(surf, p["f3"], (cx - 9,  by + 30, 6, 20))
                pygame.draw.rect(surf, p["f3"], (cx + 3,  by + 30, 6, 20))
                pygame.draw.rect(surf, p["f2"], (cx - 12, by, 24, 32))
                pygame.draw.rect(surf, p["f3"], (cx - 10, by + 2, 20, 28))
                pygame.draw.line(surf, p["a1"], (cx, by + 2), (cx, by + 28), 1)
                pygame.draw.ellipse(surf, p["a2"], (cx - 6, by + 8, 12, 14))
                pygame.draw.ellipse(surf, p["f2"], (cx - 19, by - 2, 10, 14))
                pygame.draw.ellipse(surf, p["f2"], (cx + 9,  by - 2, 10, 14))
                pygame.draw.circle(surf, p["f2"], (cx, by - 10), 14)
                pygame.draw.circle(surf, p["f3"], (cx, by - 11), 11)
                pygame.draw.rect(surf, p["f1"], (cx - 8, by - 14, 16, 5), border_radius=2)
                pygame.draw.line(surf, p["f1"], (cx, by - 14), (cx, by - 9))
                for i in range(6):
                    pygame.draw.circle(surf, p["a1"], (cx - 4 + i, by - 24 - i), 2)
                pygame.draw.polygon(surf, p["f2"],
                    [(cx - 22, by + 5), (cx - 22, by + 30), (cx - 30, by + 20)])
                pygame.draw.polygon(surf, p["f3"],
                    [(cx - 22, by + 7), (cx - 22, by + 28), (cx - 27, by + 20)])
                pygame.draw.line(surf, p["a1"], (cx - 22, by + 5), (cx - 22, by + 30))
                pygame.draw.line(surf, p["a1"], (cx - 22, by + 17), (cx - 30, by + 17))
                pygame.draw.line(surf, (200, 200, 222), (cx + 15, by + 5), (cx + 30, by - 30), 4)
                pygame.draw.line(surf, (242, 242, 255), (cx + 16, by + 4), (cx + 29, by - 29), 2)
                pygame.draw.line(surf, (142, 102, 22), (cx + 10, by - 5), (cx + 22, by - 5), 3)
                pygame.draw.line(surf, (255, 255, 255), (cx + 17, by + 2), (cx + 28, by - 27))
                _glow(surf, cx + 30, by - 30, 8, p["gl"], 82)

            elif theme == "GOLD":
                by = sky_h - 56
                pygame.draw.polygon(surf, p["f2"], [(cx, by), (cx - 18, by + 52), (cx + 18, by + 52)])
                pygame.draw.polygon(surf, p["f3"], [(cx, by + 2), (cx - 14, by + 50), (cx + 14, by + 50)])
                pygame.draw.rect(surf, p["f2"], (cx - 10, by, 20, 28))
                for i in range(6):
                    pygame.draw.line(surf, p["a1"],
                        (cx - 18 + i * 6, by + 50 - i * 3), (cx - 12 + i * 6, by + 50 - i * 3))
                pygame.draw.circle(surf, (222, 182, 122), (cx, by - 9), 13)
                pygame.draw.circle(surf, (238, 198, 142), (cx, by - 10), 10)
                pygame.draw.rect(surf, p["a2"], (cx - 10, by - 22, 20, 8))
                for i in range(4):
                    pygame.draw.polygon(surf, p["a1"],
                        [(cx - 8 + i * 5, by - 22), (cx - 6 + i * 5, by - 29), (cx - 4 + i * 5, by - 22)])
                for i in range(3):
                    pygame.draw.circle(surf, (255, 82, 82), (cx - 7 + i * 7, by - 21), 2)
                pygame.draw.circle(surf, (122, 82, 12), (cx + 19, by + 22), 13)
                pygame.draw.circle(surf, p["a2"], (cx + 19, by + 22), 10)
                pygame.draw.circle(surf, p["a1"], (cx + 19, by + 18), 5)
                pygame.draw.line(surf, (102, 62, 5), (cx + 12, by + 12), (cx + 19, by + 10), 2)
                pygame.draw.circle(surf, (62, 42, 22), (cx - 3, by - 11), 2)
                pygame.draw.circle(surf, (62, 42, 22), (cx + 3, by - 11), 2)
                _glow(surf, cx + 19, by + 22, 16, p["gl"], 82)

            elif theme == "RELIC":
                by   = sky_h - 26
                art_y = by - 30
                pygame.draw.rect(surf, (45, 30, 56), (cx - 15, by, 30, 26))
                pygame.draw.rect(surf, (55, 38, 70), (cx - 15, by, 30, 3))
                pygame.draw.rect(surf, (55, 38, 70), (cx - 15, by + 23, 30, 3))
                for i in range(3):
                    pygame.draw.line(surf, (122, 82, 182),
                        (cx - 10 + i * 10, by + 5), (cx - 10 + i * 10, by + 18))
                pygame.draw.circle(surf, p["a2"], (cx, art_y), 19, 2)
                pygame.draw.circle(surf, p["f2"], (cx, art_y), 16)
                pygame.draw.circle(surf, p["f3"], (cx, art_y), 12)
                pygame.draw.circle(surf, p["a1"], (cx, art_y), 7)
                pygame.draw.circle(surf, (255, 255, 255), (cx - 4, art_y - 4), 4)
                for i in range(8):
                    ang = math.radians(i * 45)
                    px2 = cx + int(math.cos(ang) * 14)
                    py2 = art_y + int(math.sin(ang) * 14)
                    pygame.draw.line(surf, p["a2"], (cx, art_y), (px2, py2), 1)
                for i in range(8):
                    ang = math.radians(i * 45 + 22.5)
                    bl  = rng.randint(16, 32)
                    pygame.draw.line(surf, p["a1"], (cx, art_y),
                        (cx + int(math.cos(ang) * bl), art_y + int(math.sin(ang) * bl)))
                _glow(surf, cx, art_y, 28, p["gl"], 155)

            # ── Foreground particles ─────────────────────────────────────────
            for _ in range(rng.randint(6, 14)):
                pygame.draw.circle(surf, p["pt"],
                    (rng.randint(5, W - 5), rng.randint(5, H - 20)), rng.randint(1, 2))

            if theme in ("FIRE", "BLOOD"):
                for _ in range(12):
                    c = p["a1"] if rng.random() < 0.5 else p["a2"]
                    pygame.draw.circle(surf, c,
                        (rng.randint(5, W - 5), rng.randint(H // 2, H - 10)), rng.randint(1, 2))
            elif theme == "ARCANE":
                for _ in range(8):
                    px2 = rng.randint(5, W - 5)
                    py2 = rng.randint(5, H - 5)
                    pygame.draw.circle(surf, p["a1"], (px2, py2), 1)
                    pygame.draw.circle(surf, p["a2"], (px2 + 1, py2 + 1), 1)
            elif theme in ("NATURE", "AERIAL"):
                petal_cols = [(255, 82, 122), (255, 182, 42), (122, 222, 62)]
                for _ in range(8):
                    c = petal_cols[rng.randint(0, 2)]
                    pygame.draw.ellipse(surf, c,
                        (rng.randint(5, W - 5), rng.randint(5, H - 5), 6, 3))
            elif theme == "LIGHTNING":
                for _ in range(6):
                    lx2, ly2 = rng.randint(5, W - 5), rng.randint(5, H // 2)
                    for _ in range(3):
                        nx = lx2 + rng.randint(-5, 5)
                        ny = ly2 + rng.randint(2, 6)
                        pygame.draw.line(surf, p["a1"], (lx2, ly2), (nx, ny))
                        lx2, ly2 = nx, ny

            # ── Edge vignette ────────────────────────────────────────────────
            vig = pygame.Surface((W, H), pygame.SRCALPHA)
            vig.fill((0, 0, 0, 0))
            vd = 28
            for i in range(vd):
                alpha = int(148 * (1 - i / vd) ** 2)
                pygame.draw.rect(vig, (0, 0, 0, alpha), (i, i, W - 2 * i, H - 2 * i), 1)
            surf.blit(vig, (0, 0))

            self.card_assets[card.name] = surf

    def get(self, name):
        return self.assets.get(name)

    def get_tile_name(self, tile_id):
        return self.asset_id_map.get(tile_id)

    def get_tile_id(self, name):
        return self.asset_id_map.get(name, 0)
