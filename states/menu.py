import pygame
import math
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel


class MenuState:
    def __init__(self, game):
        self.game = game
        self.index = 0
        self.anim_timer = 0

    def update(self, inp):
        g = self.game
        self.anim_timer += 1
        if inp["cancel"] or inp["start"]:
            g.state = STATE_OVERWORLD
            pygame.time.wait(200)
            return
        if inp["dy"] != 0:
            self.index += inp["dy"]
            if self.index < 0:
                self.index = 3
            if self.index > 3:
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
                g.state = STATE_TITLE
            pygame.time.wait(200)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        g.states["overworld"].draw()

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        screen.blit(overlay, (0, 0))

        width, height = 240, 280
        x = (SCREEN_WIDTH - width) // 2
        y = (SCREEN_HEIGHT - height) // 2
        rect = pygame.Rect(x, y, width, height)
        draw_panel(screen, rect, border_radius=10)

        header_rect = pygame.Rect(x + 6, y + 6, width - 12, 30)
        draw_rect_alpha(screen, (40, 32, 24, 120), header_rect, border_radius=6)
        title = r.fonts.stat.render("MENU", True, (218, 190, 120))
        screen.blit(title, (x + width // 2 - title.get_width() // 2, y + 11))

        options = ["Collection", "Decks", "Save", "Exit"]
        icons = ["C", "D", "S", "X"]
        start_y = y + 50

        t = self.anim_timer / 60.0
        for i, option in enumerate(options):
            oy = start_y + i * 52
            is_sel = (i == self.index)

            btn_rect = pygame.Rect(x + 16, oy, width - 32, 40)

            if is_sel:
                pulse = (math.sin(t * 2.5) + 1) * 0.5
                glow_a = int(15 + pulse * 15)
                draw_rect_alpha(screen, (255, 200, 60, glow_a),
                                (btn_rect.x - 3, btn_rect.y - 3, btn_rect.w + 6, btn_rect.h + 6),
                                border_radius=10)
                draw_rect_alpha(screen, (50, 40, 30, 200), btn_rect, border_radius=8)
                pygame.draw.rect(screen, (200, 170, 80), btn_rect, 1, border_radius=8)
            else:
                draw_rect_alpha(screen, (35, 28, 22, 140), btn_rect, border_radius=8)
                pygame.draw.rect(screen, (70, 60, 45), btn_rect, 1, border_radius=8)

            icon_r = 12
            icon_x = btn_rect.x + 18
            icon_y = btn_rect.centery
            ic = (200, 170, 80) if is_sel else (100, 90, 70)
            pygame.draw.circle(screen, ic, (icon_x, icon_y), icon_r)
            pygame.draw.circle(screen, (0, 0, 0), (icon_x, icon_y), icon_r, 1)
            icon_txt = r.fonts.tiny.render(icons[i], True, (0, 0, 0))
            screen.blit(icon_txt, (icon_x - icon_txt.get_width() // 2, icon_y - icon_txt.get_height() // 2))

            color = (255, 220, 120) if is_sel else (180, 170, 150)
            text = r.fonts.normal.render(option, True, color)
            screen.blit(text, (icon_x + 22, oy + 8))

            if is_sel:
                ax = btn_rect.x + 6
                ay = btn_rect.centery
                pygame.draw.polygon(screen, (200, 170, 80),
                                    [(ax, ay - 4), (ax + 5, ay), (ax, ay + 4)])

        hint = r.fonts.tiny.render("Esc: Close", True, (100, 90, 70))
        screen.blit(hint, (x + width // 2 - hint.get_width() // 2, y + height - 20))
