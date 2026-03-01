import pygame
import math
import os
import random
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect


class TitleParticle:
    def __init__(self):
        self.x = random.randint(0, SCREEN_WIDTH)
        self.y = random.randint(0, SCREEN_HEIGHT)
        self.vx = random.uniform(-0.5, -0.15)
        self.vy = random.uniform(-0.3, 0.1)
        self.life = random.randint(120, 300)
        self.max_life = self.life
        self.size = random.randint(1, 3)
        self.color = random.choice([(210, 190, 150), (190, 170, 130), (230, 210, 170)])

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1

    @property
    def alpha(self):
        return max(0, int((self.life / self.max_life) * 80))


class TitleState:
    def __init__(self, game):
        self.game = game
        self.index = 0
        self.particles = [TitleParticle() for _ in range(40)]
        self.anim_timer = 0

    def update(self, inp):
        g = self.game
        self.anim_timer += UI_SPEED_MULTIPLIER

        for p in self.particles[:]:
            p.update()
            if p.life <= 0 or p.x < -10:
                self.particles.remove(p)
                self.particles.append(TitleParticle())

        if inp["dy"] != 0:
            self.index += inp["dy"]
            if self.index < 0:
                self.index = 4
            if self.index > 4:
                self.index = 0
            pygame.time.wait(120)

        if inp["interact"]:
            if self.index == 0:
                if os.path.exists("save_data.json"):
                    g.do_load_game()
            elif self.index == 1:
                g.start_new_game()
            elif self.index == 2:
                g.dialogue_callback = None
                g.dialogue_lines = [
                    "Multiplayer is in active development.",
                    "Planned features: private lobbies, ranked matchmaking, and replays.",
                ]
                g.state = STATE_DIALOGUE
            elif self.index == 3:
                g.settings_return_state = STATE_TITLE
                g.state = STATE_SETTINGS
            elif self.index == 4:
                g.dialogue_callback = None
                g.dialogue_lines = [
                    "Kingdom of Games",
                    "Design and engineering pass by your in-editor AI collaborator.",
                    "Art direction: desert fantasy tactical card battler.",
                ]
                g.state = STATE_DIALOGUE
            pygame.time.wait(200)

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen

        screen.fill((15, 10, 8))
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT),
                           (25, 18, 12), (10, 8, 5))

        for p in self.particles:
            s = pygame.Surface((p.size * 2, p.size * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*p.color, p.alpha), (p.size, p.size), p.size)
            screen.blit(s, (int(p.x), int(p.y)))

        t = self.anim_timer / 60.0

        crown_y = 55 + math.sin(t * 0.5) * 3
        crown_color = (218, 180, 50)
        cx = SCREEN_WIDTH // 2
        pts = [(cx - 20, int(crown_y) + 15), (cx - 15, int(crown_y)),
               (cx - 5, int(crown_y) + 10), (cx, int(crown_y) - 5),
               (cx + 5, int(crown_y) + 10), (cx + 15, int(crown_y)),
               (cx + 20, int(crown_y) + 15)]
        pygame.draw.polygon(screen, crown_color, pts)
        pygame.draw.polygon(screen, (180, 150, 30), pts, 1)
        for gx in [cx - 10, cx, cx + 10]:
            pygame.draw.circle(screen, (255, 60, 60), (gx, int(crown_y) + 6), 2)

        title = r.fonts.large_title.render("KINGDOM OF GAMES", True, (0, 0, 0))
        screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2 + 2, 82))
        title = r.fonts.large_title.render("KINGDOM OF GAMES", True, (218, 190, 120))
        screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 80))

        subtitle = r.fonts.small.render("Cards & Coins", True, (160, 140, 100))
        screen.blit(subtitle, (SCREEN_WIDTH // 2 - subtitle.get_width() // 2, 138))

        sep_y = 165
        sep_w = 200
        draw_rect_alpha(screen, (120, 100, 60, 60),
                        (SCREEN_WIDTH // 2 - sep_w // 2, sep_y, sep_w, 1))

        options = ["Continue", "New Game", "Multiplayer", "Settings", "Credits"]
        start_y = 200
        btn_w = 220
        btn_h = 38

        for i, option in enumerate(options):
            bx = SCREEN_WIDTH // 2 - btn_w // 2
            by = start_y + i * 50
            is_sel = (i == self.index)
            is_dim = (i == 0 and not os.path.exists("save_data.json"))

            if is_sel:
                pulse = (math.sin(t * 2) + 1) * 0.5
                glow_a = int(15 + pulse * 20)
                draw_rect_alpha(screen, (255, 200, 60, glow_a),
                                (bx - 4, by - 4, btn_w + 8, btn_h + 8), border_radius=12)

            bg_alpha = 180 if is_sel else 100
            draw_rect_alpha(screen, (30, 25, 20, bg_alpha),
                            (bx, by, btn_w, btn_h), border_radius=8)
            border_col = (200, 170, 80) if is_sel else (80, 70, 50)
            pygame.draw.rect(screen, border_col, (bx, by, btn_w, btn_h), 1, border_radius=8)

            if is_sel:
                draw_rect_alpha(screen, (255, 255, 255, 15),
                                (bx + 2, by + 2, btn_w - 4, btn_h // 2 - 2), border_radius=6)

            if is_dim:
                color = (80, 70, 60)
            elif is_sel:
                color = (255, 220, 120)
            else:
                color = (200, 190, 170)

            text = r.fonts.normal.render(option, True, color)
            tx = SCREEN_WIDTH // 2 - text.get_width() // 2
            ty = by + btn_h // 2 - text.get_height() // 2
            if not is_dim:
                shadow = r.fonts.normal.render(option, True, (0, 0, 0))
                screen.blit(shadow, (tx + 1, ty + 1))
            screen.blit(text, (tx, ty))

            if is_sel:
                arrow_x = bx + 10
                arrow_y = by + btn_h // 2
                pygame.draw.polygon(screen, (200, 170, 80),
                                    [(arrow_x, arrow_y - 5), (arrow_x + 6, arrow_y), (arrow_x, arrow_y + 5)])

        ver = r.fonts.tiny.render("v0.1", True, (80, 70, 50))
        screen.blit(ver, (SCREEN_WIDTH - ver.get_width() - 10, SCREEN_HEIGHT - 18))
