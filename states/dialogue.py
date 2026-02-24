import pygame
import math
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel


CHARS_PER_LINE = 48
MAX_LINES_PER_PAGE = 3


def _paginate(raw_lines, font, max_width):
    pages = []
    current_page = []
    for raw in raw_lines:
        words = raw.split()
        line = ""
        for word in words:
            test = (line + " " + word).strip()
            if font.size(test)[0] > max_width:
                current_page.append(line)
                if len(current_page) >= MAX_LINES_PER_PAGE:
                    pages.append(current_page)
                    current_page = []
                line = word
            else:
                line = test
        if line:
            current_page.append(line)
        if len(current_page) >= MAX_LINES_PER_PAGE:
            pages.append(current_page)
            current_page = []
    if current_page:
        pages.append(current_page)
    if not pages:
        pages.append(["..."])
    return pages


class DialogueState:
    def __init__(self, game):
        self.game = game
        self.page_index = 0
        self.pages = []
        self._anim_timer = 0

    def _build_pages(self):
        g = self.game
        font = g.renderer.fonts.normal
        box_w = SCREEN_WIDTH - 120
        max_text_w = box_w - 60
        self.pages = _paginate(g.dialogue_lines, font, max_text_w)
        self.page_index = 0

    def update(self, inp):
        g = self.game
        self._anim_timer += 1

        if not self.pages:
            self._build_pages()

        if inp["interact"]:
            if self.page_index < len(self.pages) - 1:
                self.page_index += 1
                pygame.time.wait(120)
            else:
                self._finish(run_callback=True)

        elif inp["cancel"]:
            self._finish(run_callback=False)

    def _finish(self, run_callback):
        g = self.game
        self.pages = []
        self.page_index = 0
        g.state = STATE_OVERWORLD
        if run_callback and g.dialogue_callback:
            g.dialogue_callback()
            g.dialogue_callback = None
        elif not run_callback:
            g.dialogue_callback = None

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        g.states["overworld"].draw()

        if not self.pages:
            self._build_pages()

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 60))
        screen.blit(overlay, (0, 0))

        box_w = SCREEN_WIDTH - 80
        box_h = 140
        box_x = (SCREEN_WIDTH - box_w) // 2
        box_y = SCREEN_HEIGHT - box_h - 30
        rect = pygame.Rect(box_x, box_y, box_w, box_h)

        shadow = pygame.Surface((box_w + 8, box_h + 8), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 80), (0, 0, box_w + 8, box_h + 8), border_radius=12)
        screen.blit(shadow, (box_x - 3, box_y + 1))

        bg = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        for y_off in range(box_h):
            t = y_off / max(box_h - 1, 1)
            c = (
                int(30 + t * 15),
                int(22 + t * 10),
                int(16 + t * 8),
                220,
            )
            pygame.draw.line(bg, c, (0, y_off), (box_w, y_off))
        mask = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, box_w, box_h), border_radius=10)
        bg.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        screen.blit(bg, (box_x, box_y))

        border_col = (160, 130, 70)
        pygame.draw.rect(screen, border_col, rect, 2, border_radius=10)

        inner_border = rect.inflate(-6, -6)
        pygame.draw.rect(screen, (120, 100, 55, 60), inner_border, 1, border_radius=8)

        corner_size = 10
        corners = [
            (rect.x + 5, rect.y + 5),
            (rect.right - 5 - corner_size, rect.y + 5),
            (rect.x + 5, rect.bottom - 5 - corner_size),
            (rect.right - 5 - corner_size, rect.bottom - 5 - corner_size),
        ]
        for cx, cy in corners:
            draw_rect_alpha(screen, (180, 150, 80, 100), (cx, cy, corner_size, corner_size))
            pygame.draw.rect(screen, (200, 170, 90), (cx + 2, cy + 2, corner_size - 4, corner_size - 4), 1)

        for i in range(3):
            dx = 30 + i * (box_w - 60) // 2
            draw_rect_alpha(screen, (160, 130, 70, 40), (box_x + dx, rect.y + 2, 20, 2))
            draw_rect_alpha(screen, (160, 130, 70, 40), (box_x + dx, rect.bottom - 4, 20, 2))

        page = self.pages[self.page_index] if self.page_index < len(self.pages) else ["..."]
        text_x = rect.x + 28
        text_y = rect.y + 22
        for line in page:
            shadow_surf = r.fonts.normal.render(line, True, (0, 0, 0))
            screen.blit(shadow_surf, (text_x + 1, text_y + 1))
            text_surf = r.fonts.normal.render(line, True, (230, 215, 180))
            screen.blit(text_surf, (text_x, text_y))
            text_y += 30

        total = len(self.pages)
        is_last = self.page_index >= total - 1

        t = pygame.time.get_ticks() / 500.0
        bob = math.sin(t) * 3

        if is_last:
            hint = r.fonts.small.render("[A] Continue   [B] Close", True, (180, 160, 110))
        else:
            hint = r.fonts.small.render(f"[A] Next ({self.page_index + 1}/{total})   [B] Skip", True, (180, 160, 110))
        screen.blit(hint, (rect.right - hint.get_width() - 20, rect.bottom - 22))

        arrow_x = rect.right - 24
        arrow_y = rect.bottom - 36 + int(bob)
        if not is_last:
            pygame.draw.polygon(screen, (200, 170, 90),
                                [(arrow_x, arrow_y), (arrow_x + 8, arrow_y), (arrow_x + 4, arrow_y + 5)])
