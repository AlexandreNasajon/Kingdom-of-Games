import pygame
import math
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from systems.pack_system import generate_pack
from cards import Rarity


class ShopState:
    def __init__(self, game):
        self.game = game
        self.index = 0
        self.tab = "packs"
        self.anim_timer = 0

    def update(self, inp):
        g = self.game
        self.anim_timer += 1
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
            pygame.time.wait(120)

        if inp["dx"] != 0 or inp.get("tab_left") or inp.get("tab_right"):
            self.tab = "singles" if self.tab == "packs" else "packs"
            self.index = 0
            pygame.time.wait(200)

        if inp["interact"] and items:
            item = items[self.index]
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
                    if item.get("promo"):
                        from systems.pack_system import get_random_card
                        promo = get_random_card(Rarity.EPIC)
                        all_cards.append(promo)
                        g.inventory.append(promo)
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
            return [
                {"name": "Regular Pack (10 cards)", "cost": 5, "pack_type": "regular", "count": 1},
                {"name": "24 Regular Packs + Promo", "cost": 120, "pack_type": "regular", "count": 24, "promo": True},
                {"name": "Premium Pack (5 cards)", "cost": 100, "pack_type": "premium", "count": 1},
                {"name": "20 Premium Packs + Promo", "cost": 2000, "pack_type": "premium", "count": 20, "promo": True},
            ]
        else:
            items = []
            for npc in g.npcs:
                if npc.npc_type in ("merchant", "shop_vendor"):
                    for card in npc.inventory[:10]:
                        price = g.economy.get_price(card.name) if g.economy else 10
                        items.append({"name": f"{card.name} ({card.rarity.name})", "cost": price, "card": card})
                    g._shop_npc = npc
                    break
            return items

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        t = self.anim_timer / 60.0

        screen.fill((15, 12, 8))
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (25, 20, 14), (12, 10, 6))

        main_rect = pygame.Rect(20, 15, SCREEN_WIDTH - 40, SCREEN_HEIGHT - 30)
        draw_panel(screen, main_rect, border_radius=10)

        title_txt = r.fonts.title.render("DESERT BAZAAR", True, (218, 190, 120))
        title_shadow = r.fonts.title.render("DESERT BAZAAR", True, (0, 0, 0))
        tx = SCREEN_WIDTH // 2 - title_txt.get_width() // 2
        screen.blit(title_shadow, (tx + 1, 27))
        screen.blit(title_txt, (tx, 26))

        coin_panel = pygame.Rect(SCREEN_WIDTH - 170, 22, 130, 28)
        draw_rect_alpha(screen, (0, 0, 0, 120), coin_panel, border_radius=14)
        pygame.draw.circle(screen, (255, 215, 0), (coin_panel.x + 16, coin_panel.centery), 8)
        pygame.draw.circle(screen, (218, 180, 0), (coin_panel.x + 16, coin_panel.centery), 8, 1)
        coin_txt = r.fonts.stat.render(str(g.coins), True, (255, 215, 0))
        screen.blit(coin_txt, (coin_panel.x + 30, coin_panel.y + 4))

        tab_y = 60
        tab_w = 120
        for i, tab_name in enumerate(["Packs", "Singles"]):
            is_active = (self.tab == tab_name.lower())
            tab_x = 60 + i * (tab_w + 20)
            tr = pygame.Rect(tab_x, tab_y, tab_w, 30)

            if is_active:
                draw_rect_alpha(screen, (50, 40, 30, 200), tr, border_radius=6)
                pygame.draw.rect(screen, (200, 170, 80), tr, 1, border_radius=6)
                pygame.draw.line(screen, (200, 170, 80), (tr.x + 4, tr.bottom - 1), (tr.right - 4, tr.bottom - 1), 2)
            else:
                draw_rect_alpha(screen, (30, 25, 20, 100), tr, border_radius=6)

            color = (255, 220, 120) if is_active else (120, 110, 90)
            txt = r.fonts.stat.render(tab_name, True, color)
            screen.blit(txt, (tr.centerx - txt.get_width() // 2, tr.y + 6))

        items = self._get_items()
        start_y = 105
        row_h = 42
        list_w = SCREEN_WIDTH - 80

        for i, item in enumerate(items):
            iy = start_y + i * row_h
            is_sel = (i == self.index)

            row_rect = pygame.Rect(40, iy, list_w, row_h - 4)
            if is_sel:
                pulse = (math.sin(t * 2.5) + 1) * 0.5
                draw_rect_alpha(screen, (255, 200, 60, int(10 + pulse * 12)),
                                (row_rect.x - 2, row_rect.y - 2, row_rect.w + 4, row_rect.h + 4),
                                border_radius=8)
                draw_rect_alpha(screen, (40, 35, 28, 180), row_rect, border_radius=6)
                pygame.draw.rect(screen, (200, 170, 80), row_rect, 1, border_radius=6)
            else:
                draw_rect_alpha(screen, (25, 22, 18, 100), row_rect, border_radius=6)

            name_col = (255, 230, 180) if is_sel else (180, 170, 150)
            name_txt = r.fonts.normal.render(item["name"], True, name_col)
            screen.blit(name_txt, (row_rect.x + 15, iy + 6))

            cost = item["cost"]
            can_afford = g.coins >= cost
            price_color = (80, 220, 80) if can_afford else (200, 60, 60)
            cost_txt = r.fonts.stat.render(f"{cost} G", True, price_color)
            screen.blit(cost_txt, (row_rect.right - cost_txt.get_width() - 15, iy + 9))

        if items and self.index < len(items) and "card" in items[self.index]:
            card = items[self.index]["card"]
            preview_x = SCREEN_WIDTH - CARD_WIDTH - 40
            preview_y = SCREEN_HEIGHT - CARD_HEIGHT - 50
            r.draw_card(card, preview_x, preview_y, show_rarity=True)

        help_txt = r.fonts.tiny.render("Up/Down: Select | Left/Right: Tab | Enter: Buy | Esc: Leave", True, (100, 90, 70))
        draw_rect_alpha(screen, (0, 0, 0, 80), (30, SCREEN_HEIGHT - 24, help_txt.get_width() + 12, 16), border_radius=4)
        screen.blit(help_txt, (36, SCREEN_HEIGHT - 22))
