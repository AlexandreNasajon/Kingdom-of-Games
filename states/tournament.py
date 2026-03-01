import pygame
import random
import math
from states.state import State
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from cards import ALL_CARDS
from systems.pack_system import generate_pack

# Tournament Settings
LEAGUE_ORDER = ["Bronze", "Silver", "Gold", "Platinum", "Diamond", "Kingdom Crown"]

LEAGUES = {
    "Bronze": {
        "fee": 10, "players": 8, "prize": 100,
        "raise": {"common": 0.50, "rare": 0.40, "epic": 0.10},
        "lower": {"common": -0.05, "rare": -0.04, "epic": -0.01}
    },
    "Silver": {
        "fee": 20, "players": 8, "prize": 200,
        "raise": {"common": 1.00, "rare": 0.80, "epic": 0.20},
        "lower": {"common": -0.10, "rare": -0.08, "epic": -0.02}
    },
    "Gold": {
        "fee": 50, "players": 16, "prize": 1000,
        "raise": {"common": 2.00, "rare": 1.60, "epic": 0.40},
        "lower": {"common": -0.20, "rare": -0.16, "epic": -0.04}
    },
    "Platinum": {
        "fee": 100, "players": 16, "prize": 2000,
        "raise": {"common": 5.00, "rare": 4.00, "epic": 1.00},
        "lower": {"common": -0.50, "rare": -0.40, "epic": -0.10}
    },
    "Diamond": {
        "fee": 200, "players": 32, "prize": 8000,
        "raise": {"common": 10.00, "rare": 8.00, "epic": 2.00},
        "lower": {"common": -1.00, "rare": -0.80, "epic": -0.20}
    },
    "Kingdom Crown": {
        "fee": 10000, "players": 64, "prize": "The Crown",
        "raise": {"common": 20.00, "rare": 15.00, "epic": 5.00},
        "lower": {"common": -2.00, "rare": -1.00, "epic": -0.50}
    }
}


