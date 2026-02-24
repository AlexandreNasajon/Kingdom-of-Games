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
    pygame.draw.rect(surface, (145, 118, 58), r, 2, border_radius=border_radius)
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
        # UI sans-serif for small readability-critical text
        ui = None
        for name in ("Segoe UI", "Calibri", "Arial"):
            if pygame.font.match_font(name):
                ui = name
                break

        self.normal      = pygame.font.SysFont(serif, 24)
        self.small       = pygame.font.SysFont(serif, 16)
        self.card        = pygame.font.SysFont(ui,    12)
        self.tiny        = pygame.font.SysFont(ui,    10)
        self.stat        = pygame.font.SysFont(ui,    16, bold=True)
        self.title       = pygame.font.SysFont(serif, 32, bold=True)
        self.large_title = pygame.font.SysFont(serif, 48, bold=True)
        self.card_name   = pygame.font.SysFont(serif, 11)  # serif name on card header


# Richer rarity gem colors
RARITY_COLORS = {
    "COMMON": (200, 198, 192),
    "RARE":   (80,  160, 255),
    "EPIC":   (210, 80,  255),
}

# 3-stop metallic gradient [darkest, mid, highlight] for 4-layer beveled frame
RARITY_FRAME_GRADIENT = {
    "COMMON": [(90, 85, 78),   (160, 152, 140), (210, 205, 195)],
    "RARE":   [(20, 50,  130), (50,  110, 210), (120, 180, 255)],
    "EPIC":   [(80, 18,  140), (150, 40,  230), (220, 110, 255)],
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

    def draw_selection_aura(self, x, y, w, h):
        glow_color = (255, 210, 80)
        t = pygame.time.get_ticks() / 280.0
        pulse = (math.sin(t) + 1) * 0.5
        # 4-layer glow — warmer and faster pulse
        draw_rect_alpha(self.screen, (*glow_color, int(12 + pulse * 18)), (x - 9, y - 9, w + 18, h + 18), border_radius=14)
        draw_rect_alpha(self.screen, (*glow_color, int(30 + pulse * 30)), (x - 5, y - 5, w + 10, h + 10), border_radius=12)
        draw_rect_alpha(self.screen, (*glow_color, int(70 + pulse * 50)), (x - 2, y - 2, w + 4,  h + 4),  border_radius=10)
        pygame.draw.rect(self.screen, glow_color, (x - 1, y - 1, w + 2, h + 2), 1, border_radius=9)

    def draw_card(self, card, x, y, w=CARD_WIDTH, h=CARD_HEIGHT, hover=False, surface=None, show_rarity=False):
        target = surface if surface else self.screen
        f = self.fonts
        ticks = pygame.time.get_ticks()

        rarity_name = card.rarity.name if hasattr(card, "rarity") else "COMMON"
        frame_grad  = RARITY_FRAME_GRADIENT.get(rarity_name, RARITY_FRAME_GRADIENT["COMMON"])
        frame_dark, frame_mid, frame_hi = frame_grad[0], frame_grad[1], frame_grad[2]

        # ── 1. STRONGER DROP SHADOW ──────────────────────────────────────
        shadow = pygame.Surface((w + 10, h + 10), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 110), (0, 0, w + 10, h + 10), border_radius=10)
        target.blit(shadow, (x - 3, y + 4))

        # ── 2. RARITY GLOW AURA (subtle colored rect behind frame) ───────
        r_col = RARITY_COLORS.get(rarity_name, (180, 180, 180))
        draw_rect_alpha(target, (*r_col, 18), (x - 4, y - 4, w + 8, h + 8), border_radius=12)

        # ── 3. 4-LAYER METALLIC FRAME ─────────────────────────────────────
        pygame.draw.rect(target, frame_dark, (x,     y,     w,     h    ), border_radius=8)
        pygame.draw.rect(target, frame_mid,  (x + 1, y + 1, w - 2, h - 2), border_radius=7)
        pygame.draw.rect(target, frame_hi,   (x + 2, y + 2, w - 4, h - 4), border_radius=6)
        pygame.draw.rect(target, frame_mid,  (x + 3, y + 3, w - 6, h - 6), border_radius=5)

        # ── 4. DARK INTERIOR ─────────────────────────────────────────────
        pygame.draw.rect(target, (18, 14, 22), (x + 4, y + 4, w - 8, h - 8), border_radius=4)

        # ── 5. NAME HEADER BAR ───────────────────────────────────────────
        header_h = 20
        header_rect = pygame.Rect(x + 4, y + 4, w - 8, header_h)
        draw_gradient_rect(target, header_rect, (48, 40, 60), (30, 24, 40))

        # Card name — LEFT-ALIGNED, warm cream, serif
        name = card.name
        max_name_w = w - 38  # room for cost gem on right
        name_surf = f.card_name.render(name, True, (240, 228, 196))
        if name_surf.get_width() > max_name_w:
            while len(name) > 2 and f.card_name.size(name + "..")[0] > max_name_w:
                name = name[:-1]
            name += ".."
            name_surf = f.card_name.render(name, True, (240, 228, 196))
        name_sh = f.card_name.render(name, True, (0, 0, 0))
        name_y  = y + 4 + (header_h - name_surf.get_height()) // 2
        target.blit(name_sh,   (x + 7, name_y + 1))
        target.blit(name_surf, (x + 6, name_y))

        # Cost gem — RIGHT side of header
        gem_cx = x + w - 4 - 10
        gem_cy = y + 4 + header_h // 2
        gem_r  = 10
        pygame.draw.circle(target, (0, 0, 0),       (gem_cx + 1, gem_cy + 1), gem_r + 1)
        pygame.draw.circle(target, (20, 80,  185),   (gem_cx,     gem_cy),     gem_r)
        pygame.draw.circle(target, (60, 140, 255),   (gem_cx,     gem_cy),     gem_r, 1)
        pygame.draw.circle(target, (120, 200, 255),  (gem_cx - 2, gem_cy - 2), gem_r // 3)
        cost_surf = f.stat.render(str(card.cost), True, (255, 255, 255))
        target.blit(cost_surf, (gem_cx - cost_surf.get_width() // 2,
                                 gem_cy - cost_surf.get_height() // 2))

        # ── 6. ART AREA — 55% of card height ─────────────────────────────
        art_y = y + 4 + header_h + 2
        art_h = int(h * 0.55)
        art_rect = pygame.Rect(x + 4, art_y, w - 8, art_h)

        # Art border
        pygame.draw.rect(target, (0, 0, 0),
                         (art_rect.x - 1, art_rect.y - 1, art_rect.w + 2, art_rect.h + 2))

        type_name  = card.card_type.name if hasattr(card, "card_type") else "UNIT"
        art_pair   = TYPE_ART_COLORS.get(type_name, ((80, 80, 80), (40, 40, 40)))

        if card.name in self.assets.card_assets:
            img   = self.assets.card_assets[card.name]
            scale = art_rect.width / img.get_width()
            new_h = int(img.get_height() * scale)
            img   = pygame.transform.scale(img, (art_rect.width, new_h))
            crop_y = max(0, (new_h - art_h) // 2)
            target.set_clip(art_rect)
            target.blit(img, (art_rect.x, art_rect.y - crop_y))
            target.set_clip(None)
        else:
            draw_gradient_rect(target, art_rect, art_pair[0], art_pair[1])
            # Dim type initial centered in art
            icon_txt  = f.small.render(type_name[:1], True, (255, 255, 255))
            icon_surf = pygame.Surface(icon_txt.get_size(), pygame.SRCALPHA)
            icon_surf.blit(icon_txt, (0, 0))
            icon_surf.set_alpha(50)
            target.blit(icon_surf, (art_rect.centerx - icon_txt.get_width() // 2,
                                    art_rect.centery - icon_txt.get_height() // 2))

        # ── 7. ART GRADIENT OVERLAY + TYPE TEXT ──────────────────────────
        ov_surf = self._get_art_overlay(art_rect.width)
        target.blit(ov_surf, (art_rect.x, art_rect.bottom - 28))

        type_str = type_name
        if hasattr(card, "subtype") and card.subtype:
            type_str += f" / {card.subtype.name}"
        type_str  = type_str.upper()
        type_surf = f.tiny.render(type_str, True, (220, 190, 120))
        type_sh   = f.tiny.render(type_str, True, (0, 0, 0))
        type_tx   = art_rect.right - type_surf.get_width() - 4
        type_ty   = art_rect.bottom - type_surf.get_height() - 3
        target.blit(type_sh,   (type_tx + 1, type_ty + 1))
        target.blit(type_surf, (type_tx,     type_ty))

        # ── 8. EFFECT / DESCRIPTION AREA (parchment) ─────────────────────
        bottom_reserve = 22 if type_name == "UNIT" else 10
        effect_y = art_rect.bottom + 3
        effect_h = (y + h - 4) - effect_y - bottom_reserve
        effect_rect = pygame.Rect(x + 5, effect_y, w - 10, max(0, effect_h))

        if effect_h > 4:
            draw_rect_alpha(target, (248, 238, 210, 210), effect_rect, border_radius=2)
            pygame.draw.rect(target, (195, 180, 145), effect_rect, 1, border_radius=2)

        # Build description text
        desc_text = ""
        if hasattr(card, "passives") and card.passives:
            p_names = [p.name.replace("_", " ").title() for p in card.passives]
            desc_text += ", ".join(p_names) + "\n"
        if hasattr(card, "effects") and card.effects:
            for effect in card.effects:
                if hasattr(effect, "description"):
                    desc_text += effect.description + "\n"
        if not desc_text.strip() and hasattr(card, "flavor_text"):
            desc_text = card.flavor_text

        words    = desc_text.replace("\n", " \n ").split(" ")
        lines    = []
        cur_line = []
        for word in words:
            if word == "\n":
                lines.append(" ".join(cur_line))
                cur_line = []
                continue
            test = " ".join(cur_line + [word])
            if f.card.size(test)[0] < effect_rect.w - 6:
                cur_line.append(word)
            else:
                lines.append(" ".join(cur_line))
                cur_line = [word]
        lines.append(" ".join(cur_line))

        line_y = effect_rect.y + 3
        for line in lines[:6]:
            if line_y + 12 > effect_rect.bottom:
                break
            txt = f.card.render(line, True, (35, 28, 20))
            target.blit(txt, (effect_rect.x + 4, line_y))
            line_y += 12

        # ── 9. ATK / DEF PILL BADGES (UNIT only) ──────────────────────────
        if type_name == "UNIT":
            atk = getattr(card, "attack", getattr(card, "base_attack", 0))
            dfe = getattr(card, "defense", getattr(card, "base_defense", 0))

            badge_h = 14
            badge_y = y + h - 4 - badge_h

            # ATK badge — red pill, left side
            atk_label = f"ATK {atk}"
            atk_surf  = f.tiny.render(atk_label, True, (255, 255, 255))
            atk_w     = max(atk_surf.get_width() + 8, 28)
            atk_x     = x + 5
            draw_rect_alpha(target, (180, 30, 30, 220),  (atk_x, badge_y, atk_w, badge_h), border_radius=7)
            pygame.draw.rect(target, (220, 60, 60), (atk_x, badge_y, atk_w, badge_h), 1, border_radius=7)
            target.blit(atk_surf, (atk_x + (atk_w - atk_surf.get_width()) // 2,
                                    badge_y + (badge_h - atk_surf.get_height()) // 2))

            # DEF badge — blue pill, right side
            def_label = f"DEF {dfe}"
            def_surf  = f.tiny.render(def_label, True, (255, 255, 255))
            def_w     = max(def_surf.get_width() + 8, 28)
            def_x     = x + w - 5 - def_w
            draw_rect_alpha(target, (25, 60, 180, 220),  (def_x, badge_y, def_w, badge_h), border_radius=7)
            pygame.draw.rect(target, (60, 110, 220), (def_x, badge_y, def_w, badge_h), 1, border_radius=7)
            target.blit(def_surf, (def_x + (def_w - def_surf.get_width()) // 2,
                                    badge_y + (badge_h - def_surf.get_height()) // 2))

        # ── 10. RARITY GEM (always shown, 3-layer) ────────────────────────
        gem_bx  = x + w // 2
        gem_by  = y + h - 5
        gem_rad = 5
        pygame.draw.circle(target, (0, 0, 0),                             (gem_bx + 1, gem_by + 1), gem_rad + 1)
        pygame.draw.circle(target, r_col,                                 (gem_bx,     gem_by),     gem_rad)
        pygame.draw.circle(target, tuple(max(0, c - 40) for c in r_col), (gem_bx,     gem_by),     gem_rad, 1)
        pygame.draw.circle(target, tuple(min(255, c + 80) for c in r_col), (gem_bx - 2, gem_by - 2), gem_rad // 2)
        pygame.draw.circle(target, (255, 255, 255),                       (gem_bx - 2, gem_by - 2), 1)

        # ── 11. EPIC SPARKLE DOTS ─────────────────────────────────────────
        if rarity_name == "EPIC":
            t_sec = ticks / 1000.0
            for si in range(3):
                angle = t_sec * 1.4 + si * (2 * math.pi / 3)
                rad   = (w // 2) - 8
                sx_p  = x + w // 2 + int(math.cos(angle) * rad)
                sy_p  = y + h // 2 + int(math.sin(angle) * rad * 0.5)
                spark_a = int((math.sin(t_sec * 3 + si) + 1) * 0.5 * 180 + 60)
                s_surf  = pygame.Surface((4, 4), pygame.SRCALPHA)
                pygame.draw.circle(s_surf, (220, 140, 255, spark_a), (2, 2), 2)
                target.blit(s_surf, (sx_p - 2, sy_p - 2))

        # ── 12. HOVER AURA ────────────────────────────────────────────────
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
            self.screen.blit(coin_sprite, (24, 23))
            txt_x = 24 + coin_sprite.get_width() + 6
        else:
            pygame.draw.circle(self.screen, (0, 0, 0),       (39, 34), 10)
            pygame.draw.circle(self.screen, (200, 165, 0),   (38, 33), 10)
            pygame.draw.circle(self.screen, (255, 215, 0),   (38, 33), 10, 1)
            pygame.draw.circle(self.screen, (255, 240, 120), (36, 31),  4)
            txt_x = 54

        coin_txt = self.fonts.stat.render(str(coins), True, (255, 220, 60))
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
