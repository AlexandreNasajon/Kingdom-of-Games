import pygame
import math
from collections import Counter
from core.constants import *
from core.renderer import draw_rect_alpha, draw_gradient_rect
from cards import Rarity

_RARITY_ORDER = {Rarity.EPIC: 0, Rarity.RARE: 1, Rarity.COMMON: 2}

def _card_sort_key(c):
    return (_RARITY_ORDER.get(c.rarity, 9), c.cost, c.name)


class CollectionState:
    def __init__(self, game):
        self.game = game
        self.scroll = 0
        self.cursor = 0
        self.zoom_mode = False
        self._anim_timer = 0

    def update(self, inp):
        g = self.game
        self._anim_timer += UI_SPEED_MULTIPLIER

        # Zoom mode: browse left/right, close with B
        if self.zoom_mode:
            if inp["cancel"]:
                self.zoom_mode = False
                pygame.time.wait(150)
            elif inp["dx"] != 0 and g.inventory:
                self.cursor = (self.cursor + inp["dx"]) % len(g.inventory)
                # Keep scroll in sync with cursor
                cols = 5
                row = self.cursor // cols
                visible_rows = 3
                if row < self.scroll:
                    self.scroll = row
                elif row >= self.scroll + visible_rows:
                    self.scroll = row - visible_rows + 1
                pygame.time.wait(150)
            return

        if inp["cancel"] or inp["start"]:
            g.state = STATE_MENU
            pygame.time.wait(200)
            return

        if inp["interact"] and g.inventory:
            self.zoom_mode = True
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

    def _draw_desert_bg(self, screen):
        """Rich desert-sand background with subtle dune-wave texture."""
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT),
                           (52, 38, 18), (22, 15, 6))
        t = self._anim_timer / 120.0
        for i in range(5):
            wave_y = int(SCREEN_HEIGHT * 0.55 + i * 22 + math.sin(t * 0.4 + i * 1.1) * 5)
            alpha = 12 - i * 2
            s = pygame.Surface((SCREEN_WIDTH, 18), pygame.SRCALPHA)
            s.fill((180, 140, 70, alpha))
            screen.blit(s, (0, wave_y))

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        t = self._anim_timer / 60.0

        self._draw_desert_bg(screen)

        # ── Header bar ─────────────────────────────────────────────
        header_h = 66
        draw_gradient_rect(screen, pygame.Rect(0, 0, SCREEN_WIDTH, header_h),
                           (68, 48, 22), (40, 28, 10))
        pygame.draw.line(screen, (180, 145, 70), (0, header_h - 1), (SCREEN_WIDTH, header_h - 1), 2)
        # Animated dune-dot separator
        for gi in range(11):
            gx = int(SCREEN_WIDTH * (gi + 0.5) / 11)
            pulse = (math.sin(t * 0.9 + gi * 0.6) + 1) * 0.5
            gc = int(140 + pulse * 60)
            pygame.draw.circle(screen, (gc, int(gc * 0.75), 40), (gx, header_h - 1), 3)

        title = r.fonts.title.render("COLLECTION", True, (235, 210, 145))
        title_shadow = r.fonts.title.render("COLLECTION", True, (0, 0, 0))
        screen.blit(title_shadow, (32, 14))
        screen.blit(title, (30, 12))

        # Rarity breakdown — top-right
        inv = g.inventory
        epics   = sum(1 for c in inv if c.rarity == Rarity.EPIC)
        rares   = sum(1 for c in inv if c.rarity == Rarity.RARE)
        commons = sum(1 for c in inv if c.rarity == Rarity.COMMON)
        stats_x = SCREEN_WIDTH - 260
        stats_y = 14
        screen.blit(r.fonts.tiny.render(f"Total: {len(inv)}", True, (200, 185, 145)), (stats_x, stats_y))
        screen.blit(r.fonts.tiny.render(f"  {epics} Epic", True, COLOR_EPIC),   (stats_x, stats_y + 13))
        screen.blit(r.fonts.tiny.render(f"  {rares} Rare", True, COLOR_RARE),   (stats_x + 80, stats_y + 13))
        screen.blit(r.fonts.tiny.render(f"  {commons} Common", True, COLOR_COMMON), (stats_x + 155, stats_y + 13))

        # ── Card grid ──────────────────────────────────────────────
        cols = 5
        rows = 3
        card_w, card_h = CARD_WIDTH, CARD_HEIGHT
        gap_x, gap_y = 20, 16
        start_index = self.scroll * cols
        grid_w = cols * card_w + (cols - 1) * gap_x
        start_x = (SCREEN_WIDTH - grid_w) // 2
        start_y = header_h + 16

        # Faint grid zone backdrop
        grid_rect = pygame.Rect(start_x - 10, start_y - 8,
                                grid_w + 20, rows * (card_h + gap_y) + 4)
        draw_rect_alpha(screen, (0, 0, 0, 55), grid_rect, border_radius=8)
        pygame.draw.rect(screen, (140, 110, 50, 80), grid_rect, 1, border_radius=8)

        for i in range(cols * rows):
            idx = start_index + i
            if idx >= len(inv):
                break
            card = inv[idx]
            col = i % cols
            row = i // cols
            x = start_x + col * (card_w + gap_x)
            y = start_y + row * (card_h + gap_y)
            r.draw_card(card, x, y, card_w, card_h)
            if idx == self.cursor:
                r.draw_selection_aura(x, y, card_w, card_h)

        if not inv:
            draw_rect_alpha(screen, (0, 0, 0, 100),
                            (SCREEN_WIDTH // 2 - 230, SCREEN_HEIGHT // 2 - 24, 460, 48),
                            border_radius=8)
            empty_msg = r.fonts.normal.render(
                "No cards yet! Visit the Bazaar to open packs.", True, (210, 185, 130))
            screen.blit(empty_msg, (SCREEN_WIDTH // 2 - empty_msg.get_width() // 2, SCREEN_HEIGHT // 2 - 10))

        # ── Selected card info strip ────────────────────────────────
        if inv and self.cursor < len(inv) and not self.zoom_mode:
            sel = inv[self.cursor]
            info_y = start_y + rows * (card_h + gap_y) + 6
            info_rect = pygame.Rect(start_x - 10, info_y, grid_w + 20, 38)
            draw_rect_alpha(screen, (30, 20, 8, 190), info_rect, border_radius=6)
            pygame.draw.rect(screen, (140, 110, 50), info_rect, 1, border_radius=6)
            rar_col = COLOR_EPIC if sel.rarity == Rarity.EPIC else (COLOR_RARE if sel.rarity == Rarity.RARE else COLOR_COMMON)
            name_s = r.fonts.stat.render(sel.name, True, rar_col)
            screen.blit(name_s, (info_rect.x + 10, info_y + 4))
            cost_s = r.fonts.tiny.render(f"Cost {sel.cost}  |  {sel.card_type.name.title()}", True, (200, 175, 130))
            screen.blit(cost_s, (info_rect.x + 10, info_y + 22))
            if sel.effects:
                eff_text = sel.effects[0].description[:58] if sel.effects[0].description else ""
                eff_s = r.fonts.tiny.render(eff_text, True, (160, 145, 115))
                screen.blit(eff_s, (info_rect.x + grid_w // 2, info_y + 4))

        # ── Scroll indicator ───────────────────────────────────────
        total_rows = (len(inv) + cols - 1) // cols
        if total_rows > rows:
            max_scroll = max(1, total_rows - rows)
            bar_h = 80
            bar_x = SCREEN_WIDTH - 14
            bar_y = start_y + 10
            draw_rect_alpha(screen, (60, 45, 20, 120), (bar_x, bar_y, 6, bar_h), border_radius=3)
            knob_h = max(12, bar_h // max(total_rows, 1))
            knob_y = bar_y + int((self.scroll / max_scroll) * (bar_h - knob_h))
            draw_rect_alpha(screen, (200, 170, 80, 200), (bar_x, knob_y, 6, knob_h), border_radius=3)

        # ── Footer hint ────────────────────────────────────────────
        hint_str = "↑↓←→ Navigate   [A] Zoom   [B] Back   (Edit decks in the Decks menu)"
        hint = r.fonts.tiny.render(hint_str, True, (160, 140, 100))
        draw_rect_alpha(screen, (0, 0, 0, 100),
                        (SCREEN_WIDTH // 2 - hint.get_width() // 2 - 8, SCREEN_HEIGHT - 18,
                         hint.get_width() + 16, 14), border_radius=4)
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT - 16))

        # ── Zoom overlay ───────────────────────────────────────────
        if self.zoom_mode and inv:
            card = inv[self.cursor]
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((10, 6, 2, 215))
            screen.blit(overlay, (0, 0))
            cw, ch = CARD_WIDTH * 2, CARD_HEIGHT * 2
            cx = SCREEN_WIDTH // 2 - cw // 2
            cy = SCREEN_HEIGHT // 2 - ch // 2 - 24
            r.draw_card(card, cx, cy, cw, ch, show_rarity=True)

            # Rarity badge below card
            rar_col = COLOR_EPIC if card.rarity == Rarity.EPIC else (COLOR_RARE if card.rarity == Rarity.RARE else COLOR_COMMON)
            rar_s = r.fonts.stat.render(card.rarity.name.title(), True, rar_col)
            rar_x = cx + cw // 2 - rar_s.get_width() // 2
            rar_y = cy + ch + 6
            draw_rect_alpha(screen, (0, 0, 0, 160), (rar_x - 8, rar_y - 2, rar_s.get_width() + 16, rar_s.get_height() + 4), border_radius=5)
            screen.blit(rar_s, (rar_x, rar_y))

            browse_hint = r.fonts.small.render("◄ ► Browse   [B] Close", True, (215, 195, 150))
            bh_x = SCREEN_WIDTH // 2 - browse_hint.get_width() // 2
            bh_y = rar_y + rar_s.get_height() + 8
            draw_rect_alpha(screen, (0, 0, 0, 160),
                (bh_x - 14, bh_y - 4, browse_hint.get_width() + 28, browse_hint.get_height() + 8),
                border_radius=6)
            screen.blit(browse_hint, (bh_x, bh_y))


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

        # Desert background
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (48, 34, 14), (20, 13, 5))

        # Header bar
        header_h = 62
        draw_gradient_rect(screen, pygame.Rect(0, 0, SCREEN_WIDTH, header_h), (68, 48, 22), (40, 28, 10))
        pygame.draw.line(screen, (180, 145, 70), (0, header_h - 1), (SCREEN_WIDTH, header_h - 1), 2)
        # Animated gem dots on separator (use anim_timer via game if available)
        _t = anim_ticks() / 1000.0
        for gi in range(11):
            gx = int(SCREEN_WIDTH * (gi + 0.5) / 11)
            pulse = (math.sin(_t * 0.9 + gi * 0.6) + 1) * 0.5
            gc = int(140 + pulse * 60)
            pygame.draw.circle(screen, (gc, int(gc * 0.75), 40), (gx, header_h - 1), 3)

        title_sh = r.fonts.title.render("DECK SELECTION", True, (0, 0, 0))
        title = r.fonts.title.render("DECK SELECTION", True, (235, 210, 145))
        screen.blit(title_sh, (31, 14))
        screen.blit(title, (30, 12))

        hint_top = r.fonts.tiny.render("[A] Edit   [B] Back", True, (160, 135, 80))
        screen.blit(hint_top, (SCREEN_WIDTH - hint_top.get_width() - 16, 22))

        # Content area
        panel_w = 480
        panel_x = (SCREEN_WIDTH - panel_w) // 2
        panel_y = header_h + 14

        start_y = panel_y
        item_h = 54
        all_items = list(g.decks) + ["__new__"]

        for i, deck in enumerate(all_items):
            oy = start_y + i * (item_h + 8)
            is_sel = (i == self.index)
            is_new = (deck == "__new__")

            btn_rect = pygame.Rect(panel_x, oy, panel_w, item_h)

            if is_sel:
                draw_gradient_rect(screen, btn_rect, (70, 52, 24), (46, 32, 14))
                pygame.draw.rect(screen, (212, 178, 82), btn_rect, 2, border_radius=8)
                # Selection arrow
                ax = btn_rect.x + 12
                ay = btn_rect.centery
                pygame.draw.polygon(screen, (218, 185, 82),
                                    [(ax, ay - 6), (ax + 8, ay), (ax, ay + 6)])
            else:
                draw_rect_alpha(screen, (32, 22, 10, 170), btn_rect, border_radius=8)
                pygame.draw.rect(screen, (90, 72, 38), btn_rect, 1, border_radius=8)

            if is_new:
                plus_col = (200, 225, 145) if is_sel else (155, 175, 100)
                plus_txt = r.fonts.normal.render("+ Create New Deck", True, plus_col)
                screen.blit(plus_txt, (btn_rect.x + 36, oy + 14))
            else:
                name_col = (252, 228, 148) if is_sel else (215, 195, 155)
                name_surf = r.fonts.normal.render(deck.name, True, name_col)
                screen.blit(name_surf, (btn_rect.x + 36, oy + 8))

                # Card count with color coding
                deck_color = (100, 220, 120) if deck.count >= 20 else (220, 185, 60) if deck.count >= 10 else (220, 80, 80)
                cnt_surf = r.fonts.small.render(f"{deck.count} / 60 cards", True, deck_color)
                screen.blit(cnt_surf, (btn_rect.x + 36, oy + 30))

                # Active deck dot (green orb)
                if i == g.active_deck_index:
                    pygame.draw.circle(screen, (80, 220, 100), (btn_rect.x + 18, btn_rect.centery), 6)
                    pygame.draw.circle(screen, (140, 255, 140), (btn_rect.x + 18, btn_rect.centery), 6, 1)
                else:
                    pygame.draw.circle(screen, (60, 48, 28), (btn_rect.x + 18, btn_rect.centery), 5)
                    pygame.draw.circle(screen, (90, 72, 40), (btn_rect.x + 18, btn_rect.centery), 5, 1)

        hint = r.fonts.tiny.render("↑↓ Navigate   [A] Edit / Select   [B] Back to Menu", True, (150, 128, 78))
        draw_rect_alpha(screen, (0, 0, 0, 110),
                        (SCREEN_WIDTH // 2 - 160, SCREEN_HEIGHT - 18, 320, 14), border_radius=4)
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT - 16))


class DeckEditState:
    def __init__(self, game):
        self.game = game
        self.mode = "pool"
        self.pool_cursor = 0
        self.deck_cursor = 0
        self.pool_scroll = 0
        self.deck_scroll = 0
        self.zoom_mode = False

    def _get_pool(self):
        return sorted(list({c.name: c for c in self.game.inventory}.values()), key=_card_sort_key)

    def _get_deck_cards(self):
        deck = self.game.current_editing_deck
        return sorted(deck.cards, key=_card_sort_key) if deck else []

    def _sync_scroll(self, cursor, scroll, visible_rows, cols):
        row = cursor // cols
        if row < scroll:
            scroll = row
        elif row >= scroll + visible_rows:
            scroll = row - visible_rows + 1
        return scroll

    def update(self, inp):
        g = self.game
        MAX_DECK_SIZE = 60
        cols = 3
        p_rows = 2
        d_rows = 2

        # ── Zoom mode ─────────────────────────────────────────────────────
        if self.zoom_mode:
            pool       = self._get_pool()
            deck_cards = self._get_deck_cards()
            cards  = pool if self.mode == "pool" else deck_cards
            cursor = self.pool_cursor if self.mode == "pool" else self.deck_cursor

            if inp["cancel"]:
                self.zoom_mode = False
                pygame.time.wait(150)
                return

            if inp["dx"] != 0 and cards:
                new_cur = (cursor + inp["dx"]) % len(cards)
                if self.mode == "pool":
                    self.pool_cursor = new_cur
                    self.pool_scroll = self._sync_scroll(new_cur, self.pool_scroll, p_rows, cols)
                else:
                    self.deck_cursor = new_cur
                    self.deck_scroll = self._sync_scroll(new_cur, self.deck_scroll, d_rows, cols)
                pygame.time.wait(120)

            if inp["interact"] and cards:
                cursor = self.pool_cursor if self.mode == "pool" else self.deck_cursor
                if self.mode == "pool" and cursor < len(cards):
                    card = cards[cursor]
                    in_deck = sum(1 for c in g.current_editing_deck.cards if c.name == card.name)
                    total_owned = sum(1 for c in g.inventory if c.name == card.name)
                    if in_deck < total_owned and len(g.current_editing_deck.cards) < MAX_DECK_SIZE:
                        g.current_editing_deck.add_card(card)
                elif self.mode == "deck" and cursor < len(deck_cards):
                    g.current_editing_deck.remove_card(deck_cards[cursor])
                    new_len = len(g.current_editing_deck.cards)
                    if self.deck_cursor >= new_len:
                        self.deck_cursor = max(0, new_len - 1)
                pygame.time.wait(150)
            return

        # ── Normal navigation ──────────────────────────────────────────────
        if inp["cancel"]:
            g.state = STATE_DECK_SELECT
            pygame.time.wait(200)
            return

        pool = self._get_pool()
        deck_cards = self._get_deck_cards()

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
            self.pool_scroll = self._sync_scroll(self.pool_cursor, self.pool_scroll, p_rows, cols)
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
            self.deck_scroll = self._sync_scroll(self.deck_cursor, self.deck_scroll, d_rows, cols)

        if inp["dx"] != 0 or inp["dy"] != 0:
            pygame.time.wait(100)

        if inp["interact"]:
            # Open zoom on the selected card
            cards = pool if self.mode == "pool" else deck_cards
            if cards:
                self.zoom_mode = True
                pygame.time.wait(150)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        deck = g.current_editing_deck

        # Desert background
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (48, 34, 14), (20, 13, 5))

        # Header bar
        header_h = 42
        draw_gradient_rect(screen, pygame.Rect(0, 0, SCREEN_WIDTH, header_h), (68, 48, 22), (40, 28, 10))
        pygame.draw.line(screen, (175, 142, 62), (0, header_h - 1), (SCREEN_WIDTH, header_h - 1), 1)

        deck_name = deck.name if deck else "Deck"
        title_sh = r.fonts.title.render(f"EDITING: {deck_name}", True, (0, 0, 0))
        title = r.fonts.title.render(f"EDITING: {deck_name}", True, (235, 210, 145))
        screen.blit(title_sh, (21, 6))
        screen.blit(title, (20, 4))
        deck_count = deck.count if deck else 0
        deck_color = (100, 220, 100) if deck_count >= 20 else (220, 180, 60) if deck_count >= 10 else (220, 80, 80)
        cnt = r.fonts.small.render(f"{deck_count}/60  (min 20)", True, deck_color)
        screen.blit(cnt, (SCREEN_WIDTH - 145, 12))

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

        draw_rect_alpha(screen, (52, 36, 16, 165), left_rect, border_radius=6)
        draw_rect_alpha(screen, (38, 26, 10, 165), right_rect, border_radius=6)
        active_rect = left_rect if self.mode == "pool" else right_rect
        inactive_rect = right_rect if self.mode == "pool" else left_rect
        pygame.draw.rect(screen, (210, 175, 80), active_rect, 2, border_radius=6)
        pygame.draw.rect(screen, (88, 70, 38), inactive_rect, 1, border_radius=6)

        lbl_l = r.fonts.small.render("◆ Collection  [LB]", True, (225, 195, 105) if self.mode == "pool" else (138, 115, 70))
        screen.blit(lbl_l, (left_rect.x + 6, left_rect.y + 2))
        lbl_r = r.fonts.small.render("⚔ Deck  [RB]", True, (255, 210, 110) if self.mode == "deck" else (138, 115, 70))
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
            info = f"{selected.name}  ·  {selected.card_type.name}  ·  Cost {selected.cost}"
            if selected.card_type.name == "UNIT":
                info += f"  ·  ATK {selected.base_attack}  DEF {selected.base_defense}"
            surf = r.fonts.small.render(info, True, (228, 208, 165))
            draw_rect_alpha(screen, (20, 13, 5, 210),
                            (4, info_y - 2, SCREEN_WIDTH - 8, 22), border_radius=4)
            pygame.draw.rect(screen, (110, 88, 42), (4, info_y - 2, SCREEN_WIDTH - 8, 22), 1, border_radius=4)
            screen.blit(surf, (10, info_y))

        if not self.zoom_mode:
            hint = r.fonts.tiny.render("A: Zoom Card   B: Back   LB/RB: Switch Panel", True, (148, 125, 78))
            screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT - 16))

        # ── Zoom overlay ──────────────────────────────────────────────────
        if self.zoom_mode:
            pool       = self._get_pool()
            deck_cards = self._get_deck_cards()
            cards  = pool if self.mode == "pool" else deck_cards
            cursor = self.pool_cursor if self.mode == "pool" else self.deck_cursor
            if not cards:
                self.zoom_mode = False
                return
            cursor = max(0, min(cursor, len(cards) - 1))
            card = cards[cursor]

            # Dark backdrop
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 210))
            screen.blit(overlay, (0, 0))

            # Large card on the left
            cw = int(CARD_WIDTH * 1.85)
            ch = int(CARD_HEIGHT * 1.85)
            card_x = SCREEN_WIDTH // 2 - cw - 16
            card_y = (SCREEN_HEIGHT - ch) // 2 - 20
            r.draw_card(card, card_x, card_y, cw, ch, show_rarity=True)

            # Navigation arrows
            arr_col = (200, 180, 130)
            if len(cards) > 1:
                lx = card_x - 28
                ly = card_y + ch // 2
                pygame.draw.polygon(screen, arr_col,
                    [(lx, ly), (lx + 18, ly - 12), (lx + 18, ly + 12)])
                rx = card_x + cw + 10
                pygame.draw.polygon(screen, arr_col,
                    [(rx + 18, ly), (rx, ly - 12), (rx, ly + 12)])

            # Info panel to the right of the card
            info_x = SCREEN_WIDTH // 2 + 16
            info_w = SCREEN_WIDTH - info_x - 16
            info_y = card_y

            # Panel background — warm dark desert
            draw_rect_alpha(screen, (24, 16, 8, 225),
                pygame.Rect(info_x - 6, info_y, info_w + 12, ch), border_radius=8)
            pygame.draw.rect(screen, (130, 105, 52),
                pygame.Rect(info_x - 6, info_y, info_w + 12, ch), 1, border_radius=8)

            iy = info_y + 12

            # Card name
            name_surf = r.fonts.normal.render(card.name, True, (235, 218, 175))
            screen.blit(name_surf, (info_x, iy))
            iy += name_surf.get_height() + 6

            # Type / subtype / cost row
            subtype_str = card.subtype.value.capitalize() if hasattr(card.subtype, 'value') else ""
            meta = f"{card.card_type.name.capitalize()}  ·  {subtype_str}  ·  Cost {card.cost}"
            meta_surf = r.fonts.small.render(meta, True, (160, 150, 120))
            screen.blit(meta_surf, (info_x, iy))
            iy += meta_surf.get_height() + 8

            # ATK / DEF
            if card.base_attack > 0 or card.base_defense > 0:
                atk_col = (255, 130, 100)
                def_col = (100, 180, 255)
                atk_s = r.fonts.normal.render(f"ATK  {card.base_attack}", True, atk_col)
                def_s = r.fonts.normal.render(f"DEF  {card.base_defense}", True, def_col)
                screen.blit(atk_s, (info_x, iy))
                screen.blit(def_s, (info_x + info_w // 2, iy))
                iy += atk_s.get_height() + 8

            # Keywords
            if card.passives:
                kw_names = [p.name.replace("_", " ").capitalize() for p in card.passives]
                kw_surf = r.fonts.small.render("  ".join(kw_names), True, (130, 210, 140))
                screen.blit(kw_surf, (info_x, iy))
                iy += kw_surf.get_height() + 8

            # Separator
            pygame.draw.line(screen, (120, 95, 48), (info_x, iy), (info_x + info_w, iy))
            iy += 8

            # Effect text — word-wrap to panel width
            if card.effects:
                desc = card.effects[0].description
                words = desc.split()
                line, lines = [], []
                for word in words:
                    test = " ".join(line + [word])
                    if r.fonts.small.size(test)[0] > info_w:
                        if line:
                            lines.append(" ".join(line))
                        line = [word]
                    else:
                        line.append(word)
                if line:
                    lines.append(" ".join(line))
                for ln in lines[:5]:  # cap at 5 lines
                    eff_surf = r.fonts.small.render(ln, True, (225, 212, 178))
                    screen.blit(eff_surf, (info_x, iy))
                    iy += eff_surf.get_height() + 2
                iy += 6

            # Separator
            pygame.draw.line(screen, (120, 95, 48), (info_x, iy), (info_x + info_w, iy))
            iy += 10

            # Owned / in-deck count
            deck = g.current_editing_deck
            if self.mode == "pool":
                owned = sum(1 for c in g.inventory if c.name == card.name)
                in_deck = sum(1 for c in deck.cards if c.name == card.name) if deck else 0
                count_str = f"In Deck: {in_deck}   Owned: {owned}"
                count_col = (100, 220, 120) if in_deck < owned else (220, 140, 60)
            else:
                deck_total = deck.count if deck else 0
                count_str = f"Deck total: {deck_total} / 60"
                count_col = (100, 220, 120) if deck_total >= 20 else (220, 180, 60)
            cnt_surf = r.fonts.small.render(count_str, True, count_col)
            screen.blit(cnt_surf, (info_x, iy))
            iy += cnt_surf.get_height() + 10

            # Add / Remove action label
            if self.mode == "pool":
                owned = sum(1 for c in g.inventory if c.name == card.name)
                in_deck = sum(1 for c in (deck.cards if deck else []) if c.name == card.name)
                deck_full = deck and len(deck.cards) >= 60
                if deck_full or in_deck >= owned:
                    action_txt = "[A] Cannot Add  (max copies)"
                    action_col = (150, 100, 80)
                else:
                    action_txt = "[A] Add to Deck"
                    action_col = (100, 220, 120)
            else:
                action_txt = "[A] Remove from Deck"
                action_col = (220, 100, 100)

            act_surf = r.fonts.small.render(action_txt, True, action_col)
            screen.blit(act_surf, (info_x, iy))
            iy += act_surf.get_height() + 6

            close_surf = r.fonts.small.render("[B] Close", True, (160, 150, 130))
            screen.blit(close_surf, (info_x, iy))

            # Card index footer
            idx_str = f"{cursor + 1} / {len(cards)}"
            idx_surf = r.fonts.tiny.render(idx_str, True, (140, 130, 110))
            screen.blit(idx_surf,
                (card_x + cw // 2 - idx_surf.get_width() // 2, card_y + ch + 6))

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
