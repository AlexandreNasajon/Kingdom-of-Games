import pygame
import random
from core.constants import *
from core.renderer import draw_rect_alpha
from systems.tournament_data import LEAGUES, LEAGUE_ORDER, get_league, get_next_league, calculate_prize


class TournamentState:
    def __init__(self, game):
        self.game = game

    def update(self, inp):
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
            g.coins -= league["fee"]
            g.start_match(opp_name=f"{g.current_league} Champion")
            pygame.time.wait(200)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        screen.fill(COLOR_BG)

        title = r.fonts.title.render("HOUSE OF GLORY", True, COLOR_TEXT)
        screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 30))

        league = get_league(g.current_league)
        if not league:
            return

        pygame.draw.circle(screen, (255, 215, 0), (SCREEN_WIDTH // 2, 150), 50)
        pygame.draw.circle(screen, (200, 150, 0), (SCREEN_WIDTH // 2, 150), 40)
        trophy_text = r.fonts.title.render(g.current_league[0], True, (255, 255, 255))
        screen.blit(trophy_text, (SCREEN_WIDTH // 2 - trophy_text.get_width() // 2, 150 - trophy_text.get_height() // 2))

        rank_text = r.fonts.normal.render(f"League: {g.current_league}", True, COLOR_HIGHLIGHT)
        screen.blit(rank_text, (SCREEN_WIDTH // 2 - rank_text.get_width() // 2, 220))

        fee_text = r.fonts.small.render(f"Entry Fee: {league['fee']} G", True, COLOR_TEXT)
        screen.blit(fee_text, (SCREEN_WIDTH // 2 - fee_text.get_width() // 2, 260))

        players_text = r.fonts.small.render(f"Players: {league['players']}", True, COLOR_TEXT)
        screen.blit(players_text, (SCREEN_WIDTH // 2 - players_text.get_width() // 2, 285))

        if g.current_league == "Kingdom Crown":
            prize_str = "Prize: The Crown"
        else:
            prize_text_str = f"Prize Pool: {league['fee'] * league['players']} G"
            first = calculate_prize(g.current_league, 1)
            second = calculate_prize(g.current_league, 2)
            third = calculate_prize(g.current_league, 3)
            prize_str = f"1st: {first} G  |  2nd: {second} G  |  3rd: {third} G"
        screen.blit(r.fonts.small.render(prize_str, True, (255, 215, 0)), (SCREEN_WIDTH // 2 - r.fonts.small.size(prize_str)[0] // 2, 315))

        can_afford = g.coins >= league["fee"]
        btn_color = COLOR_HIGHLIGHT if can_afford else (100, 100, 100)
        prompt = r.fonts.normal.render("Press Enter to Enter Tournament", True, btn_color)
        screen.blit(prompt, (SCREEN_WIDTH // 2 - prompt.get_width() // 2, 380))

        coins_text = r.fonts.normal.render(f"Your Coins: {g.coins}", True, (255, 215, 0))
        screen.blit(coins_text, (SCREEN_WIDTH // 2 - coins_text.get_width() // 2, 420))

        esc = r.fonts.small.render("Press Esc to Leave", True, COLOR_TEXT_DIM)
        screen.blit(esc, (SCREEN_WIDTH // 2 - esc.get_width() // 2, SCREEN_HEIGHT - 40))

        y = 470
        for i, league_name in enumerate(LEAGUE_ORDER):
            color = COLOR_HIGHLIGHT if league_name == g.current_league else COLOR_TEXT_DIM
            idx_current = LEAGUE_ORDER.index(g.current_league) if g.current_league in LEAGUE_ORDER else 0
            if i > idx_current:
                color = (60, 60, 60)
            elif i < idx_current:
                color = (0, 200, 0)
            dot = r.fonts.tiny.render(f"{'>' if league_name == g.current_league else ' '} {league_name}", True, color)
            screen.blit(dot, (40, y + i * 18))


class BattleSimState:
    def __init__(self, game):
        self.game = game
        self.round = 0
        self.max_rounds = 3
        self.wins = 0
        self.result = None

    def reset(self):
        self.round = 0
        self.wins = 0
        self.result = None
        league = get_league(self.game.current_league)
        if league:
            player_count = league["players"]
            import math
            self.max_rounds = max(3, int(math.log2(player_count)))

    def update(self, inp):
        g = self.game
        if self.result:
            if inp["interact"] or inp["cancel"]:
                if self.result == "win":
                    next_league = get_next_league(g.current_league)
                    if next_league:
                        g.current_league = next_league
                    if g.economy and g.decks and g.decks[g.active_deck_index].cards:
                        league = get_league(g.current_league)
                        deck_cards = g.decks[g.active_deck_index].cards
                        g.economy.on_tournament_won(league, deck_cards, [])
                g.state = STATE_OVERWORLD
                self.result = None
                pygame.time.wait(200)
            return

        if inp["cancel"]:
            g.dialogue_lines = ["You forfeited the tournament."]
            g.state = STATE_DIALOGUE
            self.result = None
            pygame.time.wait(200)
            return

        if inp["interact"]:
            win = random.random() < 0.6
            if win:
                self.wins += 1
            self.round += 1

            if self.round >= self.max_rounds:
                if self.wins >= (self.max_rounds + 1) // 2:
                    prize = calculate_prize(g.current_league, 1)
                    g.coins += prize
                    self.result = "win"
                else:
                    self.result = "lose"
            pygame.time.wait(300)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        screen.fill((30, 10, 10))

        title = r.fonts.title.render("TOURNAMENT BATTLE", True, COLOR_TEXT)
        screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 30))

        league_text = r.fonts.normal.render(f"League: {g.current_league}", True, COLOR_HIGHLIGHT)
        screen.blit(league_text, (SCREEN_WIDTH // 2 - league_text.get_width() // 2, 80))

        if self.result:
            if self.result == "win":
                prize = calculate_prize(g.current_league, 1)
                msg = r.fonts.title.render("VICTORY!", True, (0, 255, 0))
                screen.blit(msg, (SCREEN_WIDTH // 2 - msg.get_width() // 2, 200))
                prize_msg = r.fonts.normal.render(f"Prize: {prize} G", True, (255, 215, 0))
                screen.blit(prize_msg, (SCREEN_WIDTH // 2 - prize_msg.get_width() // 2, 260))
            else:
                msg = r.fonts.title.render("DEFEATED", True, (200, 50, 50))
                screen.blit(msg, (SCREEN_WIDTH // 2 - msg.get_width() // 2, 200))
            cont = r.fonts.small.render("Press Enter to continue", True, COLOR_TEXT_DIM)
            screen.blit(cont, (SCREEN_WIDTH // 2 - cont.get_width() // 2, 320))
        else:
            round_text = r.fonts.normal.render(f"Round {self.round + 1} of {self.max_rounds}", True, COLOR_TEXT)
            screen.blit(round_text, (SCREEN_WIDTH // 2 - round_text.get_width() // 2, 150))

            score_text = r.fonts.normal.render(f"Wins: {self.wins}  /  Rounds: {self.round}", True, COLOR_TEXT)
            screen.blit(score_text, (SCREEN_WIDTH // 2 - score_text.get_width() // 2, 200))

            vs_text = r.fonts.title.render("VS", True, (200, 50, 50))
            screen.blit(vs_text, (SCREEN_WIDTH // 2 - vs_text.get_width() // 2, 280))

            player_name = r.fonts.normal.render("YOU", True, COLOR_HIGHLIGHT)
            screen.blit(player_name, (150, 280))

            opp_names = ["Desert Fox", "Sand Viper", "Dust Devil", "Oasis Sage", "Dune Walker"]
            opp = r.fonts.normal.render(random.choice(opp_names), True, (200, 100, 100))
            screen.blit(opp, (SCREEN_WIDTH - 150 - opp.get_width(), 280))

            play = r.fonts.normal.render("Press Enter to play round", True, COLOR_TEXT)
            screen.blit(play, (SCREEN_WIDTH // 2 - play.get_width() // 2, 380))

            forfeit = r.fonts.small.render("Press Esc to forfeit", True, COLOR_TEXT_DIM)
            screen.blit(forfeit, (SCREEN_WIDTH // 2 - forfeit.get_width() // 2, 420))
