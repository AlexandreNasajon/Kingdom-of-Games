import pygame
import math
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel
from cards import ALL_CARDS, Rarity


_SORT_MODES = ["name", "price_hi", "price_lo", "rarity"]
_SORT_LABELS = {"name": "Name", "price_hi": "Price ↓", "price_lo": "Price ↑", "rarity": "Rarity"}

_RARITY_COLOR = {
    Rarity.COMMON: (200, 198, 192),
    Rarity.RARE:   (80, 160, 255),
    Rarity.EPIC:   (210, 80, 255),
}

_ROWS_VISIBLE = 14   # rows shown at once in the table


class StockExchangeState:
    def __init__(self, game):
        self.game = game
        self.cursor = 0
        self.scroll = 0
        self.sort_idx = 0          # index into _SORT_MODES
        self.anim_timer = 0
        self._sorted_cards = []
        self._history_cursor = 0   # which card's sparkline is shown in detail pane

    # ── lifecycle ────────────────────────────────────────────────────────

    def enter(self):
        self._rebuild_list()
        self.cursor = 0
        self.scroll = 0

    def _rebuild_list(self):
        g = self.game
        mode = _SORT_MODES[self.sort_idx]
        cards = list(ALL_CARDS)
        if mode == "name":
            cards.sort(key=lambda c: c.name)
        elif mode == "price_hi":
            cards.sort(key=lambda c: -g.economy.get_price(c.name))
        elif mode == "price_lo":
            cards.sort(key=lambda c: g.economy.get_price(c.name))
        elif mode == "rarity":
            order = {Rarity.EPIC: 0, Rarity.RARE: 1, Rarity.COMMON: 2}
            cards.sort(key=lambda c: (order.get(c.rarity, 9), c.name))
        self._sorted_cards = cards

    # ── input ─────────────────────────────────────────────────────────────

    def update(self, inp):
        g = self.game
        self.anim_timer += 1

        if inp["cancel"]:
            g.state = STATE_OVERWORLD
            pygame.time.wait(150)
            return

        # Tab / sort cycle
        if inp.get("dx") and inp["dx"] != 0:
            self.sort_idx = (self.sort_idx + inp["dx"]) % len(_SORT_MODES)
            self._rebuild_list()
            self.cursor = 0
            self.scroll = 0
            pygame.time.wait(120)
            return

        n = len(self._sorted_cards)
        if inp["dy"] != 0:
            self.cursor = (self.cursor + inp["dy"]) % max(1, n)
            if self.cursor < self.scroll:
                self.scroll = self.cursor
            elif self.cursor >= self.scroll + _ROWS_VISIBLE:
                self.scroll = self.cursor - _ROWS_VISIBLE + 1
            pygame.time.wait(80)

    # ── draw ──────────────────────────────────────────────────────────────

    def draw(self):
        g = self.game
        screen = g.screen
        r = g.renderer
        t = self.anim_timer

        screen.fill((8, 12, 28))

        # ── header ────────────────────────────────────────────────────────
        header_surf = r.fonts.title.render("Card Exchange", True, (255, 215, 0))
        screen.blit(header_surf, (SCREEN_WIDTH // 2 - header_surf.get_width() // 2, 10))

        subtitle = r.fonts.small.render("Market prices shift with tournament results", True, (160, 150, 120))
        screen.blit(subtitle, (SCREEN_WIDTH // 2 - subtitle.get_width() // 2, 38))

        # ── sort bar ──────────────────────────────────────────────────────
        sort_y = 60
        sort_label = r.fonts.small.render("Sort:", True, (180, 170, 140))
        screen.blit(sort_label, (20, sort_y))
        sx = 65
        for i, mode in enumerate(_SORT_MODES):
            label = _SORT_LABELS[mode]
            active = (i == self.sort_idx)
            col = (255, 215, 0) if active else (120, 110, 90)
            bg_col = (40, 30, 10, 180) if active else (20, 20, 30, 120)
            btn_w = r.fonts.small.size(label)[0] + 16
            draw_rect_alpha(screen, bg_col, (sx, sort_y - 2, btn_w, 20), border_radius=4)
            if active:
                pygame.draw.rect(screen, (120, 90, 20), (sx, sort_y - 2, btn_w, 20), 1, border_radius=4)
            t_surf = r.fonts.small.render(label, True, col)
            screen.blit(t_surf, (sx + 8, sort_y))
            sx += btn_w + 6

        hint = r.fonts.tiny.render("◄ ► change sort   ▲ ▼ scroll   B back", True, (80, 80, 100))
        screen.blit(hint, (SCREEN_WIDTH - hint.get_width() - 10, sort_y))

        # ── column headers ────────────────────────────────────────────────
        table_x = 16
        table_y = 86
        col_w = [260, 80, 80, 80]   # Name | Rarity | Buy | Sell
        headers = ["Card Name", "Rarity", "Buy", "Sell"]
        hdr_y = table_y
        draw_rect_alpha(screen, (30, 25, 15, 200), (table_x - 4, hdr_y - 2, sum(col_w) + 24, 22))
        cx = table_x
        for h, w in zip(headers, col_w):
            s = r.fonts.small.render(h, True, (200, 180, 100))
            screen.blit(s, (cx, hdr_y))
            cx += w

        # ── divider ───────────────────────────────────────────────────────
        pygame.draw.line(screen, (80, 70, 40),
                         (table_x - 4, hdr_y + 20),
                         (table_x + sum(col_w) + 20, hdr_y + 20), 1)

        # ── rows ──────────────────────────────────────────────────────────
        row_h = 22
        row_y = table_y + 24
        visible = self._sorted_cards[self.scroll: self.scroll + _ROWS_VISIBLE]

        for i, card in enumerate(visible):
            abs_i = self.scroll + i
            is_sel = (abs_i == self.cursor)
            ry = row_y + i * row_h

            # Row background
            if is_sel:
                pulse = 0.5 + 0.5 * math.sin(t * 0.08)
                bg_a = int(140 + 60 * pulse)
                draw_rect_alpha(screen, (50, 40, 10, bg_a),
                                (table_x - 4, ry - 2, sum(col_w) + 24, row_h))
                pygame.draw.rect(screen, (140, 100, 20),
                                 (table_x - 4, ry - 2, sum(col_w) + 24, row_h), 1)
            elif i % 2 == 0:
                draw_rect_alpha(screen, (255, 255, 255, 10),
                                (table_x - 4, ry - 2, sum(col_w) + 24, row_h))

            price = g.economy.get_price(card.name)
            sell_price = max(1, price // 2)
            rarity_col = _RARITY_COLOR.get(card.rarity, (180, 180, 180))
            text_col = (230, 220, 200) if is_sel else (180, 170, 150)

            # Name
            name_surf = r.fonts.small.render(card.name, True, text_col)
            screen.blit(name_surf, (table_x, ry))

            # Rarity
            rarity_label = card.rarity.name.capitalize()
            rar_surf = r.fonts.small.render(rarity_label, True, rarity_col)
            screen.blit(rar_surf, (table_x + col_w[0], ry))

            # Buy price (gold coin colour)
            buy_surf = r.fonts.small.render(f"{price}g", True, (255, 210, 50))
            screen.blit(buy_surf, (table_x + col_w[0] + col_w[1], ry))

            # Sell price (dimmed)
            sell_surf = r.fonts.small.render(f"{sell_price}g", True, (140, 160, 100))
            screen.blit(sell_surf, (table_x + col_w[0] + col_w[1] + col_w[2], ry))

        # ── scrollbar ─────────────────────────────────────────────────────
        n = len(self._sorted_cards)
        if n > _ROWS_VISIBLE:
            sb_x = table_x + sum(col_w) + 28
            sb_h = _ROWS_VISIBLE * row_h
            sb_y = row_y - 2
            pygame.draw.rect(screen, (40, 35, 20), (sb_x, sb_y, 6, sb_h))
            thumb_h = max(16, sb_h * _ROWS_VISIBLE // n)
            thumb_y = sb_y + (sb_h - thumb_h) * self.scroll // max(1, n - _ROWS_VISIBLE)
            pygame.draw.rect(screen, (140, 110, 40), (sb_x, thumb_y, 6, thumb_h), border_radius=3)

        # ── detail pane (right panel) — sparkline for selected card ───────
        if self._sorted_cards:
            card = self._sorted_cards[self.cursor]
            self._draw_detail(screen, r, card, t)

    def _draw_detail(self, screen, r, card, t):
        g = self.game
        px = 530
        py = 86
        pw = SCREEN_WIDTH - px - 10
        ph = SCREEN_HEIGHT - py - 20

        draw_rect_alpha(screen, (18, 14, 8, 220), (px, py, pw, ph), border_radius=6)
        pygame.draw.rect(screen, (80, 60, 20), (px, py, pw, ph), 1, border_radius=6)

        # Card name
        name_s = r.fonts.normal.render(card.name, True, (255, 215, 0))
        screen.blit(name_s, (px + pw // 2 - name_s.get_width() // 2, py + 8))

        rarity_col = _RARITY_COLOR.get(card.rarity, (180, 180, 180))
        rar_s = r.fonts.small.render(card.rarity.name.capitalize(), True, rarity_col)
        screen.blit(rar_s, (px + pw // 2 - rar_s.get_width() // 2, py + 30))

        price = g.economy.get_price(card.name)
        price_s = r.fonts.title.render(f"{price}g", True, (255, 210, 50))
        screen.blit(price_s, (px + pw // 2 - price_s.get_width() // 2, py + 50))

        sell_s = r.fonts.small.render(f"Sell: {max(1, price // 2)}g", True, (140, 160, 100))
        screen.blit(sell_s, (px + pw // 2 - sell_s.get_width() // 2, py + 80))

        # ── Price history sparkline ────────────────────────────────────────
        history = g.economy.price_history.get(card.name, [price])
        if len(history) > 1:
            spark_x = px + 10
            spark_y = py + 105
            spark_w = pw - 20
            spark_h = 70

            draw_rect_alpha(screen, (10, 10, 20, 180), (spark_x, spark_y, spark_w, spark_h))
            pygame.draw.rect(screen, (50, 45, 25), (spark_x, spark_y, spark_w, spark_h), 1)

            lbl = r.fonts.tiny.render("Price history", True, (100, 90, 60))
            screen.blit(lbl, (spark_x + 2, spark_y + 2))

            pts = history[-40:]
            mn = min(pts)
            mx = max(pts)
            rng = max(1, mx - mn)
            step = spark_w / max(1, len(pts) - 1)

            points = []
            for j, v in enumerate(pts):
                sx = int(spark_x + j * step)
                sy = int(spark_y + spark_h - 14 - (v - mn) / rng * (spark_h - 20))
                points.append((sx, sy))

            if len(points) >= 2:
                # Area fill
                fill_pts = [(spark_x, spark_y + spark_h - 2)] + points + [(spark_x + spark_w - 1, spark_y + spark_h - 2)]
                fill_surf = pygame.Surface((spark_w, spark_h), pygame.SRCALPHA)
                local_pts = [(p[0] - spark_x, p[1] - spark_y) for p in fill_pts]
                pygame.draw.polygon(fill_surf, (80, 180, 80, 50), local_pts)
                screen.blit(fill_surf, (spark_x, spark_y))
                # Line
                pygame.draw.lines(screen, (80, 220, 80), False, points, 2)
                # End dot
                pygame.draw.circle(screen, (120, 255, 120), points[-1], 3)

        # ATK / DEF / Cost chips
        chip_y = py + 188
        for label, val, col in [
            ("ATK", card.base_attack,  (200, 60, 60)),
            ("DEF", card.base_defense, (60, 80, 200)),
            ("Cost", card.cost,        (200, 180, 20)),
        ]:
            chip_s = r.fonts.small.render(f"{label}: {val}", True, col)
            screen.blit(chip_s, (px + 10, chip_y))
            chip_y += 18

        # Owned count
        owned = sum(1 for ci in g.inventory if ci.name == card.name)
        if g.inventory:
            own_s = r.fonts.small.render(f"Owned: {owned}", True, (140, 200, 140))
            screen.blit(own_s, (px + 10, chip_y + 4))
