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
    shadow = pygame.Surface((r.width + 4, r.height + 4), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 60), (0, 0, r.width + 4, r.height + 4), border_radius=border_radius + 2)
    surface.blit(shadow, (r.x - 1, r.y + 1))
    draw_rect_alpha(surface, (20, 16, 12, 220), r, border_radius=border_radius)
    inner = r.inflate(-2, -2)
    draw_rect_alpha(surface, (40, 32, 24, 40), inner, border_radius=max(0, border_radius - 1))
    pygame.draw.rect(surface, (120, 100, 60), r, 2, border_radius=border_radius)
    highlight = pygame.Rect(r.x + 4, r.y + 2, r.width - 8, 1)
    draw_rect_alpha(surface, (255, 255, 255, 30), highlight)


class Fonts:
    def __init__(self):
        self.normal = pygame.font.SysFont("Segoe UI", 24)
        self.small = pygame.font.SysFont("Segoe UI", 16)
        self.card = pygame.font.SysFont("Segoe UI", 12)
        self.tiny = pygame.font.SysFont("Segoe UI", 10)
        self.stat = pygame.font.SysFont("Segoe UI", 16, bold=True)
        self.title = pygame.font.SysFont("Segoe UI", 32, bold=True)
        self.large_title = pygame.font.SysFont("Segoe UI", 48, bold=True)


RARITY_COLORS = {
    "COMMON": (180, 180, 180),
    "RARE": (60, 140, 255),
    "EPIC": (180, 60, 255),
}

RARITY_FRAME = {
    "COMMON": (140, 130, 120),
    "RARE": (40, 100, 200),
    "EPIC": (140, 40, 200),
}

TYPE_ART_COLORS = {
    "UNIT": (120, 60, 60),
    "SUPPORT": (60, 100, 120),
    "RELIC": (120, 100, 40),
    "SPELL": (60, 120, 100),
    "TRAP": (120, 60, 120),
}


