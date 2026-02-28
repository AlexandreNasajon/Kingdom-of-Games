import pygame
import math
from core.constants import *


def draw_rect_alpha(surface, color, rect, **kwargs):
    shape_surf = pygame.Surface(pygame.Rect(rect).size, pygame.SRCALPHA)
    pygame.draw.rect(shape_surf, color, shape_surf.get_rect(), **kwargs)
    surface.blit(shape_surf, rect)


def draw_gradient_rect(surface, rect, color_top, color_bot):
    r = pygame.Rect(rect)
    for y in range(r.height):
        t = y / max(r.height - 1, 1)
        c = tuple(int(color_top[i] + (color_bot[i] - color_top[i]) * t) for i in range(min(len(color_top), len(color_bot))))
        pygame.draw.line(surface, c, (r.x, r.y + y), (r.x + r.width, r.y + y))


def draw_panel(surface, rect, border_radius=8):
    r = pygame.Rect(rect)
    # Deeper drop shadow
    shadow = pygame.Surface((r.width + 8, r.height + 8), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 90), (0, 0, r.width + 8, r.height + 8), border_radius=border_radius + 4)
    surface.blit(shadow, (r.x - 2, r.y + 3))
    # Deep purple-tinted dark background
    draw_rect_alpha(surface, (16, 12, 26, 230), r, border_radius=border_radius)
    # Subtle inner highlight
    inner = r.inflate(-2, -2)
    draw_rect_alpha(surface, (60, 48, 80, 30), inner, border_radius=max(0, border_radius - 1))
    # Warm gold border
    pygame.draw.rect(surface, COLOR_BORDER_GOLD, r, 2, border_radius=border_radius)
    # Top highlight line
    highlight = pygame.Rect(r.x + 5, r.y + 2, r.width - 10, 1)
    draw_rect_alpha(surface, (255, 255, 255, 45), highlight)


class Fonts:
    def __init__(self):
        # Try fantasy serif fonts for headers and UI text
        serif = None
        for name in ("Palatino Linotype", "Book Antiqua", "Georgia", "Times New Roman"):
            if pygame.font.match_font(name):
                serif = name
                break
        self.normal      = pygame.font.SysFont(serif, 24, bold=True)
        self.small       = pygame.font.SysFont(serif, 16, bold=True)
        self.card        = pygame.font.SysFont(serif, 12, bold=True)
        self.tiny        = pygame.font.SysFont(serif, 10, bold=True)
        self.stat        = pygame.font.SysFont(serif, 16, bold=True)
        self.title       = pygame.font.SysFont(serif, 32, bold=True)
        self.large_title = pygame.font.SysFont(serif, 48, bold=True)
        self.card_name   = pygame.font.SysFont(serif, 11, bold=True)


# Richer rarity gem colors
RARITY_COLORS = {
    "COMMON": COLOR_COMMON,
    "RARE":   COLOR_RARE,
    "EPIC":   COLOR_EPIC,
}

# 3-stop metallic gradient [darkest, mid, highlight] for 4-layer beveled frame
RARITY_FRAME_GRADIENT = {
    "COMMON": [(90, 85, 78),   (160, 152, 140), (210, 205, 195)],
    "RARE":   [(20, 50,  130), (50,  110, 210), (120, 180, 255)],
    "EPIC":   [(80, 18,  140), (150, 40,  230), (220, 110, 255)],
}

# Human-readable prefix labels for each TriggerType shown on card text
# User requested removing "On " prefixes and keeping just the symbol + keyword if present in text
_TRIGGER_LABELS = {
    "ATTACK":      "⚔",
    "DEFEND":      "🛡",
    "ABILITY":     "✦",
    "GRUDGE":      "☠",
    "RUSH":        "⚡",
    "SURVIVOR":    "❤",
    "LOOT":        "◈",
    "ENTER":       "▶",
    "DEATH":       "✝",
    "HARVEST":     "◉",
    "CLOSURE":     "◷",
    "START_TURN":  "☀",
    "RELIC":       "◆",
    "NONE":        "",
}

