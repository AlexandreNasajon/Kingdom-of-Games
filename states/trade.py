import pygame
from core.constants import *
from core.renderer import draw_rect_alpha
from cards import Rarity


class NPCChoiceState:
    def __init__(self, game):
        self.game = game
        self.index = 0

    def update(self, inp):
        g = self.game
        npc = g.current_interacting_npc
        if not npc:
            g.state = STATE_OVERWORLD
            return

        if inp["cancel"]:
            g.state = STATE_OVERWORLD
            g.current_interacting_npc = None
            return

        options = self._get_options(npc)
        if inp["dy"] != 0:
            self.index += inp["dy"]
            if self.index < 0:
                self.index = len(options) - 1
            if self.index >= len(options):
                self.index = 0
            pygame.time.wait(150)

        if inp["interact"] and options:
            choice = options[self.index]
            if choice == "Trade":
                g.state = STATE_TRADE
                g.trade_cursor = 0
            elif choice == "Duel":
                g.start_match(opp_name=npc.name, is_npc=True, npc_ref=npc)
            elif choice == "Talk":
                g.dialogue_lines = list(npc.dialogue)
                g.state = STATE_DIALOGUE
                if npc.npc_type == "clerk" and not g.quest_flags.get("registered"):
                    g.quest_flags["registered"] = True
                elif npc.npc_type == "traveler" and npc.inventory:
                    card = npc.inventory.pop(0)
                    g.inventory.append(card)
                    g.dialogue_lines.append(f"Received: {card.name}!")
                elif npc.npc_type == "collector" and not g.quest_flags.get("heard_philosophy"):
                    g.quest_flags["heard_philosophy"] = True
                    g.dialogue_lines.append("Old Samir donated his collection to you!")
                    for card in npc.inventory:
                        g.inventory.append(card)
                    npc.inventory.clear()
                elif npc.npc_type == "influencer":
                    if npc.influence_targets:
                        target = npc.influence_targets[0]
                        if g.economy:
                            import random
                            mult = random.uniform(1.5, 5.0)
                            g.economy.apply_influencer(target, mult)
                        g.dialogue_lines.append(f"Lord Vex hyped up: {target}!")
            elif choice == "Leave":
                g.state = STATE_OVERWORLD
                g.current_interacting_npc = None
            pygame.time.wait(200)

    def _get_options(self, npc):
        options = ["Talk"]
        if npc.npc_type in ("merchant", "traveler", "collector"):
            options.append("Trade")
        if npc.npc_type not in ("guard", "clerk", "influencer"):
            options.append("Duel")
        options.append("Leave")
        return options

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        npc = g.current_interacting_npc
        if not npc:
            return

        g.states["overworld"].draw()

        rect = pygame.Rect(100, 120, SCREEN_WIDTH - 200, 360)
        draw_rect_alpha(screen, COLOR_UI_PANEL, rect)
        pygame.draw.rect(screen, COLOR_UI_BORDER, rect, 2)

        name_text = r.fonts.title.render(npc.name, True, COLOR_HIGHLIGHT)
        screen.blit(name_text, (rect.centerx - name_text.get_width() // 2, rect.y + 20))

        type_text = r.fonts.small.render(f"[{npc.npc_type.title()}]", True, COLOR_TEXT_DIM)
        screen.blit(type_text, (rect.centerx - type_text.get_width() // 2, rect.y + 60))

        if npc.dialogue:
            greet = r.fonts.small.render(npc.dialogue[0], True, COLOR_TEXT)
            screen.blit(greet, (rect.x + 30, rect.y + 100))

        options = self._get_options(npc)
        for i, opt in enumerate(options):
            y = rect.y + 160 + i * 45
            color = COLOR_HIGHLIGHT if i == self.index else COLOR_TEXT_DIM
            opt_surf = r.fonts.normal.render(opt, True, color)
            screen.blit(opt_surf, (rect.centerx - opt_surf.get_width() // 2, y))
            if i == self.index:
                pygame.draw.circle(screen, COLOR_HIGHLIGHT, (rect.centerx - opt_surf.get_width() // 2 - 15, y + 12), 4)


class TradeState:
    def __init__(self, game):
        self.game = game
        self.cursor = 0

    def update(self, inp):
        g = self.game
        npc = g.current_interacting_npc
        if inp["cancel"]:
            g.state = STATE_NPC_CHOICE
            pygame.time.wait(200)
            return
        if not npc or not npc.inventory:
            return

        cols = 5
        if inp["dx"] != 0:
            self.cursor += inp["dx"]
        if inp["dy"] != 0:
            self.cursor += inp["dy"] * cols
        self.cursor = max(0, min(len(npc.inventory) - 1, self.cursor))
        if inp["dx"] != 0 or inp["dy"] != 0:
            pygame.time.wait(150)

        if inp["interact"]:
            card = npc.inventory[self.cursor]
            cost = g.economy.get_price(card.name) if g.economy else (50 if card.rarity == Rarity.EPIC else (25 if card.rarity == Rarity.RARE else 10))
            if g.coins >= cost:
                g.coins -= cost
                g.inventory.append(card)
                if g.economy:
                    g.economy.on_card_bought(card.name)
                npc.inventory.pop(self.cursor)
                if self.cursor >= len(npc.inventory):
                    self.cursor = max(0, len(npc.inventory) - 1)
            pygame.time.wait(200)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        npc = g.current_interacting_npc

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        screen.blit(overlay, (0, 0))

        if not npc:
            return

        header = r.fonts.title.render(f"Trading with {npc.name}", True, COLOR_TEXT)
        screen.blit(header, (30, 20))
        coins_text = r.fonts.normal.render(f"Your Coins: {g.coins}", True, (255, 215, 0))
        screen.blit(coins_text, (SCREEN_WIDTH - 200, 30))

        help_text = r.fonts.small.render("Arrows: Select | Enter: Buy | Esc: Back", True, COLOR_TEXT_DIM)
        screen.blit(help_text, (30, SCREEN_HEIGHT - 30))

        card_w, card_h = CARD_WIDTH, CARD_HEIGHT
        gap_x, gap_y = 20, 20
        cols = 5
        start_x, start_y = 50, 80

        if not npc.inventory:
            empty = r.fonts.normal.render("No items available", True, COLOR_TEXT_DIM)
            screen.blit(empty, (SCREEN_WIDTH // 2 - empty.get_width() // 2, SCREEN_HEIGHT // 2))
            return

        for i, card in enumerate(npc.inventory):
            col = i % cols
            row = i // cols
            x = start_x + col * (card_w + gap_x)
            y = start_y + row * (card_h + gap_y)
            hover = (i == self.cursor)
            r.draw_card(card, x, y, card_w, card_h)
            if hover:
                r.draw_selection_aura(x, y, card_w, card_h)
            cost = g.economy.get_price(card.name) if g.economy else 10
            price_color = (255, 215, 0) if g.coins >= cost else (200, 50, 50)
            price_bg = pygame.Rect(x + card_w // 2 - 30, y + card_h - 25, 60, 20)
            pygame.draw.rect(screen, (0, 0, 0), price_bg)
            price_surf = r.fonts.small.render(f"{cost} G", True, price_color)
            screen.blit(price_surf, (price_bg.centerx - price_surf.get_width() // 2, price_bg.centery - price_surf.get_height() // 2))


class PackOpeningState:
    def __init__(self, game):
        self.game = game

    def update(self, inp):
        g = self.game
        if g.pack_zoomed:
            if inp["cancel"] or inp["interact"]:
                g.pack_zoomed = False
                pygame.time.wait(200)
        else:
            if inp["dx"] != 0:
                g.pack_selected_index += inp["dx"]
                count = len(g.current_pack)
                if g.pack_selected_index < 0:
                    g.pack_selected_index = count - 1
                if g.pack_selected_index >= count:
                    g.pack_selected_index = 0
                pygame.time.wait(150)
            if inp["interact"]:
                g.pack_zoomed = True
                pygame.time.wait(200)
            elif inp["cancel"]:
                g.state = STATE_OVERWORLD
                return

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        screen.fill(COLOR_BG)

        title = r.fonts.title.render("PACK OPENING", True, COLOR_TEXT)
        screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 30))

        card_w, card_h = CARD_WIDTH, CARD_HEIGHT
        gap_x, gap_y = 20, 20
        cols = 5
        total = len(g.current_pack)
        rows = (total + cols - 1) // cols
        grid_w = min(total, cols) * card_w + (min(total, cols) - 1) * gap_x
        start_x = (SCREEN_WIDTH - grid_w) // 2
        start_y = (SCREEN_HEIGHT - rows * (card_h + gap_y)) // 2 + 10

        for i, card in enumerate(g.current_pack):
            row = i // cols
            col = i % cols
            x = start_x + col * (card_w + gap_x)
            y = start_y + row * (card_h + gap_y)
            r.draw_card(card, x, y, card_w, card_h)
            if i == g.pack_selected_index and not g.pack_zoomed:
                r.draw_selection_aura(x, y, card_w, card_h)

        if not g.pack_zoomed:
            instr = r.fonts.small.render("Arrows: Select | Enter: Zoom | Esc: Done", True, COLOR_TEXT_DIM)
            screen.blit(instr, (SCREEN_WIDTH // 2 - instr.get_width() // 2, SCREEN_HEIGHT - 30))

        if g.pack_zoomed and 0 <= g.pack_selected_index < total:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 200))
            screen.blit(overlay, (0, 0))
            card = g.current_pack[g.pack_selected_index]
            zoom = 2.5
            zw, zh = int(card_w * zoom), int(card_h * zoom)
            zx = (SCREEN_WIDTH - zw) // 2
            zy = (SCREEN_HEIGHT - zh) // 2
            temp = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
            r.draw_card(card, 0, 0, card_w, card_h, surface=temp, show_rarity=True)
            zoomed = pygame.transform.smoothscale(temp, (zw, zh))
            screen.blit(zoomed, (zx, zy))
            close_txt = r.fonts.small.render("Press Enter or Esc to Close", True, COLOR_TEXT)
            screen.blit(close_txt, (SCREEN_WIDTH // 2 - close_txt.get_width() // 2, zy + zh + 20))
