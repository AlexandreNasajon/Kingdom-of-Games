import pygame
import math
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from systems.tournament_data import (
    LEAGUES, LEAGUE_ORDER, get_league, get_next_league, calculate_prize
)

# ── Per-league tournament opponent names ───────────────────────────────────
_LEAGUE_OPPONENTS = {
    "Bronze":       ["Desert Scout",    "Dune Raider",      "Sand Warden"],
    "Silver":       ["Silver Fox",      "Silver Viper",     "Silver Champion"],
    "Gold":         ["Gold Knight",     "Gold Mage",        "Gold Master"],
    "Platinum":     ["Platinum Hunter", "Platinum Sage",    "Platinum Lord"],
    "Diamond":      ["Diamond Blade",   "Diamond Oracle",   "Diamond Emperor"],
    "Kingdom Crown":["Crown Paladin",   "Crown Sovereign",  "Crown King"],
}

# Internal phase constants
_PHASE_LOBBY       = "lobby"        # entry screen
_PHASE_INTER_ROUND = "inter_round"  # between matches
_PHASE_WIN         = "win"          # tournament won
_PHASE_LOSS        = "loss"         # eliminated


class TournamentState:
    """
    3-round sequential tournament.  Each round is a real MatchState duel.
    Flow:
        LOBBY  → player pays → start_tournament_match()
        MATCH  → result stored in g.tournament_last_result
        INTER_ROUND → if rounds remain and won: next match
                    → if all 3 done and majority won: WIN phase
                    → if lost any round: LOSS phase
        WIN / LOSS → press A → back to overworld
    """

    def __init__(self, game):
        self.game = game
        self._phase = _PHASE_LOBBY
        self._confirm_timer = 0     # small delay before accepting input after a match
        self._result_seen = False   # True once we've started displaying a round result

    # ── public entry point ────────────────────────────────────────────────

    def update(self, inp):
        g = self.game

        # Detect a fresh round result arriving (new result not yet shown to player)
        if g.tournament_active and g.tournament_last_result is not None and not self._result_seen:
            self._phase = _PHASE_INTER_ROUND
            self._confirm_timer = 0
            self._result_seen = True

        if self._phase == _PHASE_LOBBY:
            self._update_lobby(inp)
        elif self._phase == _PHASE_INTER_ROUND:
            self._update_inter_round(inp)
        elif self._phase in (_PHASE_WIN, _PHASE_LOSS):
            self._update_result(inp)

    def draw(self):
        if self._phase == _PHASE_LOBBY:
            self._draw_lobby()
        elif self._phase == _PHASE_INTER_ROUND:
            self._draw_inter_round()
        elif self._phase == _PHASE_WIN:
            self._draw_win()
        elif self._phase == _PHASE_LOSS:
            self._draw_loss()

    # ── LOBBY ─────────────────────────────────────────────────────────────

    def _update_lobby(self, inp):
        g = self.game
        if inp["cancel"]:
            g.state = STATE_OVERWORLD
            pygame.time.wait(200)
        elif inp["interact"]:
            league = get_league(g.current_league)
            if not league:
                return
            if g.coins < league["fee"]:
                g.dialogue_lines = [f"Not enough coins! Entry fee: {league['fee']} G"]
                g.state = STATE_DIALOGUE
                return
            if not g.decks or not g.decks[g.active_deck_index].cards:
                g.dialogue_lines = ["You need a deck with cards to enter!"]
                g.state = STATE_DIALOGUE
                return
            # Deduct fee and begin tournament
            g.coins -= league["fee"]
            g.tournament_active = True
            g.tournament_round = 1
            g.tournament_wins = 0
            g.tournament_last_result = None
            g.tournament_opponents = list(
                _LEAGUE_OPPONENTS.get(g.current_league,
                                      ["Round 1 Fighter", "Round 2 Champion", "Grand Finalist"])
            )
            g.tournament_prize = calculate_prize(g.current_league, 1)
            self._result_seen = False
            g.start_tournament_match()
            pygame.time.wait(200)

    def _draw_lobby(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        league = get_league(g.current_league)

        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (12, 8, 20), (22, 14, 10))

        # Trophy circle
        cx = SCREEN_WIDTH // 2
        ticks = pygame.time.get_ticks()
        glow = int(80 + 40 * math.sin(ticks / 600.0))
        draw_rect_alpha(screen, (200, 160, 0, glow), (cx - 55, 60, 110, 110), border_radius=55)
        pygame.draw.circle(screen, (220, 170, 0), (cx, 115), 48)
        pygame.draw.circle(screen, (180, 130, 0), (cx, 115), 40)
        league_letter = r.fonts.title.render(g.current_league[0], True, (255, 240, 200))
        screen.blit(league_letter, (cx - league_letter.get_width() // 2,
                                    115 - league_letter.get_height() // 2))

        title = r.fonts.title.render("HOUSE OF GLORY", True, (218, 190, 120))
        screen.blit(title, (cx - title.get_width() // 2, 20))

        panel_rect = pygame.Rect(60, 190, SCREEN_WIDTH - 120, 270)
        draw_panel(screen, panel_rect, border_radius=10)

        y = panel_rect.y + 20
        def _line(text, color, font=None):
            nonlocal y
            f = font or r.fonts.normal
            s = f.render(text, True, color)
            screen.blit(s, (cx - s.get_width() // 2, y))
            y += 32

        _line(f"League: {g.current_league}", COLOR_HIGHLIGHT)
        _line("3-Round Tournament", (200, 200, 200), r.fonts.small)
        y += 8

        if league:
            can_afford = g.coins >= league["fee"]
            fee_col = (80, 220, 80) if can_afford else (200, 60, 60)
            _line(f"Entry Fee:  {league['fee']} G", fee_col)
            prize = calculate_prize(g.current_league, 1)
            _line(f"1st Prize:  {prize} G", (255, 215, 0))

        y += 8
        # Opponent preview
        opp_list = _LEAGUE_OPPONENTS.get(g.current_league, ["?", "?", "?"])
        opp_str = "  vs  ".join(opp_list[:3])
        _line(opp_str, (180, 160, 130), r.fonts.small)

        y += 16
        can_enter = league and g.coins >= league["fee"] and bool(
            g.decks and g.decks[g.active_deck_index].cards)
        pulse = (math.sin(ticks / 350.0) + 1) * 0.5
        btn_col = (int(80 + pulse * 120), int(200 + pulse * 55), int(80 + pulse * 120)) if can_enter else (80, 80, 80)
        _line("[A] Enter Tournament" if can_enter else "[A] (Need deck + coins)", btn_col)

        coins_txt = r.fonts.normal.render(f"Coins: {g.coins} G", True, (255, 215, 0))
        screen.blit(coins_txt, (cx - coins_txt.get_width() // 2, panel_rect.bottom + 18))

        esc = r.fonts.small.render("[B] Leave", True, COLOR_TEXT_DIM)
        screen.blit(esc, (cx - esc.get_width() // 2, SCREEN_HEIGHT - 35))

        # League ladder on left
        self._draw_league_ladder(screen, r)

    # ── INTER-ROUND ───────────────────────────────────────────────────────

    def _update_inter_round(self, inp):
        g = self.game
        self._confirm_timer += 1
        if self._confirm_timer < 40:
            return   # brief pause before accepting input

        if not (inp["interact"] or inp["cancel"]):
            return

        result = g.tournament_last_result
        g.tournament_last_result = None
        self._result_seen = False   # ready to detect next round's result

        if result == "win":
            g.tournament_wins += 1

        if result == "loss":
            # Eliminated
            g.tournament_active = False
            self._phase = _PHASE_LOSS
            return

        if g.tournament_round >= 3:
            # All 3 rounds finished and won → tournament victory
            prize = g.tournament_prize
            g.coins += prize
            g.tournament_won_league = g.current_league   # save before advancing
            next_league = get_next_league(g.current_league)
            if next_league:
                g.current_league = next_league
            g.tournament_rank += 1
            if g.economy and g.decks and g.decks[g.active_deck_index].cards:
                league_data = get_league(g.current_league)
                deck_cards = g.decks[g.active_deck_index].cards
                g.economy.on_tournament_won(league_data, deck_cards, [])
            g.tournament_active = False
            self._phase = _PHASE_WIN
            return

        # Advance to next round
        g.tournament_round += 1
        self._confirm_timer = 0
        g.start_tournament_match()
        pygame.time.wait(200)

    def _draw_inter_round(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        ticks = pygame.time.get_ticks()

        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (8, 6, 18), (18, 10, 8))

        cx = SCREEN_WIDTH // 2
        title = r.fonts.title.render("TOURNAMENT", True, (218, 190, 120))
        screen.blit(title, (cx - title.get_width() // 2, 25))

        # Round pip indicators
        pip_y = 80
        pip_spacing = 60
        pip_start = cx - (3 - 1) * pip_spacing // 2
        for i in range(3):
            px = pip_start + i * pip_spacing
            rnd = i + 1
            if rnd < g.tournament_round:
                col = (0, 200, 0)
                pygame.draw.circle(screen, col, (px, pip_y), 14)
                check = r.fonts.small.render("W", True, (255, 255, 255))
                screen.blit(check, (px - check.get_width() // 2, pip_y - check.get_height() // 2))
            elif rnd == g.tournament_round:
                pulse = (math.sin(ticks / 300.0) + 1) * 0.5
                col = (int(200 + pulse * 55), int(200 + pulse * 15), 0)
                pygame.draw.circle(screen, col, (px, pip_y), 14)
                n = r.fonts.small.render(str(rnd), True, (255, 255, 255))
                screen.blit(n, (px - n.get_width() // 2, pip_y - n.get_height() // 2))
            else:
                pygame.draw.circle(screen, (60, 60, 60), (px, pip_y), 14)
                n = r.fonts.small.render(str(rnd), True, (120, 120, 120))
                screen.blit(n, (px - n.get_width() // 2, pip_y - n.get_height() // 2))
            if i < 2:
                line_col = (0, 200, 0) if rnd < g.tournament_round else (60, 60, 60)
                pygame.draw.line(screen, line_col, (px + 15, pip_y), (px + pip_spacing - 15, pip_y), 2)

        # Result panel
        panel = pygame.Rect(60, 115, SCREEN_WIDTH - 120, 200)
        draw_panel(screen, panel, border_radius=10)

        result = g.tournament_last_result
        opp_idx = g.tournament_round - 1
        opp_name = (g.tournament_opponents[opp_idx]
                    if 0 <= opp_idx < len(g.tournament_opponents)
                    else f"Round {g.tournament_round} Opponent")

        if result == "win":
            res_col = (80, 240, 80)
            res_text = "VICTORY!"
        else:
            res_col = (240, 80, 80)
            res_text = "DEFEAT"

        res_surf = r.fonts.title.render(res_text, True, res_col)
        screen.blit(res_surf, (cx - res_surf.get_width() // 2, panel.y + 20))

        vs_line = r.fonts.normal.render(
            f"Round {g.tournament_round}  vs  {opp_name}", True, (200, 185, 155))
        screen.blit(vs_line, (cx - vs_line.get_width() // 2, panel.y + 75))

        wins_surf = r.fonts.normal.render(
            f"Wins: {g.tournament_wins + (1 if result == 'win' else 0)}  /  Round {g.tournament_round} of 3",
            True, (180, 160, 130))
        screen.blit(wins_surf, (cx - wins_surf.get_width() // 2, panel.y + 115))

        # Next action hint
        if self._confirm_timer >= 40:
            if result == "win" and g.tournament_round < 3:
                hint = "[A] Continue to Round " + str(g.tournament_round + 1)
            elif result == "win" and g.tournament_round >= 3:
                hint = "[A] Claim Trophy!"
            else:
                hint = "[A] Leave Tournament"
            pulse = (math.sin(ticks / 400.0) + 1) * 0.5
            hint_col = (int(180 + pulse * 75), int(220 + pulse * 35), int(100 + pulse * 80))
            hint_surf = r.fonts.normal.render(hint, True, hint_col)
            screen.blit(hint_surf, (cx - hint_surf.get_width() // 2, panel.bottom + 30))

    # ── FINAL RESULT (WIN) ────────────────────────────────────────────────

    def _update_result(self, inp):
        g = self.game
        if inp["interact"] or inp["cancel"]:
            self._phase = _PHASE_LOBBY
            g.state = STATE_OVERWORLD
            pygame.time.wait(200)

    def _draw_win(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        ticks = pygame.time.get_ticks()
        cx = SCREEN_WIDTH // 2

        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (10, 20, 5), (30, 50, 10))

        # Animated trophy
        bob = math.sin(ticks / 500.0) * 5
        glow = int(100 + 80 * math.sin(ticks / 400.0))
        draw_rect_alpha(screen, (255, 215, 0, glow), (cx - 65, int(70 + bob) - 10, 130, 130), border_radius=65)
        pygame.draw.circle(screen, (255, 215, 0), (cx, int(130 + bob)), 55)
        pygame.draw.circle(screen, (180, 130, 0), (cx, int(130 + bob)), 44)
        trophy = r.fonts.large_title.render("1st", True, (255, 255, 200))
        screen.blit(trophy, (cx - trophy.get_width() // 2,
                              int(130 + bob) - trophy.get_height() // 2))

        title = r.fonts.large_title.render("CHAMPION!", True, (255, 220, 80))
        screen.blit(title, (cx - title.get_width() // 2, 210))

        won_league = g.tournament_won_league or g.current_league
        sub = r.fonts.normal.render(
            f"{won_league} Trophy Earned!", True, (200, 200, 100))
        screen.blit(sub, (cx - sub.get_width() // 2, 265))

        prize_surf = r.fonts.normal.render(
            f"Prize: {g.tournament_prize} G  •  Rank: {g.tournament_rank}", True, (255, 215, 0))
        screen.blit(prize_surf, (cx - prize_surf.get_width() // 2, 305))

        # Show promotion only if actually advanced
        if g.tournament_won_league and g.current_league != g.tournament_won_league:
            promo = r.fonts.small.render(
                f"Promoted from {g.tournament_won_league} to {g.current_league}!", True, (100, 220, 100))
            screen.blit(promo, (cx - promo.get_width() // 2, 345))

        pulse = (math.sin(ticks / 350.0) + 1) * 0.5
        cont_col = (int(150 + pulse * 105), int(210 + pulse * 45), int(100 + pulse * 80))
        cont = r.fonts.normal.render("[A] Return to World", True, cont_col)
        screen.blit(cont, (cx - cont.get_width() // 2, SCREEN_HEIGHT - 50))

    def _draw_loss(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        ticks = pygame.time.get_ticks()
        cx = SCREEN_WIDTH // 2

        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (20, 5, 5), (10, 2, 2))

        title = r.fonts.large_title.render("ELIMINATED", True, (200, 60, 60))
        screen.blit(title, (cx - title.get_width() // 2, 140))

        sub = r.fonts.normal.render(
            f"Round {g.tournament_round}  —  {g.tournament_wins} win(s)", True, (170, 130, 130))
        screen.blit(sub, (cx - sub.get_width() // 2, 210))

        msg = r.fonts.normal.render(
            "Train harder and try again.", True, (150, 130, 120))
        screen.blit(msg, (cx - msg.get_width() // 2, 260))

        pulse = (math.sin(ticks / 400.0) + 1) * 0.5
        cont_col = (int(150 + pulse * 80), int(100 + pulse * 40), int(100 + pulse * 40))
        cont = r.fonts.normal.render("[A] Return to World", True, cont_col)
        screen.blit(cont, (cx - cont.get_width() // 2, SCREEN_HEIGHT - 50))

    # ── Helpers ───────────────────────────────────────────────────────────

    def _draw_league_ladder(self, screen, r):
        g = self.game
        try:
            idx_current = LEAGUE_ORDER.index(g.current_league)
        except ValueError:
            idx_current = 0
        y = SCREEN_HEIGHT - 22 - len(LEAGUE_ORDER) * 16
        for i, lname in enumerate(LEAGUE_ORDER):
            if i < idx_current:
                col = (0, 180, 0)
                marker = "+"
            elif i == idx_current:
                col = (255, 215, 0)
                marker = ">"
            else:
                col = (60, 60, 60)
                marker = "-"
            dot = r.fonts.tiny.render(f"{marker} {lname}", True, col)
            screen.blit(dot, (18, y + i * 16))


# ── Legacy stub kept so existing imports don't break ─────────────────────
class BattleSimState:
    """Replaced by real 3-round TournamentState.  Kept as no-op stub."""
    def __init__(self, game):
        self.game = game

    def update(self, inp):
        self.game.state = STATE_TOURNAMENT

    def draw(self):
        pass
