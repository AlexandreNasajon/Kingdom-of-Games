import pygame
from collections import Counter
from core.constants import *
from core.renderer import draw_rect_alpha, draw_gradient_rect


class CollectionState:
    def __init__(self, game):
        self.game = game
        self.scroll = 0
        self.cursor = 0

    def update(self, inp):
        g = self.game
        if inp["cancel"] or inp["start"]:
            g.state = STATE_MENU
            pygame.time.wait(200)
            return

        dx, dy = inp["dx"], inp["dy"]
        if dx != 0 or dy != 0:
            cols = 5
            total = len(g.inventory)
            if total > 0:
                self.cursor += dx + dy * cols
                self.cursor = max(0, min(total - 1, self.cursor))
                row = self.cursor // cols
                visible_rows = 3
                if row < self.scroll:
                    self.scroll = row
                elif row >= self.scroll + visible_rows:
                    self.scroll = row - visible_rows + 1
                pygame.time.wait(150)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        # Deep fantasy gradient background
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (15, 10, 28), (8, 12, 24))

        # Header with warm-to-deep gradient
        header_rect = pygame.Rect(0, 0, SCREEN_WIDTH, 62)
        draw_gradient_rect(screen, header_rect, (38, 28, 58), (18, 12, 35))

        # Gold separator line beneath header
        sep_y = header_rect.bottom - 1
        pygame.draw.line(screen, (130, 105, 52), (0, sep_y), (SCREEN_WIDTH, sep_y), 2)

        # Decorative gem dots along the separator
        for gi in range(7):
            gx = int(SCREEN_WIDTH * (gi + 1) / 8)
            pygame.draw.circle(screen, (150, 120, 60), (gx, sep_y), 3)
            pygame.draw.circle(screen, (200, 175, 100), (gx - 1, sep_y - 1), 1)

        title = r.fonts.title.render("COLLECTION", True, (235, 218, 175))
        screen.blit(title, (30, 10))
        count_text = r.fonts.small.render(f"Total Cards: {len(g.inventory)}", True, COLOR_TEXT_DIM)
        screen.blit(count_text, (SCREEN_WIDTH - 200, 28))

        cols = 5
        rows = 3
        card_w, card_h = CARD_WIDTH, CARD_HEIGHT
        gap_x, gap_y = 20, 20
        start_index = self.scroll * cols
        grid_w = cols * card_w + (cols - 1) * gap_x
        start_x = (SCREEN_WIDTH - grid_w) // 2
        start_y = 100

        for i in range(cols * rows):
            idx = start_index + i
            if idx >= len(g.inventory):
                break
            card = g.inventory[idx]
            col = i % cols
            row = i // cols
            x = start_x + col * (card_w + gap_x)
            y = start_y + row * (card_h + gap_y)
            r.draw_card(card, x, y, card_w, card_h)
            if idx == self.cursor:
                r.draw_selection_aura(x, y, card_w, card_h)

        total_rows = (len(g.inventory) + cols - 1) // cols
        if total_rows > rows:
            scroll_info = f"Row {self.scroll + 1}/{max(1, total_rows - rows + 1)}"
            scroll_txt = r.fonts.small.render(scroll_info, True, COLOR_TEXT_DIM)
            screen.blit(scroll_txt, (SCREEN_WIDTH - 150, SCREEN_HEIGHT - 30))


class DeckSelectState:
    def __init__(self, game):
        self.game = game
        self.index = 0

    def update(self, inp):
        g = self.game
        if inp["cancel"]:
            g.state = STATE_MENU
            pygame.time.wait(200)
            return
        if inp["dy"] != 0:
            self.index += inp["dy"]
            max_idx = len(g.decks)
            if self.index < 0:
                self.index = max_idx
            if self.index > max_idx:
                self.index = 0
            pygame.time.wait(150)
        if inp["interact"]:
            if self.index == len(g.decks):
                from states.overworld_state import Deck
                g.decks.append(Deck(f"Deck {len(g.decks) + 1}"))
                g.active_deck_index = len(g.decks) - 1
                g.current_editing_deck = g.decks[-1]
                g.state = STATE_DECK_EDIT
            else:
                g.active_deck_index = self.index
                g.current_editing_deck = g.decks[self.index]
                g.state = STATE_DECK_EDIT
            pygame.time.wait(200)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        screen.fill(COLOR_BG)
        title = r.fonts.title.render("DECK SELECTION", True, COLOR_TEXT)
        screen.blit(title, (50, 30))

        start_y = 100
        for i, deck in enumerate(g.decks):
            color = COLOR_HIGHLIGHT if i == self.index else COLOR_TEXT
            if i == self.index:
                r.draw_selection_aura(70, start_y + i * 40 - 5, 400, 30)
            text = r.fonts.normal.render(f"{deck.name} ({deck.count} cards)", True, color)
            screen.blit(text, (80, start_y + i * 40))
            if i == g.active_deck_index:
                pygame.draw.circle(screen, (0, 255, 0), (60, start_y + i * 40 + 12), 5)

        color = COLOR_HIGHLIGHT if self.index == len(g.decks) else COLOR_TEXT
        text = r.fonts.normal.render("+ New Deck", True, color)
        screen.blit(text, (80, start_y + len(g.decks) * 40))

        help_text = r.fonts.small.render("Enter: Edit   Esc: Back", True, COLOR_TEXT_DIM)
        screen.blit(help_text, (50, SCREEN_HEIGHT - 40))