class TournamentState(State):
    def __init__(self, game):
        super().__init__(game)
        self.in_lobby = True
        self.active_league = None
        self.participants = []
        self.bracket = []
        self.current_round_idx = 0
        self.winner = None
        self.player_eliminated = False
        self.simulating = False

        self.message = ""
        self.msg_timer = 0          # in frames (60 = 1 sec)
        self.selected_league_idx = 0
        self._frame_timer = 0

    # ── lifecycle ──────────────────────────────────────────────────────────────

    def enter(self):
        if self.game.tournament_active:
            self.check_match_result()
        else:
            self.in_lobby = True
            self.active_league = None
            self.bracket = []
            self.participants = []

    def exit(self):
        pass

    # ── update / input ─────────────────────────────────────────────────────────

    def update(self, inp):
        self._frame_timer += UI_SPEED_MULTIPLIER

        # Frame-based message timer
        if self.msg_timer > 0:
            self.msg_timer -= 1
            if self.msg_timer <= 0:
                self.message = ""

        if self.in_lobby:
            self._update_lobby(inp)
        else:
            self._update_bracket(inp)

    def _update_lobby(self, inp):
        if inp["cancel"]:
            self.game.state = STATE_OVERWORLD
            pygame.time.wait(150)
            return

        n = len(LEAGUE_ORDER)
        if inp["dy"] != 0:
            self.selected_league_idx = (self.selected_league_idx + inp["dy"]) % n
            pygame.time.wait(120)
            return

        if inp["interact"]:
            league_name = LEAGUE_ORDER[self.selected_league_idx]
            self.enter_league(league_name)
            pygame.time.wait(150)

    def _update_bracket(self, inp):
        if inp["cancel"]:
            if self.winner is not None or self.player_eliminated:
                self._return_to_overworld()
            pygame.time.wait(150)
            return

        if inp["interact"]:
            if self.winner is not None or self.player_eliminated:
                self._return_to_overworld()
            else:
                self._try_start_or_advance()
            pygame.time.wait(150)

    def _return_to_overworld(self):
        g = self.game
        g.tournament_active = False
        g.state = STATE_OVERWORLD

    def _try_start_or_advance(self):
        if self.current_round_idx >= len(self.bracket):
            return
        matches = self.bracket[self.current_round_idx]
        player_match = None
        for m in matches:
            if (m["p1"] == 0 or m["p2"] == 0) and m["winner"] is None:
                player_match = m
                break

        if player_match:
            opp_id = player_match["p2"] if player_match["p1"] == 0 else player_match["p1"]
            opp_data = self.participants[opp_id]

            player_deck = []
            if self.game.decks and 0 <= self.game.active_deck_index < len(self.game.decks):
                player_deck = self.game.decks[self.game.active_deck_index].cards

            match_state = self.game.states.get("match")
            if match_state:
                match_state.start_match(
                    player_deck_templates=player_deck,
                    opp_name=opp_data["name"],
                    is_npc=True,
                    npc_ref=None,
                    opponent_deck=opp_data["deck"]
                )
            self.game.tournament_active = True
            self.game.state = STATE_MATCH
        else:
            self.advance_round()

    # ── game logic ─────────────────────────────────────────────────────────────

    def generate_ai_deck(self, league_name):
        deck = []
        if league_name == "Bronze":
            deck = generate_pack("regular") + generate_pack("regular")
        elif league_name == "Silver":
            deck = generate_pack("regular") * 3
        elif league_name == "Gold":
            deck = generate_pack("regular") * 2 + generate_pack("premium")
        elif league_name == "Platinum":
            deck = generate_pack("regular") * 2 + generate_pack("premium") * 2
        elif league_name == "Diamond":
            deck = generate_pack("regular") + generate_pack("premium") * 4
        elif league_name == "Kingdom Crown":
            deck = generate_pack("premium") * 6
        else:
            deck = generate_pack("regular") * 2

        if self.game.meta_cards and len(deck) > 0:
            num_replacements = min(len(deck), len(deck) // 5)
            for _ in range(num_replacements):
                meta_name = random.choice(self.game.meta_cards)
                card = next((c for c in ALL_CARDS if c.name == meta_name), None)
                if card:
                    deck[random.randint(0, len(deck) - 1)] = card

        return deck

    def enter_league(self, league_name):
        if league_name not in self.game.unlocked_leagues:
            self.message = "League Locked!"
            self.msg_timer = 120
            return

        data = LEAGUES[league_name]
        fee = data["fee"]

        if self.game.coins < fee:
            self.message = f"Not enough coins! Need {fee}."
            self.msg_timer = 120
            return

        self.game.coins -= fee
        self.active_league = league_name
        self.in_lobby = False
        self.player_eliminated = False
        self.winner = None
        self.current_round_idx = 0

        self.participants = []
        player_deck = []
        if self.game.decks and 0 <= self.game.active_deck_index < len(self.game.decks):
            player_deck = self.game.decks[self.game.active_deck_index].cards

        self.participants.append({"id": 0, "name": "Player", "deck": player_deck, "is_player": True})

        for i in range(1, data["players"]):
            self.participants.append({
                "id": i,
                "name": f"Duelist {i}",
                "deck": self.generate_ai_deck(league_name),
                "is_player": False
            })

        self.generate_bracket()

    def generate_bracket(self):
        self.bracket = []
        current_ids = [p["id"] for p in self.participants]
        random.shuffle(current_ids)

        matches = []
        for i in range(0, len(current_ids), 2):
            p1 = current_ids[i]
            if i + 1 < len(current_ids):
                p2 = current_ids[i + 1]
                matches.append({"p1": p1, "p2": p2, "winner": None})

        self.bracket.append(matches)

    def check_match_result(self):
        if self.current_round_idx >= len(self.bracket):
            return
        matches = self.bracket[self.current_round_idx]
        player_match = None
        for m in matches:
            if m["p1"] == 0 or m["p2"] == 0:
                player_match = m
                break

        if player_match:
            last_result = getattr(self.game, "tournament_last_result", None)
            if last_result == "win":
                player_match["winner"] = 0
                self.message = "Victory!"
            else:
                opp_id = player_match["p2"] if player_match["p1"] == 0 else player_match["p1"]
                player_match["winner"] = opp_id
                self.player_eliminated = True
                self.message = "Defeat!"

            self.msg_timer = 120
            self.advance_round()

    def advance_round(self):
        if self.current_round_idx >= len(self.bracket):
            return
        matches = self.bracket[self.current_round_idx]
        winners = []

        for m in matches:
            if m["winner"] is None:
                if m["p1"] != 0 and m["p2"] != 0:
                    m["winner"] = random.choice([m["p1"], m["p2"]])
            if m["winner"] is not None:
                winners.append(m["winner"])

        if len(winners) == len(matches):
            if len(winners) == 1:
                self.winner = winners[0]
                self.end_tournament()
            else:
                next_matches = []
                for i in range(0, len(winners), 2):
                    if i + 1 < len(winners):
                        next_matches.append({"p1": winners[i], "p2": winners[i + 1], "winner": None})

                self.bracket.append(next_matches)
                self.current_round_idx += 1

                if self.player_eliminated:
                    self.advance_round()

    def end_tournament(self):
        g = self.game
        g.tournament_active = False

        data = LEAGUES[self.active_league]
        prize_pool = data["players"] * data["fee"]
        reward = 0
        result_lines = []

        if self.winner == 0:
            reward = int(prize_pool * 0.60)
            result_lines = [
                f"You are the Champion of the {self.active_league} League!",
                f"The crowd roars your name across the desert sands.",
                f"You receive {reward} gold coins as your prize.",
            ]
            self.message = f"Champion! Won {reward}g"
            self.msg_timer = 180

            try:
                idx = LEAGUE_ORDER.index(self.active_league)
                if idx + 1 < len(LEAGUE_ORDER):
                    next_league = LEAGUE_ORDER[idx + 1]
                    if next_league not in g.unlocked_leagues:
                        g.unlocked_leagues.append(next_league)
                        result_lines.append(f"The {next_league} League has been unlocked!")
            except ValueError:
                pass

            if self.active_league == "Kingdom Crown":
                g.expansion_released = True
                result_lines.append("You have claimed the Kingdom Crown. Legends will sing of this day.")

        elif self.player_eliminated:
            last_round = self.bracket[-1]
            is_runner_up = any(m["p1"] == 0 or m["p2"] == 0 for m in last_round)

            if is_runner_up:
                reward = int(prize_pool * 0.30)
                result_lines = [
                    f"You reached the final of the {self.active_league} League.",
                    "A valiant effort — the desert remembers your courage.",
                    f"You receive {reward} gold coins as runner-up.",
                ]
                self.message = f"Runner-up! Won {reward}g"
            elif len(self.bracket) >= 2:
                semi_round = self.bracket[-2]
                is_semi = any(m["p1"] == 0 or m["p2"] == 0 for m in semi_round)
                if is_semi:
                    reward = int(prize_pool * 0.10)
                    result_lines = [
                        "You fought well and reached the top four.",
                        f"The {self.active_league} League was no easy trial.",
                        f"You receive {reward} gold coins for your performance.",
                    ]
                    self.message = f"Top 4! Won {reward}g"
                else:
                    result_lines = [
                        "You have been eliminated from the tournament.",
                        "The desert is harsh — return stronger.",
                    ]
                    self.message = "Eliminated."
            else:
                result_lines = [
                    "You have been eliminated from the tournament.",
                    "Train harder and challenge again when you are ready.",
                ]
                self.message = "Eliminated."

            self.msg_timer = 180

        if reward > 0:
            g.coins += reward

        # Transition to overworld via dialogue
        if result_lines:
            g.dialogue_callback = None
            g.dialogue_lines = result_lines
            g.state = STATE_DIALOGUE
        else:
            g.state = STATE_OVERWORLD

        # Price changes
        net_changes = {}
        active_changes = self.get_tournament_changes(self.active_league, self.winner, self.bracket)
        for name, pct in active_changes.items():
            net_changes[name] = net_changes.get(name, 0.0) + pct

        for lname in LEAGUES:
            if lname == self.active_league:
                continue
            sim_changes = self.get_simulated_changes(lname)
            for name, pct in sim_changes.items():
                net_changes[name] = net_changes.get(name, 0.0) + pct

        if self.game.economy:
            self.game.economy.apply_net_price_changes(net_changes)

        # Update meta
        if self.winner is not None and self.winner < len(self.participants):
            winning_deck = self.participants[self.winner]["deck"]
            winning_names = [c.name for c in winning_deck]
            self.game.meta_cards.extend(winning_names)
            if len(self.game.meta_cards) > 200:
                self.game.meta_cards = self.game.meta_cards[-200:]

    def get_tournament_changes(self, league_name, winner_id, bracket_data):
        if winner_id is None or winner_id >= len(self.participants):
            return {}
        winning_deck = self.participants[winner_id]["deck"]
        losing_decks = []

        all_ids = set(p["id"] for p in self.participants)
        num_p = len(self.participants)

        if num_p <= 8:
            if bracket_data:
                r1 = bracket_data[0]
                for m in r1:
                    if m["winner"] is not None:
                        loser = m["p1"] if m["winner"] == m["p2"] else m["p2"]
                        losing_decks.append(self.participants[loser]["deck"])
        else:
            qf_idx = max(0, len(bracket_data) - 3)
            if qf_idx < len(bracket_data):
                qf_matches = bracket_data[qf_idx]
                top_8_ids = set()
                for m in qf_matches:
                    top_8_ids.add(m["p1"])
                    top_8_ids.add(m["p2"])
                for pid in all_ids:
                    if pid not in top_8_ids:
                        losing_decks.append(self.participants[pid]["deck"])

        if self.game.economy:
            return self.game.economy.calculate_tournament_changes(LEAGUES[league_name], winning_deck, losing_decks)
        return {}

    def get_simulated_changes(self, league_name):
        data = LEAGUES[league_name]
        num_players = data["players"]
        decks = [self.generate_ai_deck(league_name) for _ in range(num_players)]
        winner_idx = random.randint(0, num_players - 1)
        winning_deck = decks[winner_idx]

        num_losers = num_players // 2 if num_players <= 8 else num_players - 8
        loser_indices = [i for i in range(num_players) if i != winner_idx]
        random.shuffle(loser_indices)
        losing_decks = [decks[i] for i in loser_indices[:num_losers]]

        if self.game.economy:
            return self.game.economy.calculate_tournament_changes(data, winning_deck, losing_decks)
        return {}

    # ── draw ───────────────────────────────────────────────────────────────────

    def draw(self):
        screen = self.game.screen
        # Desert dusk background
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (46, 32, 12), (18, 11, 4))

        if self.in_lobby:
            self._draw_lobby(screen)
        else:
            self._draw_bracket(screen)

    def _draw_lobby(self, screen):
        r = self.game.renderer
        _t = self._frame_timer / 60.0

        # Header bar
        header_h = 64
        draw_gradient_rect(screen, pygame.Rect(0, 0, SCREEN_WIDTH, header_h), (72, 50, 20), (44, 30, 12))
        pygame.draw.line(screen, (188, 152, 66), (0, header_h - 1), (SCREEN_WIDTH, header_h - 1), 2)
        # Gem dots on header separator
        for gi in range(11):
            gx = int(SCREEN_WIDTH * (gi + 0.5) / 11)
            pulse = (math.sin(_t * 0.85 + gi * 0.65) + 1) * 0.5
            gc = int(145 + pulse * 58)
            pygame.draw.circle(screen, (gc, int(gc * 0.72), 35), (gx, header_h - 1), 3)

        # Title
        title_sh = r.fonts.title.render("House of Glory", True, (0, 0, 0))
        title = r.fonts.title.render("House of Glory", True, (255, 220, 80))
        screen.blit(title_sh, (SCREEN_WIDTH // 2 - title.get_width() // 2 + 1, 15))
        screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 14))

        # Hint
        hint = r.fonts.tiny.render("▲ ▼ Navigate   [A] Enter   [B] Back", True, (148, 122, 72))
        screen.blit(hint, (SCREEN_WIDTH - hint.get_width() - 12, 20))

        # Coin display
        coin_s = r.fonts.small.render(f"◈ {self.game.coins}g", True, (225, 192, 78))
        screen.blit(coin_s, (14, 20))

        y = header_h + 10
        for i, name in enumerate(LEAGUE_ORDER):
            unlocked = name in self.game.unlocked_leagues
            is_sel = (i == self.selected_league_idx)
            data = LEAGUES[name]

            row_rect = pygame.Rect(14, y, SCREEN_WIDTH - 28, 48)

            if is_sel:
                draw_gradient_rect(screen, row_rect, (68, 50, 22), (44, 30, 12))
                pygame.draw.rect(screen, (212, 178, 80), row_rect, 2, border_radius=6)
                # Selection arrow
                pygame.draw.polygon(screen, (218, 185, 82),
                                    [(26, y + 24 - 6), (34, y + 24), (26, y + 24 + 6)])
            else:
                if unlocked:
                    draw_rect_alpha(screen, (32, 22, 10, 175), row_rect, border_radius=6)
                    pygame.draw.rect(screen, (88, 70, 38), row_rect, 1, border_radius=6)
                else:
                    draw_rect_alpha(screen, (22, 15, 8, 140), row_rect, border_radius=6)
                    pygame.draw.rect(screen, (55, 44, 24), row_rect, 1, border_radius=6)

            text_col = (255, 228, 110) if is_sel else ((210, 188, 138) if unlocked else (88, 72, 44))
            dim_col  = (195, 168, 98) if is_sel else ((160, 142, 100) if unlocked else (65, 52, 32))

            prize_str = str(data["prize"]) + ("g" if isinstance(data["prize"], int) else "")
            name_surf = r.fonts.normal.render(f"{name} League", True, text_col)
            screen.blit(name_surf, (38, y + 6))

            meta_str = f"Entry: {data['fee']}g   ·   Players: {data['players']}   ·   Prize: {prize_str}"
            meta_surf = r.fonts.small.render(meta_str, True, dim_col)
            screen.blit(meta_surf, (38, y + 28))

            if not unlocked:
                lock = r.fonts.small.render("🔒 LOCKED", True, (140, 60, 50))
                screen.blit(lock, (SCREEN_WIDTH - lock.get_width() - 28, y + 14))

            y += 56

        if self.message:
            msg_col = (255, 95, 80) if "Locked" in self.message or "enough" in self.message else (100, 230, 110)
            msg_shadow = r.fonts.normal.render(self.message, True, (0, 0, 0))
            msg_s = r.fonts.normal.render(self.message, True, msg_col)
            draw_rect_alpha(screen, (0, 0, 0, 140),
                            (SCREEN_WIDTH // 2 - msg_s.get_width() // 2 - 10, SCREEN_HEIGHT - 34,
                             msg_s.get_width() + 20, 24), border_radius=6)
            screen.blit(msg_shadow, (SCREEN_WIDTH // 2 - msg_s.get_width() // 2 + 1, SCREEN_HEIGHT - 31))
            screen.blit(msg_s, (SCREEN_WIDTH // 2 - msg_s.get_width() // 2, SCREEN_HEIGHT - 32))

    def _draw_bracket(self, screen):
        r = self.game.renderer

        # Header bar
        header_h = 46
        draw_gradient_rect(screen, pygame.Rect(0, 0, SCREEN_WIDTH, header_h), (68, 48, 22), (40, 28, 10))
        pygame.draw.line(screen, (175, 142, 62), (0, header_h - 1), (SCREEN_WIDTH, header_h - 1), 1)

        title_text = f"{self.active_league} League  —  Round {self.current_round_idx + 1}"
        title_sh = r.fonts.normal.render(title_text, True, (0, 0, 0))
        title = r.fonts.normal.render(title_text, True, (242, 218, 148))
        screen.blit(title_sh, (SCREEN_WIDTH // 2 - title.get_width() // 2 + 1, 11))
        screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 10))

        coin_s = r.fonts.small.render(f"◈ {self.game.coins}g", True, (225, 192, 78))
        screen.blit(coin_s, (14, 14))

        if self.current_round_idx < len(self.bracket):
            matches = self.bracket[self.current_round_idx]
            y = header_h + 8
            row_h = 30
            max_visible = (SCREEN_HEIGHT - 110) // row_h

            for idx, m in enumerate(matches[:max_visible]):
                p1_name = self.participants[m["p1"]]["name"]
                p2_name = self.participants[m["p2"]]["name"]
                is_player_match = (m["p1"] == 0 or m["p2"] == 0)

                # Row background
                row_rect = pygame.Rect(10, y, SCREEN_WIDTH - 20, row_h - 2)
                if is_player_match and m["winner"] is None:
                    draw_rect_alpha(screen, (60, 44, 18, 180), row_rect, border_radius=5)
                    pygame.draw.rect(screen, (188, 155, 62), row_rect, 1, border_radius=5)
                else:
                    draw_rect_alpha(screen, (28, 19, 8, 140) if idx % 2 == 0 else (22, 14, 5, 140),
                                    row_rect, border_radius=4)

                if m["winner"] is not None:
                    c1 = (100, 220, 100) if m["winner"] == m["p1"] else (110, 85, 55)
                    c2 = (100, 220, 100) if m["winner"] == m["p2"] else (110, 85, 55)
                elif is_player_match:
                    c1 = c2 = (248, 222, 148)
                else:
                    c1 = c2 = (190, 172, 138)

                n1 = r.fonts.small.render(p1_name, True, c1)
                n2 = r.fonts.small.render(p2_name, True, c2)
                vs = r.fonts.small.render("  vs  ", True, (145, 118, 70))

                cx = 22
                screen.blit(n1, (cx, y + 6))
                cx += n1.get_width()
                screen.blit(vs, (cx, y + 6))
                cx += vs.get_width()
                screen.blit(n2, (cx, y + 6))

                if m["winner"] is not None:
                    w_name = self.participants[m["winner"]]["name"]
                    w_s = r.fonts.small.render(f"✦ {w_name}", True, (225, 195, 80))
                    screen.blit(w_s, (SCREEN_WIDTH - w_s.get_width() - 22, y + 6))

                y += row_h

            # Start Match / Advance button
            if not self.winner and not self.player_eliminated:
                has_match = any(
                    (m["p1"] == 0 or m["p2"] == 0) and m["winner"] is None
                    for m in matches
                )
                if has_match:
                    btn_y = SCREEN_HEIGHT - 54
                    draw_gradient_rect(screen, pygame.Rect(SCREEN_WIDTH // 2 - 130, btn_y, 260, 38),
                                       (55, 88, 22), (30, 55, 12))
                    pygame.draw.rect(screen, (120, 210, 80),
                                     (SCREEN_WIDTH // 2 - 130, btn_y, 260, 38), 2, border_radius=8)
                    btn_s = r.fonts.normal.render("⚔ START MATCH  [A]", True, (175, 240, 120))
                    screen.blit(btn_s, (SCREEN_WIDTH // 2 - btn_s.get_width() // 2, btn_y + 9))
                else:
                    adv_rect = pygame.Rect(SCREEN_WIDTH // 2 - 110, SCREEN_HEIGHT - 50, 220, 34)
                    draw_rect_alpha(screen, (44, 34, 14, 200), adv_rect, border_radius=6)
                    pygame.draw.rect(screen, (185, 155, 62), adv_rect, 1, border_radius=6)
                    adv_s = r.fonts.small.render("Advance Round  [A]", True, (215, 188, 110))
                    screen.blit(adv_s, (SCREEN_WIDTH // 2 - adv_s.get_width() // 2, SCREEN_HEIGHT - 44))

        if self.winner is not None:
            w_name = self.participants[self.winner]["name"]
            # Champion banner
            banner_rect = pygame.Rect(SCREEN_WIDTH // 2 - 230, SCREEN_HEIGHT // 2 - 40, 460, 80)
            draw_gradient_rect(screen, banner_rect, (80, 58, 20), (48, 34, 10))
            pygame.draw.rect(screen, (230, 195, 72), banner_rect, 2, border_radius=10)
            champ_sh = r.fonts.title.render(f"Champion: {w_name}", True, (0, 0, 0))
            champ_s = r.fonts.title.render(f"Champion: {w_name}", True, (255, 225, 80))
            screen.blit(champ_sh, (SCREEN_WIDTH // 2 - champ_s.get_width() // 2 + 1, SCREEN_HEIGHT // 2 - 26))
            screen.blit(champ_s, (SCREEN_WIDTH // 2 - champ_s.get_width() // 2, SCREEN_HEIGHT // 2 - 28))
            cont_s = r.fonts.small.render("[A] or [B] to return", True, (185, 162, 108))
            screen.blit(cont_s, (SCREEN_WIDTH // 2 - cont_s.get_width() // 2, SCREEN_HEIGHT // 2 + 22))

        if self.message:
            is_good = "Victory" in self.message or "Champion" in self.message or "Won" in self.message or "Top" in self.message or "Runner" in self.message
            msg_col = (100, 228, 110) if is_good else (255, 95, 80)
            msg_shadow = r.fonts.normal.render(self.message, True, (0, 0, 0))
            msg_s = r.fonts.normal.render(self.message, True, msg_col)
            draw_rect_alpha(screen, (0, 0, 0, 150),
                            (SCREEN_WIDTH // 2 - msg_s.get_width() // 2 - 10, SCREEN_HEIGHT - 34,
                             msg_s.get_width() + 20, 24), border_radius=6)
            screen.blit(msg_shadow, (SCREEN_WIDTH // 2 - msg_s.get_width() // 2 + 1, SCREEN_HEIGHT - 31))
            screen.blit(msg_s, (SCREEN_WIDTH // 2 - msg_s.get_width() // 2, SCREEN_HEIGHT - 32))