# Art area gradient (top_color, bottom_color) per card type
TYPE_ART_COLORS = {
    "UNIT":    ((140, 55,  50),  (60,  20,  20)),
    "SUPPORT": ((50,  90,  130), (20,  40,  70)),
    "RELIC":   ((130, 105, 40),  (60,  50,  12)),
    "SPELL":   ((40,  130, 100), (12,  60,  45)),
    "TRAP":    ((130, 45,  120), (55,  12,  60)),
}


class Renderer:
    def __init__(self, screen, fonts, asset_mgr):
        self.screen = screen
        self.fonts  = fonts
        self.assets = asset_mgr
        # Cache art overlay gradients keyed by width (pre-rendered SRCALPHA surfaces)
        self._art_overlay_cache = {}

    def _get_art_overlay(self, width):
        """Return (or build+cache) a transparent→black gradient surface of (width, 28)."""
        if width not in self._art_overlay_cache:
            ov = pygame.Surface((width, 28), pygame.SRCALPHA)
            for row in range(28):
                a = int((row / 27) * 180)
                pygame.draw.line(ov, (0, 0, 0, a), (0, row), (width, row))
            self._art_overlay_cache[width] = ov
        return self._art_overlay_cache[width]

    def draw_selection_aura(self, x, y, w, h, color=COLOR_AURA_VALID):
        glow_color = color
        t = pygame.time.get_ticks() / 280.0
        pulse = (math.sin(t) + 1) * 0.5
        # 4-layer glow — warmer and faster pulse
        draw_rect_alpha(self.screen, (*glow_color, int(12 + pulse * 18)), (x - 9, y - 9, w + 18, h + 18), border_radius=14)
        draw_rect_alpha(self.screen, (*glow_color, int(30 + pulse * 30)), (x - 5, y - 5, w + 10, h + 10), border_radius=12)
        draw_rect_alpha(self.screen, (*glow_color, int(70 + pulse * 50)), (x - 2, y - 2, w + 4,  h + 4),  border_radius=10)
        pygame.draw.rect(self.screen, glow_color, (x - 1, y - 1, w + 2, h + 2), 1, border_radius=9)

    def draw_card(self, card, x, y, w=CARD_WIDTH, h=CARD_HEIGHT, hover=False, surface=None, show_rarity=False):
        """Render a premium TCG-standard card at position (x,y) with given dimensions."""
        target = surface if surface else self.screen
        f = self.fonts
        ticks = pygame.time.get_ticks()
        scale = w / CARD_WIDTH   # 1.0 for standard, <1 for small renders

        rarity_name = card.rarity.name if hasattr(card, "rarity") else "COMMON"
        frame_grad  = RARITY_FRAME_GRADIENT.get(rarity_name, RARITY_FRAME_GRADIENT["COMMON"])
        frame_dark, frame_mid, frame_hi = frame_grad[0], frame_grad[1], frame_grad[2]
        r_col = RARITY_COLORS.get(rarity_name, (180, 180, 180))
        type_name = card.card_type.name if hasattr(card, "card_type") else "UNIT"
        is_unit = (type_name == "UNIT")

        # ── 1. DROP SHADOW ────────────────────────────────────────────────
        sh_off = max(2, int(6 * scale))
        shadow_rect = (x + sh_off//2, y + sh_off//2, w, h)
        draw_rect_alpha(target, (0, 0, 0, 140), shadow_rect, border_radius=12)

        # ── 2. CARD FRAME & BACKGROUND ────────────────────────────────────
        rect = pygame.Rect(x, y, w, h)
        
        # Check for custom background asset
        bg_img = self.assets.assets.get("card_bg")
        if bg_img:
            # Scale background to fit card dimensions
            scaled_bg = pygame.transform.smoothscale(bg_img, (w, h))
            target.blit(scaled_bg, (x, y))
        else:
            # Fallback to procedural drawing
            # Base fill (dark)
            pygame.draw.rect(target, (20, 18, 25), rect, border_radius=12)
            
            # Frame Border (Metallic Gradient Simulation)
            pygame.draw.rect(target, frame_dark, rect, border_radius=12) # Base dark
            
            # Outer Frame (Dark Metallic)
            draw_gradient_rect(target, rect, frame_mid, frame_dark)
            
            # Middle Frame (Lighter Metallic)
            inner_rect = rect.inflate(-6, -6)
            draw_gradient_rect(target, inner_rect, frame_hi, frame_mid)
            
            # Content Area (Dark Background)
            content_rect = rect.inflate(-10, -10)
            pygame.draw.rect(target, (30, 28, 35), content_rect, border_radius=6)
            
            # Subtle texture/noise pattern on background
            for _ in range(20):
                nx = x + 6 + int((w-12) * (ticks % 100 + _*7)/200) % (w-12)
                ny = y + 6 + int((h-12) * (ticks % 130 + _*3)/200) % (h-12)
                target.set_at((nx, ny), (40, 38, 45))

        # ── 3. ARTWORK (Top-Middle) ──────────────────────────────────────
        # TCG Style: Art is central
        art_margin = 7
        art_h = int(h * 0.48)
        art_rect = pygame.Rect(x + art_margin, y + 26, w - art_margin*2, art_h)
        
        # Art Frame/Bevel (Gold/Silver based on rarity?)
        # Let's use a generic dark bevel
        if art_rect.w > 0 and art_rect.h > 0:
            pygame.draw.rect(target, (10, 10, 10), art_rect.inflate(2, 2))
            
            # Fallback Background Gradient
            art_pair = TYPE_ART_COLORS.get(type_name, ((80, 80, 80), (40, 40, 40)))
            draw_gradient_rect(target, art_rect, art_pair[0], art_pair[1])

            # Draw Image
            if card.name in self.assets.card_assets:
                img = self.assets.card_assets[card.name]
                # Scale and Crop to fill art_rect
                img_ratio = img.get_width() / img.get_height()
                target_ratio = art_rect.w / art_rect.h
                
                if img_ratio > target_ratio:
                    # Image is wider -> scale by height
                    new_h = art_rect.h
                    new_w = int(new_h * img_ratio)
                    scaled = pygame.transform.smoothscale(img, (new_w, new_h))
                    # Center horizontally
                    offset_x = (new_w - art_rect.w) // 2
                    target.set_clip(art_rect)
                    target.blit(scaled, (art_rect.x - offset_x, art_rect.y))
                    target.set_clip(None)
                else:
                    # Image is taller -> scale by width
                    new_w = art_rect.w
                    new_h = int(new_w / img_ratio)
                    scaled = pygame.transform.smoothscale(img, (new_w, new_h))
                    # Center vertically
                    offset_y = (new_h - art_rect.h) // 2
                    target.set_clip(art_rect)
                    target.blit(scaled, (art_rect.x, art_rect.y - offset_y))
                    target.set_clip(None)
            else:
                # Procedural Pattern for missing art
                cs_surf = pygame.Surface((art_rect.w, art_rect.h), pygame.SRCALPHA)
                for ci in range(0, art_rect.w + art_rect.h, 10):
                    pygame.draw.line(cs_surf, (255, 255, 255, 10), (ci, 0), (0, ci), 2)
                target.blit(cs_surf, art_rect.topleft)

            # Inner Shadow on Art (Vignette)
            draw_rect_alpha(target, (0,0,0,40), art_rect)
            # Inner highlight border
            pygame.draw.rect(target, (180, 180, 180), art_rect, 1)

        # ── 4. NAME BANNER (Top Center) ──────────────────────────────────
        # Floating banner style
        banner_h = 24
        banner_y = y + 5
        banner_w = w - 18
        banner_x = x + 9
        
        # Banner Shape (Ribbon-like)
        banner_rect = pygame.Rect(banner_x, banner_y, banner_w, banner_h)
        
        if banner_rect.w > 0 and banner_rect.h > 0:
            # Banner Background (Dark transparency with gradient)
            draw_rect_alpha(target, (10, 8, 15, 220), banner_rect, border_radius=4)
            # Metallic rim
            pygame.draw.rect(target, frame_hi, banner_rect, 1, border_radius=4)
            
            # Name Text
            name_str = card.name
            name_surf = f.card_name.render(name_str, True, (255, 250, 240))
            name_sh = f.card_name.render(name_str, True, (0, 0, 0))
            
            # Scale down text if too long
            target_w = banner_w - 10
            if target_w > 0:
                if name_surf.get_width() > target_w:
                     name_surf = pygame.transform.smoothscale(name_surf, (target_w, name_surf.get_height()))
                     name_sh = pygame.transform.smoothscale(name_sh, (target_w, name_sh.get_height()))
                     
                target.blit(name_sh, (banner_rect.centerx - name_surf.get_width()//2 + 1, banner_rect.centery - name_surf.get_height()//2 + 1))
                target.blit(name_surf, (banner_rect.centerx - name_surf.get_width()//2, banner_rect.centery - name_surf.get_height()//2))

        # ── 5. TYPE & TEXT BOX (Bottom Half) ─────────────────────────────
        # Type Line (Just below Art)
        type_y = art_rect.bottom + 3
        type_h = 14
        
        # Type Text
        type_str = type_name.capitalize()
        if hasattr(card, "subtype") and card.subtype:
            type_str += f" - {card.subtype.name.replace('_',' ').title()}"
            
        type_surf = f.tiny.render(type_str, True, (200, 200, 200))
        target.blit(type_surf, (x + w//2 - type_surf.get_width()//2, type_y))
        
        # Description Box (Parchment area)
        desc_y = type_y + type_h + 2
        desc_h = (y + h - 8) - desc_y - (18 if is_unit else 4) # Reserve space for stats if unit
        desc_rect = pygame.Rect(x + 8, desc_y, w - 16, max(0, desc_h))
        
        if desc_rect.h > 10 and desc_rect.w > 0:
            # Parchment Background (Gradient)
            # Top-down gradient for depth
            draw_gradient_rect(target, desc_rect, (235, 230, 220), (215, 210, 200))
            
            # Inner Shadow/Border
            pygame.draw.rect(target, (180, 170, 150), desc_rect, 1, border_radius=4)
            
            # Text Rendering
            # Build Text
            full_text = ""
            if hasattr(card, "passives") and card.passives:
                p_txt = ", ".join(p.name.replace("_", " ").title() for p in card.passives)
                full_text += f"[{p_txt}]\n"
                
            if hasattr(card, "effects") and card.effects:
                for eff in card.effects:
                    if hasattr(eff, "description") and eff.description:
                        # Add symbols for triggers
                        trigger = getattr(eff, "trigger", None)
                        t_name = getattr(trigger, "name", "NONE") if trigger else "NONE"
                        label = _TRIGGER_LABELS.get(t_name, "")
                        desc = eff.description
                        if desc.lower().startswith("on "):
                            desc = desc[3:].strip()
                        full_text += (f"{label} {desc}" if label else desc) + "\n"
            
            if not full_text.strip() and hasattr(card, "flavor_text") and card.flavor_text:
                full_text = f"_{card.flavor_text}_" # Use underscores to denote italics (logic handled below)

            # Simple Word Wrap & Render
            words = full_text.replace("\n", " \n ").split(" ")
            lines = []
            cur_line = []
            max_w = desc_rect.w - 6
            
            for word in words:
                if word == "\n":
                    lines.append(" ".join(cur_line))
                    cur_line = []
                    continue
                
                test_line = " ".join(cur_line + [word])
                if f.card.size(test_line)[0] < max_w:
                    cur_line.append(word)
                else:
                    lines.append(" ".join(cur_line))
                    cur_line = [word]
            if cur_line: lines.append(" ".join(cur_line))
            
            # Render Lines
            line_y = desc_rect.y + 4
            line_h = 11
            for line in lines:
                if line_y + line_h > desc_rect.bottom - 2: break
                
                # Check for "Keywords" (start with symbols or [)
                color = (20, 20, 20)
                is_bold = False
                if line.startswith(("[", "⚔", "🛡", "✦", "☠", "⚡")):
                    color = (0, 0, 0)
                    is_bold = True
                elif line.startswith("_") and line.endswith("_"):
                    # Flavor text
                    line = line[1:-1]
                    color = (80, 80, 80)
                
                font_to_use = f.card # Already bold-ish, but distinct color helps
                txt_surf = font_to_use.render(line, True, color)
                target.blit(txt_surf, (desc_rect.x + 3, line_y))
                line_y += line_h

        # ── 6. COST GEM (Top Left Corner) ────────────────────────────────
        cost_cx, cost_cy = x + 4, y + 4
        
        cost_icon = self.assets.assets.get("icon_coin")
        if cost_icon:
            # Use Icon
            icon_size = int(32 * scale)
            scaled_icon = pygame.transform.smoothscale(cost_icon, (icon_size, icon_size))
            scaled_icon.fill(COLOR_MANA_GEM, special_flags=pygame.BLEND_RGBA_MULT)
            target.blit(scaled_icon, (x - 2, y - 2))
            
            # Recenter text over icon
            cost_cx = x - 2 + icon_size // 2
            cost_cy = y - 2 + icon_size // 2
        else:
            # Hexagon Shape Fallback
            cost_size = 13
            hex_pts = []
            for i in range(6):
                ang_rad = math.radians(30 + 60 * i)
                hx = cost_cx + math.cos(ang_rad) * cost_size
                hy = cost_cy + math.sin(ang_rad) * cost_size
                hex_pts.append((hx, hy))
                
            pygame.draw.polygon(target, COLOR_MANA_GEM, hex_pts) # Yellow fill
            # Highlight (Top-left facets)
            pygame.draw.lines(target, (255, 230, 100), False, hex_pts[2:5], 2)
            # Shadow (Bottom-right facets)
            pygame.draw.lines(target, (160, 120, 10), False, hex_pts[5:] + hex_pts[:2], 2)
        
        # Cost Number
        cost_str = str(card.cost)
        cost_surf = f.normal.render(cost_str, True, (255, 255, 255))
        cost_sh = f.normal.render(cost_str, True, (0, 0, 0))
        target.blit(cost_sh, (cost_cx - cost_surf.get_width()//2 + 1, cost_cy - cost_surf.get_height()//2 + 1))
        target.blit(cost_surf, (cost_cx - cost_surf.get_width()//2, cost_cy - cost_surf.get_height()//2))

        # ── 7. UNIT STATS (Bottom Corners) ───────────────────────────────
        if is_unit:
            atk = getattr(card, "current_attack", getattr(card, "attack", getattr(card, "base_attack", 0)))
            dfe = getattr(card, "defense", getattr(card, "base_defense", 0))
            
            # Attack (Bottom Left)
            atk_icon = self.assets.assets.get("icon_atk")
            if atk_icon:
                icon_size = int(32 * scale)
                scaled_icon = pygame.transform.smoothscale(atk_icon, (icon_size, icon_size))
                scaled_icon.fill(COLOR_ATK_RED, special_flags=pygame.BLEND_RGBA_MULT)
                # Adjust position to be in corner
                target.blit(scaled_icon, (x - 4, y + h - icon_size + 4))
                atk_cx = x - 4 + icon_size // 2
                atk_cy = y + h - icon_size + 4 + icon_size // 2
            else:
                atk_cx, atk_cy = x + 6, y + h - 6
                # Gradient Circle
                pygame.draw.circle(target, COLOR_ATK_RED, (atk_cx, atk_cy), 12) # Base Red
                pygame.draw.circle(target, (220, 80, 80), (atk_cx-3, atk_cy-3), 6) # Highlight
                pygame.draw.circle(target, (255, 255, 255), (atk_cx, atk_cy), 12, 2) # Border
            
            atk_str = str(atk)
            atk_surf = f.normal.render(atk_str, True, (255, 255, 255))
            atk_sh = f.normal.render(atk_str, True, (0, 0, 0))
            target.blit(atk_sh, (atk_cx - atk_surf.get_width()//2 + 1, atk_cy - atk_surf.get_height()//2 + 1))
            target.blit(atk_surf, (atk_cx - atk_surf.get_width()//2, atk_cy - atk_surf.get_height()//2))
            
            # Defense (Bottom Right)
            def_icon = self.assets.assets.get("icon_def")
            if def_icon:
                icon_size = int(32 * scale)
                scaled_icon = pygame.transform.smoothscale(def_icon, (icon_size, icon_size))
                scaled_icon.fill(COLOR_DEF_BLUE, special_flags=pygame.BLEND_RGBA_MULT)
                # Adjust position to be in corner
                target.blit(scaled_icon, (x + w - icon_size + 4, y + h - icon_size + 4))
                def_cx = x + w - icon_size + 4 + icon_size // 2
                def_cy = y + h - icon_size + 4 + icon_size // 2
            else:
                def_cx, def_cy = x + w - 6, y + h - 6
                # Blue Gradient
                pygame.draw.circle(target, COLOR_DEF_BLUE, (def_cx, def_cy), 12) # Base Blue
                pygame.draw.circle(target, (80, 120, 220), (def_cx-3, def_cy-3), 6) # Highlight
                pygame.draw.circle(target, (255, 255, 255), (def_cx, def_cy), 12, 2) # Border
            
            def_str = str(dfe)
            def_surf = f.normal.render(def_str, True, (255, 255, 255))
            def_sh = f.normal.render(def_str, True, (0, 0, 0))
            target.blit(def_sh, (def_cx - def_surf.get_width()//2 + 1, def_cy - def_surf.get_height()//2 + 1))
            target.blit(def_surf, (def_cx - def_surf.get_width()//2, def_cy - def_surf.get_height()//2))

        # ── 8. RARITY GEM (Bottom Center, Small) ─────────────────────────
        if show_rarity or scale > 0.8:
            # Rarity Text (Bottom Center)
            rarity_str = rarity_name.upper()
            rarity_surf = f.tiny.render(rarity_str, True, (255, 255, 255))
            rarity_sh = f.tiny.render(rarity_str, True, (0, 0, 0))
            
            rx = x + w // 2 - rarity_surf.get_width() // 2
            ry = y + h - 14
            
            target.blit(rarity_sh, (rx + 1, ry + 1))
            target.blit(rarity_surf, (rx, ry))

        # ── 9. HOVER EFFECT ──────────────────────────────────────────────
        if hover:
            self.draw_selection_aura(x, y, w, h)


    def draw_hud(self, coins):
        panel_w    = 130
        panel_rect = pygame.Rect(14, 14, panel_w, 38)
        draw_panel(self.screen, panel_rect, border_radius=19)
        # Warm inner gradient
        inner_r = panel_rect.inflate(-4, -4)
        draw_gradient_rect(self.screen, inner_r, (50, 40, 20), (28, 20, 10))

        coin_sprite = self.assets.get("coin")
        if coin_sprite:
            # Tint the coin gold if it's a white template
            coin_tinted = coin_sprite.copy()
            coin_tinted.fill(COLOR_COIN_GOLD, special_flags=pygame.BLEND_RGBA_MULT)
            self.screen.blit(coin_tinted, (24, 23))
            txt_x = 24 + coin_sprite.get_width() + 6
        else:
            pygame.draw.circle(self.screen, (0, 0, 0),       (39, 34), 10)
            pygame.draw.circle(self.screen, COLOR_COIN_SHADOW, (38, 33), 10)
            pygame.draw.circle(self.screen, COLOR_COIN_GOLD,   (38, 33), 10, 1)
            pygame.draw.circle(self.screen, (255, 240, 120), (36, 31),  4)
            txt_x = 54

        coin_txt = self.fonts.stat.render(str(coins), True, COLOR_COIN_GOLD)
        shadow   = self.fonts.stat.render(str(coins), True, (0, 0, 0))
        self.screen.blit(shadow,   (txt_x + 1, 24))
        self.screen.blit(coin_txt, (txt_x,     23))

        # Decorative dot
        pygame.draw.circle(self.screen, (140, 115, 55), (panel_rect.right - 16, panel_rect.centery), 2)

        hint = self.fonts.tiny.render("Space: Menu", True, COLOR_TEXT_DIM)
        draw_rect_alpha(self.screen, (0, 0, 0, 100), (14, SCREEN_HEIGHT - 28, hint.get_width() + 12, 20), border_radius=5)
        self.screen.blit(hint, (20, SCREEN_HEIGHT - 25))

    def draw_dialogue_box(self, lines):
        box_w = SCREEN_WIDTH - 80
        box_h = 150
        box_x = (SCREEN_WIDTH - box_w) // 2
        box_y = SCREEN_HEIGHT - box_h - 30
        rect  = pygame.Rect(box_x, box_y, box_w, box_h)

        draw_panel(self.screen, rect, border_radius=10)
        # Warm parchment-dark interior gradient
        inner = rect.inflate(-4, -4)
        draw_gradient_rect(self.screen, inner, (48, 38, 22), (22, 16, 30))

        # Ornate "+" crosshair corner decorations
        accent_col = (160, 130, 70, 140)
        cs, ct = 10, 2
        corners = [
            (rect.x + 8,          rect.y + 8),
            (rect.right - 8 - cs, rect.y + 8),
            (rect.x + 8,          rect.bottom - 8 - cs),
            (rect.right - 8 - cs, rect.bottom - 8 - cs),
        ]
        for (ccx, ccy) in corners:
            draw_rect_alpha(self.screen, accent_col, (ccx, ccy + cs // 2 - ct // 2, cs, ct))
            draw_rect_alpha(self.screen, accent_col, (ccx + cs // 2 - ct // 2, ccy, ct, cs))

        # Parse speaker name from "NAME: rest of text"
        text_start_y = rect.y + 14
        text_lines   = list(lines)

        if text_lines:
            first = text_lines[0]
            if ":" in first:
                colon_idx    = first.index(":")
                speaker_name = first[:colon_idx].strip()
                rest_of_line = first[colon_idx + 1:].strip()
                spk_surf   = self.fonts.small.render(speaker_name, True, (210, 175, 90))
                spk_shadow = self.fonts.small.render(speaker_name, True, (0, 0, 0))
                self.screen.blit(spk_shadow, (rect.x + 26, text_start_y + 1))
                self.screen.blit(spk_surf,   (rect.x + 25, text_start_y))
                sep_y = text_start_y + spk_surf.get_height() + 2
                sep_w = spk_surf.get_width() + 30
                draw_rect_alpha(self.screen, (160, 130, 70, 100), (rect.x + 25, sep_y, sep_w, 1))
                text_start_y = sep_y + 5
                text_lines[0] = rest_of_line

        # Render text lines
        y_pos = text_start_y
        for line in text_lines:
            if not line:
                y_pos += 16
                continue
            if y_pos + 28 > rect.bottom - 10:
                break
            text_surf = self.fonts.normal.render(line, True, (235, 225, 205))
            text_shad = self.fonts.normal.render(line, True, (0, 0, 0))
            self.screen.blit(text_shad, (rect.x + 26, y_pos + 1))
            self.screen.blit(text_surf, (rect.x + 25, y_pos))
            y_pos += 30

        # Bobbing continue arrow
        t   = pygame.time.get_ticks() / 500.0
        bob = math.sin(t) * 2
        arrow_x = rect.right - 30
        arrow_y = rect.bottom - 20 + int(bob)
        pygame.draw.polygon(self.screen, (180, 150, 80),
                            [(arrow_x, arrow_y), (arrow_x + 8, arrow_y), (arrow_x + 4, arrow_y + 6)])
