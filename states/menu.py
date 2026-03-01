import pygame
import math
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect


class MenuState:
    def __init__(self, game):
        self.game = game
        self.index = 0
        self.anim_timer = 0

    def update(self, inp):
        g = self.game
        self.anim_timer += UI_SPEED_MULTIPLIER
        if inp["cancel"] or inp["start"]:
            g.state = STATE_OVERWORLD
            pygame.time.wait(200)
            return
        if inp["dy"] != 0:
            self.index += inp["dy"]
            if self.index < 0:
                self.index = 4
            if self.index > 4:
                self.index = 0
            pygame.time.wait(120)
        if inp["interact"]:
            if self.index == 0:
                g.state = STATE_COLLECTION
            elif self.index == 1:
                g.state = STATE_DECK_SELECT
            elif self.index == 2:
                from systems.save_system import save_game
                save_game(g)
                g.dialogue_callback = None
                g.dialogue_lines = ["Game Saved!"]
                g.state = STATE_DIALOGUE
            elif self.index == 3:
                g.settings_return_state = STATE_MENU
                g.state = STATE_SETTINGS
            elif self.index == 4:
                g.state = STATE_TITLE
            pygame.time.wait(200)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        g.states["overworld"].draw()

        # Sand-tinted dim veil with warm desert haze
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((18, 12, 4, 175))
        screen.blit(overlay, (0, 0))

        # Panel: wider, taller, warm desert tones
        width, height = 300, 392
        x = (SCREEN_WIDTH - width) // 2
        y = (SCREEN_HEIGHT - height) // 2
        rect = pygame.Rect(x, y, width, height)

        # Drop shadow
        shadow = pygame.Surface((width + 10, height + 10), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 100), (0, 0, width + 10, height + 10), border_radius=14)
        screen.blit(shadow, (x - 2, y + 4))

        # Panel body — desert sand gradient
        draw_gradient_rect(screen, rect, (55, 38, 18), (28, 18, 8))
        pygame.draw.rect(screen, (190, 155, 70), rect, 2, border_radius=12)
        # Inner highlight edge
        inner = rect.inflate(-4, -4)
        draw_rect_alpha(screen, (255, 220, 130, 18), inner, border_radius=10)

        # Header section
        header_rect = pygame.Rect(x + 8, y + 8, width - 16, 38)
        draw_gradient_rect(screen, header_rect, (80, 55, 22), (50, 34, 14))
        pygame.draw.rect(screen, (200, 165, 75), header_rect, 1, border_radius=8)
        title = r.fonts.title.render("MENU", True, (245, 220, 145))
        title_shadow = r.fonts.title.render("MENU", True, (0, 0, 0))
        tx = x + width // 2 - title.get_width() // 2
        screen.blit(title_shadow, (tx + 1, y + 13))
        screen.blit(title, (tx, y + 12))

        # Separator after header
        pygame.draw.line(screen, (180, 148, 65), (x + 14, y + 48), (x + width - 14, y + 48), 1)

        options = ["Collection", "Decks", "Save", "Settings", "Exit"]
        subtitles = ["Browse your cards", "Edit battle decks", "Save progress", "QoL and roadmap", "Return to title"]
        icons = ["◆", "⚔", "✦", "☼", "✕"]
        start_y = y + 58

        t = self.anim_timer / 60.0
        for i, option in enumerate(options):
            oy = start_y + i * 60
            is_sel = (i == self.index)
            btn_rect = pygame.Rect(x + 14, oy, width - 28, 46)

            if is_sel:
                pulse = (math.sin(t * 2.5) + 1) * 0.5
                glow_a = int(18 + pulse * 22)
                draw_rect_alpha(screen, (255, 200, 60, glow_a),
                                (btn_rect.x - 3, btn_rect.y - 3, btn_rect.w + 6, btn_rect.h + 6),
                                border_radius=10)
                draw_gradient_rect(screen, btn_rect, (68, 52, 28), (48, 35, 16))
                pygame.draw.rect(screen, (210, 175, 80), btn_rect, 1, border_radius=8)
            else:
                draw_rect_alpha(screen, (35, 26, 12, 130), btn_rect, border_radius=8)
                pygame.draw.rect(screen, (85, 68, 38), btn_rect, 1, border_radius=8)

            # Selection arrow
            if is_sel:
                ax = btn_rect.x + 7
                ay = btn_rect.centery
                pygame.draw.polygon(screen, (220, 185, 80),
                                    [(ax, ay - 5), (ax + 6, ay), (ax, ay + 5)])

            # Icon circle
            icon_r = 14
            icon_x = btn_rect.x + 28
            icon_y = btn_rect.centery
            ic_border = (200, 170, 80) if is_sel else (100, 82, 45)
            ic_fill   = (65, 48, 22) if is_sel else (40, 30, 14)
            pygame.draw.circle(screen, ic_fill,   (icon_x, icon_y), icon_r)
            pygame.draw.circle(screen, ic_border, (icon_x, icon_y), icon_r, 1)
            icon_txt = r.fonts.tiny.render(icons[i], True, ic_border)
            screen.blit(icon_txt, (icon_x - icon_txt.get_width() // 2, icon_y - icon_txt.get_height() // 2))

            # Vertical separator
            pygame.draw.line(screen, ic_border,
                             (icon_x + icon_r + 6, oy + 8), (icon_x + icon_r + 6, oy + 38), 1)

            # Label + subtitle
            label_col = (255, 225, 130) if is_sel else (185, 170, 145)
            text = r.fonts.normal.render(option, True, label_col)
            screen.blit(text, (icon_x + icon_r + 14, oy + 6))
            sub_col = (175, 150, 100) if is_sel else (120, 108, 85)
            sub = r.fonts.tiny.render(subtitles[i], True, sub_col)
            screen.blit(sub, (icon_x + icon_r + 14, oy + 26))

        # Footer
        pygame.draw.line(screen, (140, 110, 50),
                         (x + 14, y + height - 26), (x + width - 14, y + height - 26), 1)
        hint = r.fonts.tiny.render("[Esc] Close", True, (140, 120, 80))
        screen.blit(hint, (x + width // 2 - hint.get_width() // 2, y + height - 20))
