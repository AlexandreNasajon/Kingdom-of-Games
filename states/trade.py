import pygame
import random
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from cards import Rarity
from systems.sound_manager import SoundManager

_RARITY_ORDER = {Rarity.EPIC: 0, Rarity.RARE: 1, Rarity.COMMON: 2}

def _card_sort_key(c):
    return (_RARITY_ORDER.get(c.rarity, 9), c.cost, c.name)


def _card_value(card, economy=None):
    if economy:
        return economy.get_price(card.name)
    if card.rarity == Rarity.EPIC:
        return random.randint(100, 500)
    if card.rarity == Rarity.RARE:
        return random.randint(10, 50)
    return random.randint(1, 5)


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
            if choice == "Enter Tournament":
                g.states["tournament"]._phase = "lobby"
                g.state = STATE_TOURNAMENT
            elif choice == "Trade":
                g.state = STATE_TRADE
            elif choice == "Duel":
                g.start_match(opp_name=npc.name, is_npc=True, npc_ref=npc)
            elif choice == "Talk":
                g.dialogue_callback = None
                if npc.npc_type == "clerk":
                    if not g.quest_flags.get("registered"):
                        g.quest_flags["registered"] = True
                        g.dialogue_lines = list(npc.dialogue) if npc.dialogue else ["..."]
                    else:
                        alt = getattr(npc, "dialogue_registered", None)
                        g.dialogue_lines = list(alt) if alt else ["HOUSE CLERK: You're already registered. Good luck!"]
                else:
                    g.dialogue_lines = list(npc.dialogue) if npc.dialogue else ["..."]
                    # Prepend contextual guidance based on player state
                    guidance = self._get_guidance(g, npc)
                    if guidance:
                        g.dialogue_lines = guidance + g.dialogue_lines
                    if npc.npc_type == "traveler" and npc.inventory:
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
                        if hasattr(npc, "influence_targets") and npc.influence_targets:
                            target = npc.influence_targets[0]
                            if g.economy:
                                import random as _rnd
                                mult = _rnd.uniform(1.5, 5.0)
                                g.economy.apply_influencer(target, mult)
                            g.dialogue_lines.append(f"Hyped up: {target}!")
                g.state = STATE_DIALOGUE
            elif choice == "Leave":
                g.state = STATE_OVERWORLD
                g.current_interacting_npc = None

    def _get_options(self, npc):
        g = self.game
        opts = []
        has_cards = len(g.inventory) > 0
        if npc.npc_type == "tournament_keeper":
            opts.append("Enter Tournament")
        # Offer Trade whenever the NPC has cards AND the player has cards to swap
        if getattr(npc, "inventory", None) and has_cards:
            opts.append("Trade")
        # Offer Duel whenever the NPC has a deck
        if getattr(npc, "deck", None) and len(npc.deck) >= 10:
            opts.append("Duel")
        if npc.dialogue:
            opts.append("Talk")
        opts.append("Leave")
        return opts

    def _get_guidance(self, g, npc):
        """Return context-sensitive guidance lines to prepend to NPC dialogue."""
        has_cards = len(g.inventory) > 0
        has_deck_cards = any(len(d.cards) > 0 for d in g.decks) if g.decks else False

        if not has_cards and not g.quest_flags.get("shop_visited"):
            # Player has no cards yet — direct them to the shop
            if npc.npc_type in ("mentor", "guard", "traveler", "collector", "duelist"):
                return [
                    "Psst — you don't have any cards yet!",
                    "Head to the Bazaar tent in the south of the village.",
                    "The shopkeeper will give you starter packs for free.",
                ]
        elif has_cards and not has_deck_cards:
            # Player has cards but hasn't built a deck
            if npc.npc_type in ("mentor", "guard", "duelist"):
                return [
                    "You have cards but haven't built a deck yet.",
                    "Open the Menu and go to Decks to build one.",
                    "You need a deck before you can duel!",
                ]
        return []

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        npc = g.current_interacting_npc
        if not npc:
            return

        g.states["overworld"].draw()

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 4, 2, 85))
        screen.blit(overlay, (0, 0))

        rect = pygame.Rect(80, 90, SCREEN_WIDTH - 160, 390)
        draw_panel(screen, rect, border_radius=12)

        # Interior warm gradient
        inner_r = rect.inflate(-4, -4)
        draw_gradient_rect(screen, inner_r, (52, 36, 16), (26, 17, 8))

        # Header section
        header_rect = pygame.Rect(rect.x + 6, rect.y + 6, rect.width - 12, 46)
        draw_gradient_rect(screen, header_rect, (74, 52, 22), (50, 34, 14))
        pygame.draw.rect(screen, (195, 162, 72), header_rect, 1, border_radius=8)

        name_shadow = r.fonts.title.render(npc.name, True, (0, 0, 0))
        name_text = r.fonts.title.render(npc.name, True, (248, 222, 148))
        screen.blit(name_shadow, (rect.centerx - name_text.get_width() // 2 + 1, rect.y + 13))
        screen.blit(name_text, (rect.centerx - name_text.get_width() // 2, rect.y + 12))

        # Header separator with gem dots
        pygame.draw.line(screen, (170, 138, 58), (rect.x + 12, rect.y + 54), (rect.right - 12, rect.y + 54), 1)
        for gi in range(5):
            gx = rect.x + 12 + gi * (rect.width - 24) // 4
            pygame.draw.circle(screen, (190, 155, 68), (gx, rect.y + 54), 2)

        type_text = r.fonts.small.render(f"[ {npc.npc_type.replace('_', ' ').title()} ]", True, (185, 158, 105))
        screen.blit(type_text, (rect.centerx - type_text.get_width() // 2, rect.y + 60))

        if npc.dialogue:
            greet = npc.dialogue[0]
            greet_surf = r.fonts.small.render(greet[:60], True, (228, 210, 175))
            screen.blit(greet_surf, (rect.x + 24, rect.y + 86))

        options = self._get_options(npc)
        for i, opt in enumerate(options):
            oy = rect.y + 148 + i * 50
            is_sel = (i == self.index)
            btn_rect = pygame.Rect(rect.centerx - 100, oy, 200, 40)

            if is_sel:
                draw_gradient_rect(screen, btn_rect, (68, 50, 24), (46, 32, 14))
                pygame.draw.rect(screen, (210, 178, 82), btn_rect, 2, border_radius=8)
                color = (255, 228, 128)
                # Selection arrow
                ax = btn_rect.x + 10
                ay = btn_rect.centery
                pygame.draw.polygon(screen, (215, 182, 82),
                                    [(ax, ay - 5), (ax + 7, ay), (ax, ay + 5)])
            else:
                draw_rect_alpha(screen, (32, 22, 10, 150), btn_rect, border_radius=8)
                pygame.draw.rect(screen, (90, 72, 38), btn_rect, 1, border_radius=8)
                color = (175, 158, 122)

            txt = r.fonts.normal.render(opt, True, color)
            screen.blit(txt, (btn_rect.centerx - txt.get_width() // 2, oy + 8))


class TradeState:
    def __init__(self, game):
        self.game = game
        self.side = "npc"
        self.npc_cursor = 0
        self.player_cursor = 0
        self.npc_scroll = 0
        self.player_scroll = 0
        self.selected_npc_card = None
        self.selected_player_card = None
        self.confirm_mode = False

    def update(self, inp):
        g = self.game
        npc = g.current_interacting_npc
        if inp["cancel"]:
            if self.confirm_mode:
                self.confirm_mode = False
                return
            if self.selected_npc_card is not None or self.selected_player_card is not None:
                self.selected_npc_card = None
                self.selected_player_card = None
                return
            g.state = STATE_NPC_CHOICE
            pygame.time.wait(200)
            return

        if not npc:
            return

        npc_inv = sorted(npc.inventory, key=_card_sort_key)
        player_inv = sorted(g.inventory, key=_card_sort_key)
        cols = 3
        vis_rows = 2

        if self.confirm_mode:
            if inp["interact"]:
                self._do_trade(g, npc)
                self.confirm_mode = False
            return

        if inp.get("tab_left") or inp.get("tab_right"):
            self.side = "player" if self.side == "npc" else "npc"
            pygame.time.wait(120)
            return

        if inp["dx"] != 0 and inp["dy"] == 0:
            # Switch sides only when the cursor reaches the outer edge of the grid
            if self.side == "npc" and inp["dx"] > 0:
                cur_col = self.npc_cursor % cols
                at_edge = (cur_col >= cols - 1) or (len(npc_inv) == 0) or (self.npc_cursor >= len(npc_inv) - 1)
                if at_edge:
                    self.side = "player"
                    pygame.time.wait(120)
                    return
            elif self.side == "player" and inp["dx"] < 0:
                cur_col = self.player_cursor % cols
                at_edge = (cur_col == 0) or (len(player_inv) == 0)
                if at_edge:
                    self.side = "npc"
                    pygame.time.wait(120)
                    return

        if self.side == "npc":
            total = len(npc_inv)
            if inp["dx"] != 0:
                self.npc_cursor += inp["dx"]
            if inp["dy"] != 0:
                self.npc_cursor += inp["dy"] * cols
            self.npc_cursor = max(0, min(max(0, total - 1), self.npc_cursor))
            row = self.npc_cursor // cols
            if row < self.npc_scroll:
                self.npc_scroll = row
            elif row >= self.npc_scroll + vis_rows:
                self.npc_scroll = row - vis_rows + 1
        else:
            total = len(player_inv)
            if inp["dx"] != 0:
                self.player_cursor += inp["dx"]
            if inp["dy"] != 0:
                self.player_cursor += inp["dy"] * cols
            self.player_cursor = max(0, min(max(0, total - 1), self.player_cursor))
            row = self.player_cursor // cols
            if row < self.player_scroll:
                self.player_scroll = row
            elif row >= self.player_scroll + vis_rows:
                self.player_scroll = row - vis_rows + 1

        if inp["dx"] != 0 or inp["dy"] != 0:
            pygame.time.wait(100)

        if inp["interact"]:
            if self.side == "npc" and npc_inv and self.npc_cursor < len(npc_inv):
                self.selected_npc_card = npc_inv[self.npc_cursor]
            elif self.side == "player" and player_inv and self.player_cursor < len(player_inv):
                self.selected_player_card = player_inv[self.player_cursor]

            if self.selected_npc_card and self.selected_player_card:
                npc_val = _card_value(self.selected_npc_card, g.economy)
                player_val = _card_value(self.selected_player_card, g.economy)
                if abs(npc_val - player_val) <= 5:
                    self.confirm_mode = True
                else:
                    g.dialogue_callback = None
                    g.dialogue_lines = [
                        f"Values too different! ({npc_val} vs {player_val} coins)",
                        "Pick cards within 5 coins of each other.",
                    ]
                    g.state = STATE_DIALOGUE
                    self.selected_npc_card = None
                    self.selected_player_card = None
            pygame.time.wait(150)

    def _do_trade(self, g, npc):
        nc = self.selected_npc_card
        pc = self.selected_player_card
        if nc in npc.inventory and pc in g.inventory:
            npc.inventory.remove(nc)
            g.inventory.remove(pc)
            npc.inventory.append(pc)
            g.inventory.append(nc)
            if g.economy:
                g.economy.on_card_bought(nc.name)
        self.selected_npc_card = None
        self.selected_player_card = None

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        npc = g.current_interacting_npc

        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (48, 34, 14), (20, 13, 5))

        if not npc:
            return

        # Header bar
        draw_gradient_rect(screen, pygame.Rect(0, 0, SCREEN_WIDTH, 36), (68, 48, 22), (44, 30, 12))
        pygame.draw.line(screen, (175, 142, 62), (0, 35), (SCREEN_WIDTH, 35), 1)

        header_shadow = r.fonts.title.render(f"Trade: {npc.name}", True, (0, 0, 0))
        header = r.fonts.title.render(f"Trade: {npc.name}", True, (242, 218, 148))
        screen.blit(header_shadow, (21, 5))
        screen.blit(header, (20, 4))
        coins_txt = r.fonts.small.render(f"◈ {g.coins}g", True, (225, 192, 80))
        screen.blit(coins_txt, (SCREEN_WIDTH - 100, 10))

        margin = 8
        panel_w = (SCREEN_WIDTH - margin * 3) // 2
        top_y = 38
        panel_h = SCREEN_HEIGHT - top_y - 54

        left_rect = pygame.Rect(margin, top_y, panel_w, panel_h)
        right_rect = pygame.Rect(margin * 2 + panel_w, top_y, panel_w, panel_h)

        draw_rect_alpha(screen, (52, 36, 16, 160), left_rect, border_radius=6)
        draw_rect_alpha(screen, (36, 24, 10, 160), right_rect, border_radius=6)

        if self.side == "npc":
            pygame.draw.rect(screen, (210, 175, 80), left_rect, 2, border_radius=6)
            pygame.draw.rect(screen, (88, 70, 38), right_rect, 1, border_radius=6)
        else:
            pygame.draw.rect(screen, (88, 70, 38), left_rect, 1, border_radius=6)
            pygame.draw.rect(screen, (210, 175, 80), right_rect, 2, border_radius=6)

        lbl_l = r.fonts.small.render(f"⚔ {npc.name}'s Cards  [LB]", True,
                                     (255, 200, 100) if self.side == "npc" else (140, 118, 72))
        screen.blit(lbl_l, (left_rect.x + 6, left_rect.y + 2))
        lbl_r = r.fonts.small.render("◆ Your Cards  [RB]", True,
                                     (220, 195, 120) if self.side == "player" else (140, 118, 72))
        screen.blit(lbl_r, (right_rect.x + 6, right_rect.y + 2))

        cols = 3
        cw, ch = 78, 100
        gap = 8
        card_y = top_y + 22

        _npc_sorted = sorted(npc.inventory, key=_card_sort_key)
        _player_sorted = sorted(g.inventory, key=_card_sort_key)
        self._draw_grid(screen, r, _npc_sorted, self.npc_cursor if self.side == "npc" else -1,
                        left_rect.x + 6, card_y, panel_w - 12, cols, cw, ch, gap, self.npc_scroll, g.economy)
        self._draw_grid(screen, r, _player_sorted, self.player_cursor if self.side == "player" else -1,
                        right_rect.x + 6, card_y, panel_w - 12, cols, cw, ch, gap, self.player_scroll, g.economy)

        sel_card = None
        if self.side == "npc" and _npc_sorted and self.npc_cursor < len(_npc_sorted):
            sel_card = _npc_sorted[self.npc_cursor]
        elif self.side == "player" and _player_sorted and self.player_cursor < len(_player_sorted):
            sel_card = _player_sorted[self.player_cursor]

        info_y = SCREEN_HEIGHT - 52
        if sel_card:
            val = _card_value(sel_card, g.economy)
            info = f"{sel_card.name}  ·  {sel_card.rarity.name}  ·  Value: {val}g"
            surf = r.fonts.small.render(info, True, (228, 208, 165))
            draw_rect_alpha(screen, (22, 14, 6, 200), (4, info_y - 2, SCREEN_WIDTH - 8, 22), border_radius=4)
            pygame.draw.rect(screen, (120, 95, 45), (4, info_y - 2, SCREEN_WIDTH - 8, 22), 1, border_radius=4)
            screen.blit(surf, (10, info_y))

        npc_sel_txt = self.selected_npc_card.name if self.selected_npc_card else "---"
        player_sel_txt = self.selected_player_card.name if self.selected_player_card else "---"
        swap_line = f"Offer: [ {npc_sel_txt} ]   ↔   Give: [ {player_sel_txt} ]"
        swap_surf = r.fonts.small.render(swap_line, True, (210, 185, 120))
        draw_rect_alpha(screen, (18, 12, 5, 200), (4, info_y + 20, SCREEN_WIDTH - 8, 20), border_radius=4)
        pygame.draw.rect(screen, (100, 80, 36), (4, info_y + 20, SCREEN_WIDTH - 8, 20), 1, border_radius=4)
        screen.blit(swap_surf, (10, info_y + 20))

        if self.confirm_mode:
            self._draw_confirm(screen, r)

        hint = r.fonts.tiny.render("A: Select  |  B: Deselect / Back  |  LB / RB: Switch Side", True, (148, 125, 78))
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT - 14))

    def _draw_grid(self, screen, r, cards, cursor_idx, x0, y0, pw, cols, cw, ch, gap, scroll, economy):
        vis_rows = 2
        start_idx = scroll * cols
        grid_w = cols * cw + (cols - 1) * gap
        off_x = (pw - grid_w) // 2

        for row in range(vis_rows + 1):
            for col in range(cols):
                idx = start_idx + row * cols + col
                if idx >= len(cards):
                    continue
                card = cards[idx]
                cx = x0 + off_x + col * (cw + gap)
                cy = y0 + row * (ch + gap)
                is_hover = (idx == cursor_idx)

                is_npc_sel = (card is self.selected_npc_card)
                is_player_sel = (card is self.selected_player_card)

                r.draw_card(card, cx, cy, w=cw, h=ch, hover=is_hover)

                if is_npc_sel or is_player_sel:
                    sel_col = (255, 100, 60) if is_npc_sel else (60, 100, 255)
                    pygame.draw.rect(screen, sel_col, (cx - 3, cy - 3, cw + 6, ch + 6), 3, border_radius=8)
                    lbl = r.fonts.tiny.render("SELECTED", True, sel_col)
                    screen.blit(lbl, (cx + cw // 2 - lbl.get_width() // 2, cy + ch + 2))

                val = _card_value(card, economy)
                badge = r.fonts.tiny.render(f"{val}c", True, (255, 215, 0))
                bw = badge.get_width() + 4
                draw_rect_alpha(screen, (0, 0, 0, 180), (cx + cw - bw - 1, cy + 1, bw, 12), border_radius=3)
                screen.blit(badge, (cx + cw - bw + 1, cy + 1))

    def _draw_confirm(self, screen, r):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 5, 2, 170))
        screen.blit(overlay, (0, 0))

        popup_w, popup_h = 360, 150
        px = SCREEN_WIDTH // 2 - popup_w // 2
        py = SCREEN_HEIGHT // 2 - popup_h // 2
        draw_panel(screen, (px, py, popup_w, popup_h), border_radius=12)

        # Interior gradient
        draw_gradient_rect(screen, pygame.Rect(px + 4, py + 4, popup_w - 8, popup_h - 8),
                           (54, 38, 18), (28, 18, 8))

        # Header bar
        draw_gradient_rect(screen, pygame.Rect(px + 6, py + 6, popup_w - 12, 36),
                           (74, 52, 22), (50, 34, 14))
        pygame.draw.rect(screen, (195, 162, 72), (px + 6, py + 6, popup_w - 12, 36), 1, border_radius=6)

        nc, pc = self.selected_npc_card, self.selected_player_card
        economy = self.game.economy
        nv, pv = _card_value(nc, economy), _card_value(pc, economy)

        title_sh = r.fonts.normal.render("Confirm Trade?", True, (0, 0, 0))
        title = r.fonts.normal.render("Confirm Trade?", True, (248, 222, 148))
        screen.blit(title_sh, (px + popup_w // 2 - title.get_width() // 2 + 1, py + 13))
        screen.blit(title, (px + popup_w // 2 - title.get_width() // 2, py + 12))

        pygame.draw.line(screen, (160, 130, 58), (px + 14, py + 44), (px + popup_w - 14, py + 44), 1)

        line1 = r.fonts.small.render(f"Give away:  {pc.name}  ({pv}g)", True, (220, 160, 100))
        line2 = r.fonts.small.render(f"Receive:      {nc.name}  ({nv}g)", True, (160, 220, 140))
        screen.blit(line1, (px + 20, py + 52))
        screen.blit(line2, (px + 20, py + 74))

        hint = r.fonts.small.render("[A] Confirm   [B] Cancel", True, (205, 182, 118))
        screen.blit(hint, (px + popup_w // 2 - hint.get_width() // 2, py + 112))


class PackOpenState:
    COLS = 5
    GAP = 14

    def __init__(self, game):
        self.game = game
        self.pack_cursor = 0
        self.zoom_mode = False
        self._sound = SoundManager()
        self._opened_sound_played = False

    # ------------------------------------------------------------------
    # Layout helpers
    # ------------------------------------------------------------------

    def _grid_params(self, n):
        """Return (cols, rows, card_w, card_h, sx, sy) that fit the screen."""
        cols = self.COLS
        rows = (n + cols - 1) // cols
        gap = self.GAP

        # Fit width
        avail_w = SCREEN_WIDTH - 40
        card_w = (avail_w - (cols - 1) * gap) // cols
        card_h = round(card_w * CARD_HEIGHT / CARD_WIDTH)

        # Clamp height: reserve top 72 px for title+counter, bottom 40 px for hints
        header_h = 72
        footer_h = 40
        avail_h = SCREEN_HEIGHT - header_h - footer_h
        max_card_h = (avail_h - (rows - 1) * gap) // rows
        if card_h > max_card_h:
            card_h = max_card_h
            card_w = round(card_h * CARD_WIDTH / CARD_HEIGHT)

        total_w = cols * card_w + (cols - 1) * gap
        total_h = rows * card_h + (rows - 1) * gap
        sx = (SCREEN_WIDTH - total_w) // 2
        sy = header_h + (avail_h - total_h) // 2

        return cols, rows, card_w, card_h, sx, sy

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def update(self, inp):
        g = self.game
        if not g.current_pack:
            g.state = STATE_OVERWORLD
            self._opened_sound_played = False
            return

        # Play pack-open sparkle sound once per pack
        if not self._opened_sound_played:
            self._sound.play("collect")
            self._opened_sound_played = True

        n = len(g.current_pack)
        cols = self.COLS
        rows = (n + cols - 1) // cols

        dx, dy = inp["dx"], inp["dy"]

        if self.zoom_mode:
            # Navigate cards in zoom; any confirm/cancel exits zoom
            if dx != 0:
                self.pack_cursor = (self.pack_cursor + dx) % n
            elif dy != 0:
                cur_row = self.pack_cursor // cols
                cur_col = self.pack_cursor % cols
                new_row = (cur_row + dy) % rows
                new_i = new_row * cols + cur_col
                if new_i >= n:
                    new_i = n - 1
                self.pack_cursor = new_i
            elif inp["interact"] or inp["cancel"]:
                self.zoom_mode = False
        else:
            # Grid navigation
            if dx != 0:
                new_i = self.pack_cursor + dx
                self.pack_cursor = max(0, min(n - 1, new_i))
            elif dy != 0:
                cur_row = self.pack_cursor // cols
                cur_col = self.pack_cursor % cols
                new_row = max(0, min(rows - 1, cur_row + dy))
                new_i = new_row * cols + cur_col
                if new_i >= n:
                    new_i = n - 1
                self.pack_cursor = new_i
            elif inp["interact"]:
                self.zoom_mode = True
            elif inp["cancel"]:
                g.state = STATE_OVERWORLD

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        cards = g.current_pack
        if not cards:
            return

        n = len(cards)
        cols, rows, card_w, card_h, sx, sy = self._grid_params(n)
        gap = self.GAP

        # Background — desert dusk
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (44, 30, 12), (18, 11, 4))

        # Header bar
        draw_gradient_rect(screen, pygame.Rect(0, 0, SCREEN_WIDTH, 66), (68, 48, 22), (42, 28, 10))
        pygame.draw.line(screen, (178, 144, 62), (0, 65), (SCREEN_WIDTH, 65), 1)

        # Title
        header_sh = r.fonts.title.render("PACK OPENED!", True, (0, 0, 0))
        header = r.fonts.title.render("PACK OPENED!", True, (255, 220, 80))
        screen.blit(header_sh, (SCREEN_WIDTH // 2 - header.get_width() // 2 + 1, 9))
        screen.blit(header, (SCREEN_WIDTH // 2 - header.get_width() // 2, 8))

        # Card counter
        counter = r.fonts.small.render(
            f"Card {self.pack_cursor + 1} / {n}", True, (205, 185, 135)
        )
        screen.blit(counter, (SCREEN_WIDTH // 2 - counter.get_width() // 2, 42))

        # Grid
        for i, card in enumerate(cards):
            row = i // cols
            col = i % cols
            x = sx + col * (card_w + gap)
            y = sy + row * (card_h + gap)
            is_cursor = (i == self.pack_cursor)

            # Gold glow behind cursor card
            if is_cursor:
                glow = pygame.Surface((card_w + 10, card_h + 10), pygame.SRCALPHA)
                pygame.draw.rect(glow, (255, 215, 0, 100), glow.get_rect(), border_radius=8)
                screen.blit(glow, (x - 5, y - 5))

            r.draw_card(card, x, y, card_w, card_h, hover=is_cursor, show_rarity=True)

        # Zoom overlay
        if self.zoom_mode and self.pack_cursor < n:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 195))
            screen.blit(overlay, (0, 0))

            big_w = int(CARD_WIDTH * 2.1)
            big_h = int(CARD_HEIGHT * 2.1)
            bx = SCREEN_WIDTH // 2 - big_w // 2
            by = SCREEN_HEIGHT // 2 - big_h // 2
            r.draw_card(cards[self.pack_cursor], bx, by, big_w, big_h, show_rarity=True)

            # Navigation arrows
            if self.pack_cursor > 0:
                al = r.fonts.title.render("◄", True, (255, 215, 0))
                screen.blit(al, (bx - al.get_width() - 12,
                                 by + big_h // 2 - al.get_height() // 2))
            if self.pack_cursor < n - 1:
                ar = r.fonts.title.render("►", True, (255, 215, 0))
                screen.blit(ar, (bx + big_w + 12,
                                 by + big_h // 2 - ar.get_height() // 2))

            hint_text = "◄/► Navigate   |   A / B  Close"
        else:
            hint_text = "D-Pad: Browse   |   A: Zoom   |   B: Done"

        hint = r.fonts.small.render(hint_text, True, (165, 142, 92))
        draw_rect_alpha(screen, (0, 0, 0, 130),
                        (SCREEN_WIDTH // 2 - hint.get_width() // 2 - 10, SCREEN_HEIGHT - 32,
                         hint.get_width() + 20, 20), border_radius=5)
        screen.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, SCREEN_HEIGHT - 28))
