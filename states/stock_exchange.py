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


def _trend_arrow(history):
    """Return (symbol, color) based on last two price points."""
    if len(history) < 2:
        return "—", (140, 140, 140)
    if history[-1] > history[-2] * 1.005:
        return "▲", (80, 220, 80)
    if history[-1] < history[-2] * 0.995:
        return "▼", (220, 80, 80)
    return "—", (160, 150, 100)


class StockExchangeState:
    def __init__(self, game):
        self.game = game
        self.cursor = 0
        self.scroll = 0
        self.sort_idx = 0
        self.anim_timer = 0
        self._sorted_cards = []
        self._confirm_mode = None  # None | "pump" | "dump"
        self._confirm_cursor = 0   # 0=Yes  1=No
        self._feedback_msg = ""
        self._feedback_timer = 0
        self._feedback_col = (255, 255, 255)

    # ── lifecycle ────────────────────────────────────────────────────────

    def enter(self):
        self._rebuild_list()
        self.cursor = 0
        self.scroll = 0
        self._confirm_mode = None
        self._feedback_msg = ""
        self._feedback_timer = 0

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

    # ── helpers ──────────────────────────────────────────────────────────

    def _set_feedback(self, msg, col=(80, 220, 80)):
        self._feedback_msg = msg
        self._feedback_timer = anim_frames(150)
        self._feedback_col = col

    def _current_card(self):
        if self._sorted_cards and 0 <= self.cursor < len(self._sorted_cards):
            return self._sorted_cards[self.cursor]
        return None

    # ── input ─────────────────────────────────────────────────────────────

    def update(self, inp):
        g = self.game
        self.anim_timer += UI_SPEED_MULTIPLIER

        if self._feedback_timer > 0:
            self._feedback_timer -= 1

        # ── Confirm dialog (pump or dump) ─────────────────────────────────
        if self._confirm_mode is not None:
            if inp["cancel"]:
                self._confirm_mode = None
                return
            if inp["dx"] != 0:
                self._confirm_cursor = (self._confirm_cursor + inp["dx"]) % 2
                pygame.time.wait(100)
                return
            if inp["interact"]:
                if self._confirm_cursor == 0:   # Yes
                    card = self._current_card()
                    if card:
                        if self._confirm_mode == "pump":
                            cost = g.economy.get_pump_cost(card.name)
                            if g.coins >= cost:
                                g.coins -= cost
                                g.economy.pump_price(card.name)
                                new_price = g.economy.get_price(card.name)
                                self._set_feedback(
                                    f"Pumped {card.name}! New price: {new_price}g",
                                    (80, 220, 80))
                            else:
                                self._set_feedback(
                                    f"Not enough coins! (need {cost}g)",
                                    (220, 80, 80))
                        elif self._confirm_mode == "dump":
                            cost = g.economy.get_dump_cost(card.name)
                            if g.coins >= cost:
                                g.coins -= cost
                                g.economy.dump_price(card.name)
                                new_price = g.economy.get_price(card.name)
                                self._set_feedback(
                                    f"Dumped {card.name}! New price: {new_price}g",
                                    (220, 160, 40))
                            else:
                                self._set_feedback(
                                    f"Not enough coins! (need {cost}g)",
                                    (220, 80, 80))
                self._confirm_mode = None
                return
            return

        if inp["cancel"]:
            g.state = STATE_OVERWORLD
            pygame.time.wait(150)
            return

        # Sort cycle (left/right)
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

        # Pump (A / interact)
        if inp["interact"] and self._current_card():
            self._confirm_mode = "pump"
            self._confirm_cursor = 1   # default cursor on "No" for safety

        # Dump (LB / shoulder_l)
        if inp.get("shoulder_l") and self._current_card():
            self._confirm_mode = "dump"
            self._confirm_cursor = 1

    # ── draw ──────────────────────────────────────────────────────────────

    def draw(self):
        g = self.game
        screen = g.screen
        r = g.renderer
        t = self.anim_timer

        screen.fill((8, 12, 28))

        # ── header ────────────────────────────────────────────────────────
        header_surf = r.fonts.title.render("Price Exchange", True, (255, 215, 0))
        screen.blit(header_surf, (SCREEN_WIDTH // 2 - header_surf.get_width() // 2, 10))

        subtitle = r.fonts.small.render(
            "Pay coins to manipulate card prices  —  prices shift with tournaments",
            True, (160, 150, 120))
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

        hint = r.fonts.tiny.render(
            "◄ ► change sort   ▲ ▼ scroll   [A] Pump   [LB] Dump   B back",
            True, (80, 80, 100))
        screen.blit(hint, (SCREEN_WIDTH - hint.get_width() - 10, sort_y))

        # ── column headers ────────────────────────────────────────────────
        table_x = 16
        table_y = 86
        col_w = [260, 80, 80, 40]   # Name | Rarity | Price | Trend
        headers = ["Card Name", "Rarity", "Price", ""]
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
            history = g.economy.price_history.get(card.name, [price])
            arrow, arrow_col = _trend_arrow(history)
            rarity_col = _RARITY_COLOR.get(card.rarity, (180, 180, 180))
            text_col = (230, 220, 200) if is_sel else (180, 170, 150)

            # Name
            name_surf = r.fonts.small.render(card.name, True, text_col)
            screen.blit(name_surf, (table_x, ry))

            # Rarity
            rarity_label = card.rarity.name.capitalize()
            rar_surf = r.fonts.small.render(rarity_label, True, rarity_col)
            screen.blit(rar_surf, (table_x + col_w[0], ry))

            # Price
            price_surf = r.fonts.small.render(f"{price}g", True, (255, 210, 50))
            screen.blit(price_surf, (table_x + col_w[0] + col_w[1], ry))

            # Trend arrow
            arr_surf = r.fonts.small.render(arrow, True, arrow_col)
            screen.blit(arr_surf, (table_x + col_w[0] + col_w[1] + col_w[2], ry))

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

        # ── detail pane ───────────────────────────────────────────────────
        card = self._current_card()
        if card:
            self._draw_detail(screen, r, card, t)

        # ── feedback message ──────────────────────────────────────────────
        if self._feedback_timer > 0 and self._feedback_msg:
            alpha = min(255, self._feedback_timer * 4)
            fb_surf = r.fonts.normal.render(self._feedback_msg, True, self._feedback_col)
            fb_surf.set_alpha(alpha)
            fx = SCREEN_WIDTH // 2 - fb_surf.get_width() // 2
            fy = SCREEN_HEIGHT - 50
            draw_rect_alpha(screen, (0, 0, 0, int(alpha * 0.6)),
                            (fx - 12, fy - 4, fb_surf.get_width() + 24, fb_surf.get_height() + 8),
                            border_radius=6)
            screen.blit(fb_surf, (fx, fy))

        # ── confirm dialog ────────────────────────────────────────────────
        if self._confirm_mode and card:
            self._draw_confirm(screen, r, card)

    def _draw_detail(self, screen, r, card, t):
        g = self.game
        px = 530
        py = 86
        pw = SCREEN_WIDTH - px - 10
        ph = SCREEN_HEIGHT - py - 20

        draw_rect_alpha(screen, (18, 14, 8, 220), (px, py, pw, ph), border_radius=6)
        pygame.draw.rect(screen, (80, 60, 20), (px, py, pw, ph), 1, border_radius=6)

        # Card name & rarity
        name_s = r.fonts.normal.render(card.name, True, (255, 215, 0))
        screen.blit(name_s, (px + pw // 2 - name_s.get_width() // 2, py + 8))

        rarity_col = _RARITY_COLOR.get(card.rarity, (180, 180, 180))
        rar_s = r.fonts.small.render(card.rarity.name.capitalize(), True, rarity_col)
        screen.blit(rar_s, (px + pw // 2 - rar_s.get_width() // 2, py + 30))

        # Current price (large)
        price = g.economy.get_price(card.name)
        history = g.economy.price_history.get(card.name, [price])
        arrow, arrow_col = _trend_arrow(history)
        price_s = r.fonts.title.render(f"{price}g  {arrow}", True, arrow_col)
        screen.blit(price_s, (px + pw // 2 - price_s.get_width() // 2, py + 48))

        # ── Price history sparkline ────────────────────────────────────────
        if len(history) > 1:
            spark_x = px + 10
            spark_y = py + 86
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
                fill_pts = ([(spark_x, spark_y + spark_h - 2)]
                            + points
                            + [(spark_x + spark_w - 1, spark_y + spark_h - 2)])
                fill_surf = pygame.Surface((spark_w, spark_h), pygame.SRCALPHA)
                local_pts = [(p[0] - spark_x, p[1] - spark_y) for p in fill_pts]
                pygame.draw.polygon(fill_surf, (80, 180, 80, 50), local_pts)
                screen.blit(fill_surf, (spark_x, spark_y))
                pygame.draw.lines(screen, (80, 220, 80), False, points, 2)
                pygame.draw.circle(screen, (120, 255, 120), points[-1], 3)

        # ATK / DEF / Cost chips
        chip_y = py + 170
        for label, val, col in [
            ("ATK",  card.base_attack,  (200, 60, 60)),
            ("DEF",  card.base_defense, (60, 80, 200)),
            ("Cost", card.cost,         (200, 180, 20)),
        ]:
            chip_s = r.fonts.small.render(f"{label}: {val}", True, col)
            screen.blit(chip_s, (px + 10, chip_y))
            chip_y += 18

        # Separator
        pygame.draw.line(screen, (60, 50, 25),
                         (px + 8, chip_y + 4), (px + pw - 8, chip_y + 4), 1)
        chip_y += 10

        # Pump / Dump costs
        pump_cost = g.economy.get_pump_cost(card.name)
        dump_cost = g.economy.get_dump_cost(card.name)
        can_pump = g.coins >= pump_cost
        can_dump = g.coins >= dump_cost

        pump_col = (80, 220, 80) if can_pump else (120, 80, 80)
        dump_col = (220, 160, 40) if can_dump else (120, 80, 80)

        pump_hint = r.fonts.small.render(
            f"[A] Pump price  ({pump_cost}g)  → +15%", True, pump_col)
        screen.blit(pump_hint, (px + 10, chip_y))

        dump_hint = r.fonts.small.render(
            f"[LB] Dump price  ({dump_cost}g)  → −15%", True, dump_col)
        screen.blit(dump_hint, (px + 10, chip_y + 18))

        # Player coins
        chip_y += 40
        coins_s = r.fonts.small.render(f"Your coins: {g.coins}g", True, (255, 210, 50))
        screen.blit(coins_s, (px + 10, chip_y))

        # Explanation blurb
        chip_y += 22
        blurb_lines = [
            "Pump: raise this card's market",
            "price.  Dump: lower it.",
            "Prices also shift after every",
            "tournament.",
        ]
        for bl in blurb_lines:
            bl_s = r.fonts.tiny.render(bl, True, (100, 90, 70))
            screen.blit(bl_s, (px + 10, chip_y))
            chip_y += 13

    def _draw_confirm(self, screen, r, card):
        g = self.game
        is_pump = (self._confirm_mode == "pump")
        if is_pump:
            cost = g.economy.get_pump_cost(card.name)
            new_p = int(g.economy.get_price(card.name) * 1.15)
            action_col = (80, 220, 80)
            title_txt = f"Pump {card.name}?"
            sub_txt   = f"Cost: {cost}g   New price: ~{new_p}g"
        else:
            cost = g.economy.get_dump_cost(card.name)
            new_p = max(1, int(g.economy.get_price(card.name) * 0.85))
            action_col = (220, 160, 40)
            title_txt = f"Dump {card.name}?"
            sub_txt   = f"Cost: {cost}g   New price: ~{new_p}g"

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        screen.blit(overlay, (0, 0))

        dw, dh = 300, 130
        dx = SCREEN_WIDTH // 2 - dw // 2
        dy = SCREEN_HEIGHT // 2 - dh // 2

        draw_rect_alpha(screen, (18, 14, 8, 240), (dx, dy, dw, dh), border_radius=10)
        pygame.draw.rect(screen, action_col, (dx, dy, dw, dh), 2, border_radius=10)

        title = r.fonts.normal.render(title_txt, True, (255, 215, 0))
        sub   = r.fonts.small.render(sub_txt, True, (180, 170, 140))
        screen.blit(title, (dx + dw // 2 - title.get_width() // 2, dy + 12))
        screen.blit(sub,   (dx + dw // 2 - sub.get_width() // 2,   dy + 38))

        options = ["Yes", "No"]
        for i, opt in enumerate(options):
            bx = dx + 30 + i * 130
            by = dy + 76
            bw, bh = 100, 30
            is_sel = (i == self._confirm_cursor)
            bg = (action_col[0] // 3, action_col[1] // 3, action_col[2] // 3, 200)
            draw_rect_alpha(screen, bg, (bx, by, bw, bh), border_radius=6)
            if is_sel:
                pygame.draw.rect(screen, action_col, (bx, by, bw, bh), 2, border_radius=6)
            txt_col = action_col if is_sel else (160, 150, 130)
            opt_s = r.fonts.normal.render(opt, True, txt_col)
            screen.blit(opt_s, (bx + bw // 2 - opt_s.get_width() // 2, by + 6))

        hint = r.fonts.tiny.render("◄ ► choose   A confirm   B cancel", True, (100, 90, 70))
        screen.blit(hint, (dx + dw // 2 - hint.get_width() // 2, dy + dh - 18))
