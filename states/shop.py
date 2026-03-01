import pygame
import math
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from systems.pack_system import generate_pack
from cards import Rarity

_RARITY_ORDER = {Rarity.EPIC: 0, Rarity.RARE: 1, Rarity.COMMON: 2}

def _card_sort_key(c):
    return (_RARITY_ORDER.get(c.rarity, 9), c.cost, c.name)


class ShopState:
    def __init__(self, game):
        self.game = game
        self.index = 0
        self.tab = "packs"
        self.anim_timer = 0
        self.scroll_offset = 0
        self.visible_items = 12

    def update(self, inp):
        g = self.game
        self.anim_timer += UI_SPEED_MULTIPLIER
        if inp["cancel"]:
            g.state = STATE_OVERWORLD
            pygame.time.wait(200)
            return

        items = self._get_items()
        if inp["dy"] != 0:
            self.index += inp["dy"]
            if self.index < 0:
                self.index = len(items) - 1
            if self.index >= len(items):
                self.index = 0
            
            # Update scroll
            if self.index < self.scroll_offset:
                self.scroll_offset = self.index
            elif self.index >= self.scroll_offset + self.visible_items:
                self.scroll_offset = self.index - self.visible_items + 1
            
            pygame.time.wait(120)

        if inp["dx"] != 0 or inp.get("tab_left") or inp.get("tab_right"):
            tabs = ["packs", "singles", "sell"]
            try:
                idx = tabs.index(self.tab)
            except ValueError:
                idx = 0
            
            if inp.get("tab_left"):
                idx = (idx - 1) % len(tabs)
            else:
                idx = (idx + 1) % len(tabs)
            
            self.tab = tabs[idx]
            self.index = 0
            self.scroll_offset = 0
            pygame.time.wait(200)

        if inp["interact"] and items:
            item = items[self.index]
            if self.tab == "sell":
                # Handle Selling
                card = item["card"]
                sell_price = item["cost"]
                g.coins += sell_price
                g.inventory.remove(card)
                if g.economy:
                    g.economy.on_card_sold(card.name)
            else:
                # Handle Buying
                cost = item["cost"]
                if g.coins >= cost:
                    g.coins -= cost
                    if "pack_type" in item:
                        count = item.get("count", 1)
                        all_cards = []
                        for _ in range(count):
                            pack = generate_pack(item["pack_type"])
                            all_cards.extend(pack)
                            g.inventory.extend(pack)
                        if g.economy:
                            for _ in range(item.get("count", 1)):
                                g.economy.on_pack_opened()
                        g.current_pack = all_cards
                        g.pack_selected_index = 0
                        g.pack_zoomed = False
                        g.state = STATE_PACK_OPENING
                    elif "card" in item:
                        card = item["card"]
                        g.inventory.append(card)
                        if g.economy:
                            g.economy.on_card_bought(card.name)
                        npc = getattr(g, "_shop_npc", None)
                        if npc and card in npc.inventory:
                            npc.inventory.remove(card)
            pygame.time.wait(200)

    def _get_items(self):
        g = self.game
        if self.tab == "packs":
            packs = [
                {"name": "Regular Pack (10 cards)",  "cost": 10,   "pack_type": "regular", "count": 1},
                {"name": "24 Regular Packs",         "cost": 200,  "pack_type": "regular", "count": 24},
                {"name": "Premium Pack (15 cards)",  "cost": 100,  "pack_type": "premium", "count": 1},
                {"name": "24 Premium Packs",         "cost": 2000, "pack_type": "premium", "count": 24},
            ]
            return packs
        elif self.tab == "singles":
            items = []
            for npc in g.npcs:
                if npc.npc_type in ("merchant", "shop_vendor"):
                    for card in sorted(npc.inventory, key=_card_sort_key)[:10]:
                        price = g.economy.get_price(card.name) if g.economy else 10
                        items.append({"name": f"{card.name} ({card.rarity.name})", "cost": price, "card": card})
                    g._shop_npc = npc
                    break
            return items
        elif self.tab == "sell":
            items = []
            for card in sorted(g.inventory, key=_card_sort_key):
                base_price = g.economy.get_price(card.name) if g.economy else 10
                sell_price = max(1, int(base_price * 0.5)) # Sell for 50% market value
                items.append({"name": f"{card.name} ({card.rarity.name})", "cost": sell_price, "card": card})
            return items

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        t = self.anim_timer / 60.0

        # Desert sand gradient background
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (48, 34, 14), (20, 13, 5))

        # Subtle dune wave bands
        for i in range(4):
            wy = int(SCREEN_HEIGHT * 0.6 + i * 28 + math.sin(t * 0.3 + i) * 4)
            s = pygame.Surface((SCREEN_WIDTH, 16), pygame.SRCALPHA)
            s.fill((160, 120, 50, 10 - i * 2))
            screen.blit(s, (0, wy))

        main_rect = pygame.Rect(20, 15, SCREEN_WIDTH - 40, SCREEN_HEIGHT - 30)
        draw_panel(screen, main_rect, border_radius=12)

        # Title with warm gold gradient feel
        title_txt = r.fonts.title.render("DESERT BAZAAR", True, (235, 205, 130))
        title_shadow = r.fonts.title.render("DESERT BAZAAR", True, (0, 0, 0))
        tx = SCREEN_WIDTH // 2 - title_txt.get_width() // 2
        screen.blit(title_shadow, (tx + 2, 28))
        screen.blit(title_txt, (tx, 26))
        # Decorative underline
        pygame.draw.line(screen, (170, 135, 55),
                         (tx, 26 + title_txt.get_height() + 1),
                         (tx + title_txt.get_width(), 26 + title_txt.get_height() + 1), 1)

        # Coin display (enlarged, stylized)
        coin_panel = pygame.Rect(SCREEN_WIDTH - 175, 20, 145, 32)
        draw_gradient_rect(screen, coin_panel, (55, 42, 16), (32, 24, 8))
        pygame.draw.rect(screen, (190, 155, 65), coin_panel, 1, border_radius=16)
        # Coin circle
        pygame.draw.circle(screen, (200, 165, 0), (coin_panel.x + 18, coin_panel.centery), 10)
        pygame.draw.circle(screen, (255, 225, 80), (coin_panel.x + 18, coin_panel.centery), 8)
        pygame.draw.circle(screen, (255, 245, 150), (coin_panel.x + 15, coin_panel.centery - 3), 3)
        coin_txt = r.fonts.stat.render(f"{g.coins} G", True, (255, 220, 80))
        screen.blit(coin_txt, (coin_panel.x + 34, coin_panel.y + 7))

        # Tabs — more styled
        tab_y = 62
        tab_w = 130
        tab_labels = [("Packs", "packs"), ("Singles", "singles"), ("Sell", "sell")]
        tab_icons  = ["◈", "◆", "⟳"]
        for i, (tab_name, tab_key) in enumerate(tab_labels):
            is_active = (self.tab == tab_key)
            tab_x = 50 + i * (tab_w + 14)
            tr = pygame.Rect(tab_x, tab_y, tab_w, 32)
            if is_active:
                draw_gradient_rect(screen, tr, (62, 48, 24), (42, 32, 14))
                pygame.draw.rect(screen, (210, 175, 80), tr, 1, border_radius=7)
                pygame.draw.line(screen, (210, 175, 80),
                                 (tr.x + 6, tr.bottom), (tr.right - 6, tr.bottom), 2)
            else:
                draw_rect_alpha(screen, (28, 22, 12, 120), tr, border_radius=7)
                pygame.draw.rect(screen, (80, 65, 35), tr, 1, border_radius=7)
            color = (255, 225, 125) if is_active else (130, 115, 85)
            ic = r.fonts.tiny.render(tab_icons[i], True, color)
            lbl = r.fonts.stat.render(tab_name, True, color)
            total_w = ic.get_width() + 4 + lbl.get_width()
            bx = tr.centerx - total_w // 2
            screen.blit(ic,  (bx, tr.y + 7))
            screen.blit(lbl, (bx + ic.get_width() + 4, tr.y + 7))

        items = self._get_items()

        # Scroll limits
        if self.index < self.scroll_offset:
            self.scroll_offset = self.index
        elif self.index >= self.scroll_offset + self.visible_items:
            self.scroll_offset = self.index - self.visible_items + 1

        start_y = 108
        row_h = 40
        list_w = SCREEN_WIDTH - 240  # leave right panel for card preview

        # Right-side card preview panel
        preview_panel_x = SCREEN_WIDTH - 195
        preview_panel_w = 175
        preview_panel = pygame.Rect(preview_panel_x, start_y, preview_panel_w, SCREEN_HEIGHT - start_y - 36)
        draw_rect_alpha(screen, (20, 14, 6, 160), preview_panel, border_radius=8)
        pygame.draw.rect(screen, (90, 70, 32), preview_panel, 1, border_radius=8)

        # Draw visible items
        visible_end = min(len(items), self.scroll_offset + self.visible_items)
        for i in range(self.scroll_offset, visible_end):
            item = items[i]
            iy = start_y + (i - self.scroll_offset) * row_h
            is_sel = (i == self.index)
            row_rect = pygame.Rect(32, iy, list_w, row_h - 3)

            if is_sel:
                pulse = (math.sin(t * 2.5) + 1) * 0.5
                draw_rect_alpha(screen, (255, 200, 60, int(12 + pulse * 14)),
                                (row_rect.x - 2, row_rect.y - 2, row_rect.w + 4, row_rect.h + 4),
                                border_radius=8)
                draw_gradient_rect(screen, row_rect, (52, 40, 20), (36, 28, 12))
                pygame.draw.rect(screen, (210, 175, 80), row_rect, 1, border_radius=6)
            else:
                draw_rect_alpha(screen, (28, 22, 10, 90), row_rect, border_radius=6)
                if i % 2 == 0:
                    draw_rect_alpha(screen, (255, 255, 255, 4), row_rect, border_radius=6)

            name_col = (255, 230, 175) if is_sel else (185, 170, 148)
            name_txt = r.fonts.normal.render(item["name"][:32], True, name_col)
            screen.blit(name_txt, (row_rect.x + 12, iy + 7))

            cost = item["cost"]
            if self.tab == "sell":
                cost_txt = r.fonts.stat.render(f"+ {cost} G", True, (200, 200, 50))
            else:
                can_afford = g.coins >= cost
                price_color = (100, 230, 100) if can_afford else (220, 70, 70)
                cost_txt = r.fonts.stat.render(f"{cost} G", True, price_color)
            screen.blit(cost_txt, (row_rect.right - cost_txt.get_width() - 10, iy + 9))

        if not items:
            empty = r.fonts.normal.render("Nothing available.", True, (160, 140, 100))
            screen.blit(empty, (SCREEN_WIDTH // 4 - empty.get_width() // 2, SCREEN_HEIGHT // 2))

        # Card preview in right panel
        if items and self.index < len(items) and "card" in items[self.index]:
            card = items[self.index]["card"]
            pw, ph = CARD_WIDTH, CARD_HEIGHT
            px = preview_panel.centerx - pw // 2
            py = preview_panel.y + 12
            r.draw_card(card, px, py, pw, ph, show_rarity=True)
            # Effect description
            if card.effects:
                eff_desc = card.effects[0].description or ""
                words = eff_desc.split()
                lines, line = [], []
                for w in words:
                    line.append(w)
                    if len(" ".join(line)) > 22:
                        lines.append(" ".join(line[:-1]))
                        line = [w]
                if line:
                    lines.append(" ".join(line))
                ey = py + ph + 8
                for ln in lines[:4]:
                    ls = r.fonts.tiny.render(ln, True, (175, 158, 125))
                    screen.blit(ls, (preview_panel.x + 6, ey))
                    ey += 12
        else:
            hint_s = r.fonts.tiny.render("Select a card", True, (120, 100, 60))
            screen.blit(hint_s, (preview_panel.centerx - hint_s.get_width() // 2, preview_panel.centery))

        # Scroll indicator
        if len(items) > self.visible_items:
            sb_x = list_w + 36
            sb_y, sb_h = start_y + 4, self.visible_items * row_h - 8
            draw_rect_alpha(screen, (50, 38, 16, 140), (sb_x, sb_y, 5, sb_h), border_radius=3)
            max_sc = max(1, len(items) - self.visible_items)
            knob_h = max(12, sb_h // max(len(items), 1))
            knob_y = sb_y + int((self.scroll_offset / max_sc) * (sb_h - knob_h))
            draw_rect_alpha(screen, (200, 170, 70, 220), (sb_x, knob_y, 5, knob_h), border_radius=3)

        # Footer hint
        action = "Sell" if self.tab == "sell" else "Buy"
        help_str = f"↑↓ Select  ←→ Tab  [A] {action}  [B] Leave"
        help_txt = r.fonts.tiny.render(help_str, True, (145, 125, 85))
        draw_rect_alpha(screen, (0, 0, 0, 90),
                        (28, SCREEN_HEIGHT - 25, help_txt.get_width() + 14, 16), border_radius=4)
        screen.blit(help_txt, (35, SCREEN_HEIGHT - 23))