class Renderer:
    def __init__(self, screen, fonts, asset_mgr):
        self.screen = screen
        self.fonts = fonts
        self.assets = asset_mgr

    def draw_selection_aura(self, x, y, w, h):
        glow_color = (255, 200, 60)
        t = pygame.time.get_ticks() / 400.0
        pulse = (math.sin(t) + 1) * 0.5

        alpha_outer = 20 + int(pulse * 25)
        draw_rect_alpha(self.screen, (*glow_color, alpha_outer), (x - 6, y - 6, w + 12, h + 12), border_radius=12)
        alpha_mid = 60 + int(pulse * 40)
        draw_rect_alpha(self.screen, (*glow_color, alpha_mid), (x - 3, y - 3, w + 6, h + 6), border_radius=10)
        pygame.draw.rect(self.screen, glow_color, (x - 1, y - 1, w + 2, h + 2), 2, border_radius=9)

    def draw_card(self, card, x, y, w=CARD_WIDTH, h=CARD_HEIGHT, hover=False, surface=None, show_rarity=False):
        target = surface if surface else self.screen
        f = self.fonts

        rarity_name = card.rarity.name if hasattr(card, "rarity") else "COMMON"
        frame_col = RARITY_FRAME.get(rarity_name, (140, 130, 120))
        frame_hi = tuple(min(255, c + 40) for c in frame_col)
        frame_lo = tuple(max(0, c - 30) for c in frame_col)

        shadow = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 80), (0, 0, w + 4, h + 4), border_radius=8)
        target.blit(shadow, (x - 1, y + 1))

        pygame.draw.rect(target, frame_lo, (x, y, w, h), border_radius=8)
        pygame.draw.rect(target, frame_col, (x + 1, y + 1, w - 2, h - 2), border_radius=7)
        pygame.draw.rect(target, frame_hi, (x + 2, y + 2, w - 4, h - 4), border_radius=6)
        pygame.draw.rect(target, (30, 28, 24), (x + 4, y + 4, w - 8, h - 8), border_radius=5)

        header_rect = pygame.Rect(x + 6, y + 6, w - 12, 20)
        draw_gradient_rect(target, header_rect, (55, 50, 45), (40, 36, 32))

        cx, cy = x + 16, y + 16
        radius = 11
        pygame.draw.circle(target, (0, 0, 0), (cx + 1, cy + 1), radius + 1)
        pygame.draw.circle(target, (30, 100, 200), (cx, cy), radius)
        pygame.draw.circle(target, (80, 160, 255), (cx - 2, cy - 2), radius // 2)
        cost_surf = f.stat.render(str(card.cost), True, (255, 255, 255))
        target.blit(cost_surf, (cx - cost_surf.get_width() // 2, cy - cost_surf.get_height() // 2))

        name = card.name
        max_w = w - 36
        name_surf = f.card.render(name, True, (255, 255, 255))
        if name_surf.get_width() > max_w:
            while len(name) > 3 and f.card.size(name + "..")[0] > max_w:
                name = name[:-1]
            name += ".."
            name_surf = f.card.render(name, True, (255, 255, 255))
        name_shadow = f.card.render(name, True, (0, 0, 0))
        text_x = x + 30
        target.blit(name_shadow, (text_x + 1, y + 11))
        target.blit(name_surf, (text_x, y + 10))

        art_y = y + 30
        art_h = h // 2 - 8
        art_rect = pygame.Rect(x + 8, art_y, w - 16, art_h)

        pygame.draw.rect(target, (0, 0, 0), (art_rect.x - 1, art_rect.y - 1, art_rect.w + 2, art_rect.h + 2))

        if card.name in self.assets.card_assets:
            img = self.assets.card_assets[card.name]
            scale = art_rect.width / img.get_width()
            new_h = int(img.get_height() * scale)
            img = pygame.transform.scale(img, (art_rect.width, new_h))
            crop_y = max(0, (new_h - art_h) // 2)
            target.set_clip(art_rect)
            target.blit(img, (art_rect.x, art_rect.y - crop_y))
            target.set_clip(None)
        else:
            type_name = card.card_type.name if hasattr(card, "card_type") else ""
            art_col = TYPE_ART_COLORS.get(type_name, (80, 80, 80))
            draw_gradient_rect(target, art_rect, art_col, tuple(max(0, c - 30) for c in art_col))
            icon_txt = f.small.render(type_name[:1], True, (255, 255, 255, 60))
            target.blit(icon_txt, (art_rect.centerx - icon_txt.get_width() // 2,
                                   art_rect.centery - icon_txt.get_height() // 2))

        type_y = art_y + art_h + 2
        type_h = 14
        type_rect = pygame.Rect(x + 8, type_y, w - 16, type_h)
        draw_gradient_rect(target, type_rect, (160, 150, 130), (140, 130, 110))

        type_str = f"[{card.card_type.name}]"
        if hasattr(card, "subtype") and card.subtype:
            type_str += f" / {card.subtype.name}"
        type_surf = f.tiny.render(type_str, True, (40, 36, 30))
        target.blit(type_surf, (x + w - 13 - type_surf.get_width(), type_y + 1))

        effect_y = type_y + type_h + 3
        effect_h = (y + h - 8) - effect_y
        effect_rect = pygame.Rect(x + 10, effect_y, w - 20, max(0, effect_h))
        if effect_h > 0:
            draw_rect_alpha(target, (240, 235, 220, 200), effect_rect, border_radius=2)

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

        words = desc_text.replace("\n", " \n ").split(' ')
        lines = []
        current_line = []
        for word in words:
            if word == "\n":
                lines.append(' '.join(current_line))
                current_line = []
                continue
            test_line = ' '.join(current_line + [word])
            if f.card.size(test_line)[0] < effect_rect.w - 4:
                current_line.append(word)
            else:
                lines.append(' '.join(current_line))
                current_line = [word]
        lines.append(' '.join(current_line))

        line_y = effect_rect.y + 3
        for line in lines[:6]:
            txt = f.card.render(line, True, (30, 28, 24))
            target.blit(txt, (effect_rect.x + 3, line_y))
            line_y += 12

        if card.card_type.name == "UNIT":
            atk = card.attack if hasattr(card, "attack") else getattr(card, "base_attack", 0)
            dfe = card.defense if hasattr(card, "defense") else getattr(card, "base_defense", 0)

            atk_x, atk_y = x + 14, y + h - 16
            pts = [(atk_x, atk_y - 10), (atk_x + 10, atk_y), (atk_x, atk_y + 10), (atk_x - 10, atk_y)]
            pygame.draw.polygon(target, (0, 0, 0), [(p[0] + 1, p[1] + 1) for p in pts])
            pygame.draw.polygon(target, (200, 50, 50), pts)
            atk_surf = f.stat.render(str(atk), True, (255, 255, 255))
            target.blit(atk_surf, (atk_x - atk_surf.get_width() // 2, atk_y - atk_surf.get_height() // 2))

            def_x, def_y = x + w - 14, y + h - 16
            pts = [(def_x - 8, def_y - 10), (def_x + 8, def_y - 10),
                   (def_x + 8, def_y), (def_x, def_y + 10), (def_x - 8, def_y)]
            pygame.draw.polygon(target, (0, 0, 0), [(p[0] + 1, p[1] + 1) for p in pts])
            pygame.draw.polygon(target, (50, 80, 200), pts)
            def_surf = f.stat.render(str(dfe), True, (255, 255, 255))
            target.blit(def_surf, (def_x - def_surf.get_width() // 2, def_y - def_surf.get_height() // 2))

        if show_rarity:
            r_col = RARITY_COLORS.get(rarity_name, (180, 180, 180))
            gem_y = y + h - 6
            gem_x = x + w // 2
            pygame.draw.circle(target, (0, 0, 0), (gem_x + 1, gem_y + 1), 4)
            pygame.draw.circle(target, r_col, (gem_x, gem_y), 4)
            pygame.draw.circle(target, tuple(min(255, c + 60) for c in r_col), (gem_x - 1, gem_y - 1), 2)

        if hover:
            self.draw_selection_aura(x, y, w, h)

    def draw_hud(self, coins):
        panel_w = 120
        panel_rect = pygame.Rect(16, 16, panel_w, 36)
        draw_panel(self.screen, panel_rect, border_radius=18)

        coin_sprite = self.assets.get("coin")
        if coin_sprite:
            self.screen.blit(coin_sprite, (26, 22))
            txt_x = 26 + coin_sprite.get_width() + 6
        else:
            pygame.draw.circle(self.screen, (255, 215, 0), (38, 34), 9)
            pygame.draw.circle(self.screen, (218, 180, 0), (38, 34), 9, 1)
            pygame.draw.circle(self.screen, (255, 240, 120), (36, 32), 4)
            txt_x = 52

        coin_txt = self.fonts.stat.render(str(coins), True, (255, 215, 0))
        shadow = self.fonts.stat.render(str(coins), True, (0, 0, 0))
        self.screen.blit(shadow, (txt_x + 1, 25))
        self.screen.blit(coin_txt, (txt_x, 24))

        hint = self.fonts.tiny.render("Space: Menu", True, COLOR_TEXT_DIM)
        draw_rect_alpha(self.screen, (0, 0, 0, 80), (16, SCREEN_HEIGHT - 26, hint.get_width() + 10, 18), border_radius=4)
        self.screen.blit(hint, (21, SCREEN_HEIGHT - 24))

    def draw_dialogue_box(self, lines):
        box_w = SCREEN_WIDTH - 80
        box_h = 140
        box_x = (SCREEN_WIDTH - box_w) // 2
        box_y = SCREEN_HEIGHT - box_h - 30
        rect = pygame.Rect(box_x, box_y, box_w, box_h)

        draw_panel(self.screen, rect, border_radius=10)

        corner_size = 8
        corners = [
            (rect.x + 6, rect.y + 6),
            (rect.right - 6 - corner_size, rect.y + 6),
            (rect.x + 6, rect.bottom - 6 - corner_size),
            (rect.right - 6 - corner_size, rect.bottom - 6 - corner_size),
        ]
        for cx, cy in corners:
            draw_rect_alpha(self.screen, (120, 100, 60, 80), (cx, cy, corner_size, corner_size))

        y = rect.y + 20
        for line in lines:
            text = self.fonts.normal.render(line, True, COLOR_TEXT)
            text_shadow = self.fonts.normal.render(line, True, (0, 0, 0))
            self.screen.blit(text_shadow, (rect.x + 26, y + 1))
            self.screen.blit(text, (rect.x + 25, y))
            y += 32

        t = pygame.time.get_ticks() / 500.0
        bob = math.sin(t) * 2
        arrow_x = rect.right - 30
        arrow_y = rect.bottom - 20 + int(bob)
        pygame.draw.polygon(self.screen, COLOR_TEXT_DIM,
                            [(arrow_x, arrow_y), (arrow_x + 8, arrow_y), (arrow_x + 4, arrow_y + 5)])