class DeckEditState:
    def __init__(self, game):
        self.game = game
        self.mode = "pool"
        self.pool_cursor = 0
        self.deck_cursor = 0
        self.pool_scroll = 0
        self.deck_scroll = 0

    def _get_pool(self):
        return sorted(list({c.name: c for c in self.game.inventory}.values()), key=lambda c: c.name)

    def _get_deck_cards(self):
        deck = self.game.current_editing_deck
        return sorted(deck.cards, key=lambda c: c.name) if deck else []

    def update(self, inp):
        g = self.game
        if inp["cancel"]:
            g.state = STATE_DECK_SELECT
            pygame.time.wait(200)
            return

        pool = self._get_pool()
        deck_cards = self._get_deck_cards()
        cols = 3
        p_rows = 2
        d_rows = 2

        if inp.get("tab_left"):
            self.mode = "pool"
            pygame.time.wait(120)
            return
        if inp.get("tab_right"):
            self.mode = "deck"
            pygame.time.wait(120)
            return

        if self.mode == "pool":
            total = len(pool)
            col = self.pool_cursor % cols
            if inp["dx"] > 0 and col == cols - 1:
                self.mode = "deck"
                pygame.time.wait(120)
                return
            if inp["dx"] != 0:
                self.pool_cursor += inp["dx"]
            if inp["dy"] != 0:
                self.pool_cursor += inp["dy"] * cols
            self.pool_cursor = max(0, min(max(0, total - 1), self.pool_cursor))
            row = self.pool_cursor // cols
            if row < self.pool_scroll:
                self.pool_scroll = row
            elif row >= self.pool_scroll + p_rows:
                self.pool_scroll = row - p_rows + 1
        else:
            total = len(deck_cards)
            col = self.deck_cursor % cols if total > 0 else 0
            if inp["dx"] < 0 and col == 0:
                self.mode = "pool"
                pygame.time.wait(120)
                return
            if inp["dx"] != 0:
                self.deck_cursor += inp["dx"]
            if inp["dy"] != 0:
                self.deck_cursor += inp["dy"] * cols
            self.deck_cursor = max(0, min(max(0, total - 1), self.deck_cursor))
            row = self.deck_cursor // cols
            if row < self.deck_scroll:
                self.deck_scroll = row
            elif row >= self.deck_scroll + d_rows:
                self.deck_scroll = row - d_rows + 1

        if (inp["dx"] != 0 or inp["dy"] != 0):
            pygame.time.wait(100)

        if inp["interact"]:
            if self.mode == "pool" and pool and self.pool_cursor < len(pool):
                card = pool[self.pool_cursor]
                in_deck = sum(1 for c in g.current_editing_deck.cards if c.name == card.name)
                total_owned = sum(1 for c in g.inventory if c.name == card.name)
                if in_deck < total_owned:
                    g.current_editing_deck.add_card(card)
            elif self.mode == "deck" and deck_cards and self.deck_cursor < len(deck_cards):
                g.current_editing_deck.remove_card(deck_cards[self.deck_cursor])
                new_len = len(g.current_editing_deck.cards)
                if self.deck_cursor >= new_len:
                    self.deck_cursor = max(0, new_len - 1)
            pygame.time.wait(150)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        deck = g.current_editing_deck

        screen.fill(COLOR_BG)

        deck_name = deck.name if deck else "Deck"
        title = r.fonts.title.render(f"EDITING: {deck_name}", True, COLOR_TEXT)
        screen.blit(title, (20, 8))
        cnt = r.fonts.small.render(f"Cards: {deck.count if deck else 0}", True, COLOR_TEXT_DIM)
        screen.blit(cnt, (SCREEN_WIDTH - 120, 16))

        pool = self._get_pool()
        deck_cards = self._get_deck_cards()
        deck_counts = Counter(c.name for c in deck.cards) if deck else Counter()
        pool_counts = Counter(c.name for c in g.inventory)

        margin = 8
        panel_w = (SCREEN_WIDTH - margin * 3) // 2
        top_y = 44
        panel_h = SCREEN_HEIGHT - top_y - 40

        left_rect = pygame.Rect(margin, top_y, panel_w, panel_h)
        right_rect = pygame.Rect(margin * 2 + panel_w, top_y, panel_w, panel_h)

        draw_rect_alpha(screen, (25, 35, 50, 120), left_rect, border_radius=6)
        draw_rect_alpha(screen, (50, 35, 25, 120), right_rect, border_radius=6)
        active_rect = left_rect if self.mode == "pool" else right_rect
        inactive_rect = right_rect if self.mode == "pool" else left_rect
        pygame.draw.rect(screen, COLOR_HIGHLIGHT, active_rect, 2, border_radius=6)
        pygame.draw.rect(screen, (60, 50, 40), inactive_rect, 1, border_radius=6)

        lbl_l = r.fonts.small.render("Collection [LB]", True, (100, 180, 255) if self.mode == "pool" else COLOR_TEXT_DIM)
        screen.blit(lbl_l, (left_rect.x + 6, left_rect.y + 2))
        lbl_r = r.fonts.small.render("Deck [RB]", True, (255, 140, 100) if self.mode == "deck" else COLOR_TEXT_DIM)
        screen.blit(lbl_r, (right_rect.x + 6, right_rect.y + 2))

        cols = 3
        cw, ch = 78, 100
        gap = 8
        card_area_y = top_y + 22

        self._draw_card_grid(screen, r, pool, self.pool_cursor if self.mode == "pool" else -1,
                             left_rect.x + 6, card_area_y, panel_w - 12, cols, cw, ch, gap,
                             self.pool_scroll, deck_counts, pool_counts)

        self._draw_card_grid(screen, r, deck_cards, self.deck_cursor if self.mode == "deck" else -1,
                             right_rect.x + 6, card_area_y, panel_w - 12, cols, cw, ch, gap,
                             self.deck_scroll, None, None)

        selected = None
        if self.mode == "pool" and pool and self.pool_cursor < len(pool):
            selected = pool[self.pool_cursor]
        elif self.mode == "deck" and deck_cards and self.deck_cursor < len(deck_cards):
            selected = deck_cards[self.deck_cursor]
        if selected:
            info_y = SCREEN_HEIGHT - 36
            info = f"{selected.name}  |  {selected.card_type.name}  |  Cost: {selected.cost}"
            if selected.card_type.name == "UNIT":
                info += f"  ATK:{selected.base_attack} DEF:{selected.base_defense}"
            surf = r.fonts.small.render(info, True, COLOR_TEXT)
            draw_rect_alpha(screen, (0, 0, 0, 180),
                            (4, info_y - 2, SCREEN_WIDTH - 8, 22), border_radius=4)
            screen.blit(surf, (10, info_y))

        hint = r.fonts.tiny.render("A: Add/Remove | B: Back | LB/RB: Switch", True, COLOR_TEXT_DIM)
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT - 16))

    def _draw_card_grid(self, screen, r, cards, cursor_idx, x0, y0, panel_w, cols, cw, ch, gap, scroll, deck_counts, pool_counts):
        vis_rows = 2
        start_idx = scroll * cols
        grid_w = cols * cw + (cols - 1) * gap
        offset_x = (panel_w - grid_w) // 2

        for row in range(vis_rows + 1):
            for col in range(cols):
                idx = start_idx + row * cols + col
                if idx >= len(cards):
                    continue
                card = cards[idx]
                cx = x0 + offset_x + col * (cw + gap)
                cy = y0 + row * (ch + gap)
                is_hover = (idx == cursor_idx)

                r.draw_card(card, cx, cy, w=cw, h=ch, hover=is_hover)

                if deck_counts is not None and pool_counts is not None:
                    in_d = deck_counts.get(card.name, 0)
                    total = pool_counts.get(card.name, 0)
                    badge = r.fonts.tiny.render(f"{in_d}/{total}", True, (255, 255, 255))
                    bw = badge.get_width() + 6
                    draw_rect_alpha(screen, (0, 0, 0, 180), (cx + cw - bw - 1, cy + 1, bw, 12), border_radius=3)
                    screen.blit(badge, (cx + cw - bw + 2, cy + 1))
