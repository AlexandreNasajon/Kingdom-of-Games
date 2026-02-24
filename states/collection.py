import pygame
from collections import Counter
from core.constants import *
from core.renderer import draw_rect_alpha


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

        screen.fill(COLOR_BG)

        header_rect = pygame.Rect(0, 0, SCREEN_WIDTH, 60)
        draw_rect_alpha(screen, COLOR_UI_PANEL, header_rect)
        title = r.fonts.title.render("COLLECTION", True, COLOR_TEXT)
        screen.blit(title, (30, 10))
        count_text = r.fonts.small.render(f"Total Cards: {len(g.inventory)}", True, COLOR_TEXT_DIM)
        screen.blit(count_text, (SCREEN_WIDTH - 200, 25))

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
        self.list_cursor = 0

    def update(self, inp):
        g = self.game
        if inp["cancel"]:
            g.state = STATE_DECK_SELECT
            pygame.time.wait(200)
            return

        unique_pool = sorted(list({c.name: c for c in g.inventory}.values()), key=lambda c: c.name)
        deck_cards = sorted(g.current_editing_deck.cards, key=lambda c: c.name) if g.current_editing_deck else []

        if inp["dx"] != 0:
            self.mode = "deck" if self.mode == "pool" and inp["dx"] > 0 else ("pool" if inp["dx"] < 0 else self.mode)
            pygame.time.wait(150)

        if inp["dy"] != 0:
            if self.mode == "pool":
                self.pool_cursor = max(0, min(len(unique_pool) - 1, self.pool_cursor + inp["dy"]))
            else:
                self.list_cursor = max(0, min(len(deck_cards) - 1, self.list_cursor + inp["dy"]))
            pygame.time.wait(100)

        if inp["interact"]:
            if self.mode == "pool" and unique_pool and self.pool_cursor < len(unique_pool):
                card = unique_pool[self.pool_cursor]
                in_deck = sum(1 for c in g.current_editing_deck.cards if c.name == card.name)
                total_owned = sum(1 for c in g.inventory if c.name == card.name)
                if in_deck < total_owned:
                    g.current_editing_deck.add_card(card)
            elif self.mode == "deck" and deck_cards and self.list_cursor < len(deck_cards):
                g.current_editing_deck.remove_card(deck_cards[self.list_cursor])
                new_len = len(g.current_editing_deck.cards)
                if self.list_cursor >= new_len:
                    self.list_cursor = max(0, new_len - 1)
            pygame.time.wait(200)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        screen.fill(COLOR_BG)

        deck = g.current_editing_deck
        deck_name = deck.name if deck else "Deck"
        title = r.fonts.title.render(f"EDITING: {deck_name}", True, COLOR_TEXT)
        screen.blit(title, (30, 20))
        count_text = r.fonts.small.render(f"Cards: {deck.count if deck else 0}", True, COLOR_TEXT_DIM)
        screen.blit(count_text, (SCREEN_WIDTH - 150, 30))

        margin = 20
        list_start_y = 220
        panel_width = (SCREEN_WIDTH - margin * 3) // 2
        panel_height = SCREEN_HEIGHT - list_start_y - 20

        left_panel = pygame.Rect(margin, list_start_y, panel_width, panel_height)
        right_panel = pygame.Rect(margin * 2 + panel_width, list_start_y, panel_width, panel_height)
        draw_rect_alpha(screen, (30, 41, 59, 100), left_panel)
        draw_rect_alpha(screen, (30, 41, 59, 100), right_panel)
        active_panel = left_panel if self.mode == "pool" else right_panel
        pygame.draw.rect(screen, COLOR_HIGHLIGHT, active_panel, 2)
        inactive_panel = right_panel if self.mode == "pool" else left_panel
        pygame.draw.rect(screen, COLOR_UI_BORDER, inactive_panel, 2)

        screen.blit(r.fonts.normal.render("Collection", True, COLOR_TEXT), (left_panel.x + 10, left_panel.y - 30))
        screen.blit(r.fonts.normal.render("Deck", True, COLOR_TEXT), (right_panel.x + 10, right_panel.y - 30))

        pool_counts = Counter(c.name for c in g.inventory)
        deck_counts = Counter(c.name for c in deck.cards) if deck else Counter()
        unique_pool = sorted(list({c.name: c for c in g.inventory}.values()), key=lambda c: c.name)
        if self.pool_cursor >= len(unique_pool):
            self.pool_cursor = max(0, len(unique_pool) - 1)

        visible = 10
        item_h = 30
        start_idx = max(0, self.pool_cursor - 4)
        for i in range(visible):
            idx = start_idx + i
            if idx >= len(unique_pool):
                break
            card = unique_pool[idx]
            y = left_panel.y + 10 + i * item_h
            color = COLOR_HIGHLIGHT if idx == self.pool_cursor and self.mode == "pool" else COLOR_TEXT
            if idx == self.pool_cursor and self.mode == "pool":
                r.draw_selection_aura(left_panel.x + 10, y, left_panel.width - 20, 24)
            screen.blit(r.fonts.small.render(card.name, True, color), (left_panel.x + 10, y))
            ct = f"{deck_counts[card.name]}/{pool_counts[card.name]}"
            screen.blit(r.fonts.small.render(ct, True, COLOR_TEXT_DIM), (left_panel.right - 50, y))

        deck_cards = sorted(deck.cards, key=lambda c: c.name) if deck else []
        if self.list_cursor >= len(deck_cards):
            self.list_cursor = max(0, len(deck_cards) - 1)
        start_idx_d = max(0, self.list_cursor - 4)
        for i in range(visible):
            idx = start_idx_d + i
            if idx >= len(deck_cards):
                break
            card = deck_cards[idx]
            y = right_panel.y + 10 + i * item_h
            color = COLOR_HIGHLIGHT if idx == self.list_cursor and self.mode == "deck" else COLOR_TEXT
            if idx == self.list_cursor and self.mode == "deck":
                r.draw_selection_aura(right_panel.x + 10, y, right_panel.width - 20, 24)
            screen.blit(r.fonts.small.render(card.name, True, color), (right_panel.x + 10, y))
            screen.blit(r.fonts.small.render(str(card.cost), True, COLOR_TEXT_DIM), (right_panel.right - 30, y))

        selected_card = None
        if self.mode == "pool" and unique_pool:
            selected_card = unique_pool[self.pool_cursor] if self.pool_cursor < len(unique_pool) else None
        elif self.mode == "deck" and deck_cards:
            selected_card = deck_cards[self.list_cursor] if self.list_cursor < len(deck_cards) else None
        if selected_card:
            cw, ch = CARD_WIDTH, CARD_HEIGHT
            px = SCREEN_WIDTH // 2 - cw // 2
            py = 50
            r.draw_card(selected_card, px, py, cw, ch)
            info_x = px + cw + 20
            info_y = py
            screen.blit(r.fonts.normal.render(selected_card.name, True, COLOR_TEXT), (info_x, info_y))
            info_y += 30
            screen.blit(r.fonts.small.render(f"Type: {selected_card.card_type.name} - {selected_card.subtype.name}", True, COLOR_TEXT_DIM), (info_x, info_y))
            info_y += 20
            screen.blit(r.fonts.small.render(f"Cost: {selected_card.cost}", True, COLOR_TEXT), (info_x, info_y))
            info_y += 20
            if selected_card.flavor_text:
                words = selected_card.flavor_text.split()
                line = ""
                for word in words:
                    if len(line + word) > 30:
                        screen.blit(r.fonts.small.render(line, True, COLOR_TEXT_DIM), (info_x, info_y))
                        info_y += 15
                        line = word + " "
                    else:
                        line += word + " "
                screen.blit(r.fonts.small.render(line, True, COLOR_TEXT_DIM), (info_x, info_y))
