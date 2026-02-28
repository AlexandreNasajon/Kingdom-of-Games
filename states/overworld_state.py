import pygame
import math
import random
import os
from typing import List
from core.constants import *
from core.renderer import draw_rect_alpha
from cards import CardTemplate


class Particle:
    def __init__(self, x, y, vx, vy, life, color, size, decay=0.95):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.color = color
        self.size = size
        self.decay = decay

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= self.decay
        self.vy *= self.decay
        self.life -= 1

    @property
    def alpha(self):
        return int((self.life / self.max_life) * 255) if self.max_life > 0 else 0


class ParticleSystem:
    def __init__(self):
        self.particles: List[Particle] = []
        self.footprints = []
        self.wind_particles = []
        self.dust_ambient = []
        self._gust_timer = 0       # countdown until next wind gust
        self._gust_active = 0      # frames remaining in current gust

    def add_particle(self, x, y, color, size=4, life=60, speed=1.0):
        angle = random.uniform(0, 2 * math.pi)
        vx = math.cos(angle) * speed
        vy = math.sin(angle) * speed
        self.particles.append(Particle(x, y, vx, vy, life, color, size))

    def add_footprint(self, x, y, facing):
        self.footprints.append({"x": x, "y": y, "facing": facing, "life": 240, "max_life": 240})
        if len(self.footprints) > 50:
            self.footprints.pop(0)

    def _spawn_one_wind(self, camera_x, camera_y, speed_mult=1.0):
        sx = camera_x + SCREEN_WIDTH + random.randint(0, 20)
        sy = camera_y + random.randint(0, SCREEN_HEIGHT)
        spd_x = random.uniform(-4.0, -1.5) * speed_mult
        spd_y = random.uniform(-0.4, 0.4)
        size = random.randint(1, 4)
        life = random.randint(90, 200)
        color_variants = [
            (215, 195, 155), (200, 180, 140), (230, 210, 165), (190, 172, 132),
        ]
        self.wind_particles.append(Particle(
            sx, sy, spd_x, spd_y, life, random.choice(color_variants), size, 0.992
        ))

    def spawn_wind(self, camera_x, camera_y):
        # Manage wind gusts
        self._gust_timer -= 1
        if self._gust_timer <= 0:
            if self._gust_active <= 0:
                # Start a new gust
                self._gust_active = random.randint(20, 60)
                self._gust_timer = random.randint(180, 480)
            else:
                self._gust_active -= 1

        gust = self._gust_active > 0
        base_rate = 0.10 if gust else 0.05
        extra_rate = 0.06 if gust else 0.02
        speed_mult = 1.5 if gust else 1.0

        if random.random() < base_rate:
            self._spawn_one_wind(camera_x, camera_y, speed_mult)
        if random.random() < extra_rate:
            self._spawn_one_wind(camera_x, camera_y, speed_mult * 0.6)

    def spawn_ambient_dust(self, camera_x, camera_y):
        if random.random() < 0.05:
            dx = camera_x + random.randint(-20, SCREEN_WIDTH + 20)
            dy = camera_y + random.randint(-20, SCREEN_HEIGHT + 20)
            self.dust_ambient.append(Particle(
                dx, dy,
                random.uniform(-0.3, 0.3), random.uniform(-0.5, -0.05),
                random.randint(80, 150),
                random.choice([(220, 200, 160), (200, 182, 145), (235, 215, 170)]),
                random.randint(1, 4), 0.985
            ))

    def update(self):
        for lst in (self.particles, self.wind_particles, self.dust_ambient):
            for p in lst[:]:
                p.update()
                if p.life <= 0:
                    lst.remove(p)
        for fp in self.footprints[:]:
            fp["life"] -= 1
            if fp["life"] <= 0:
                self.footprints.remove(fp)

    def draw(self, surface, camera_x=0, camera_y=0):
        # Footprints — slightly darker sandy imprints
        for fp in self.footprints:
            alpha = max(0, int((fp["life"] / fp["max_life"]) * 55))
            fx = int(fp["x"] - camera_x)
            fy = int(fp["y"] - camera_y)
            s = pygame.Surface((14, 7), pygame.SRCALPHA)
            if fp["facing"] in ("left", "right"):
                pygame.draw.ellipse(s, (140, 120, 85, alpha), (0, 1, 6, 5))
                pygame.draw.ellipse(s, (140, 120, 85, alpha), (7, 1, 6, 5))
            else:
                pygame.draw.ellipse(s, (140, 120, 85, alpha), (1, 0, 5, 7))
                pygame.draw.ellipse(s, (140, 120, 85, alpha), (8, 0, 5, 7))
            surface.blit(s, (fx - 7, fy - 3))

        # General burst particles (coin pick-up, step puffs, etc.)
        for p in self.particles:
            sz = max(1, p.size)
            s = pygame.Surface((sz * 2, sz * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*p.color, p.alpha), (sz, sz), sz)
            surface.blit(s, (int(p.x - camera_x) - sz, int(p.y - camera_y) - sz))

        # Wind streaks — drawn as faded horizontal lines with varying length
        for w in self.wind_particles:
            speed_px = max(1, int(abs(w.vx) * 5))
            length = speed_px + random.randint(0, 4)  # slight shimmer variation
            length = max(2, min(length, 24))
            alpha = w.alpha // 2
            if alpha < 4:
                continue
            thick = max(1, w.size // 2)
            # Draw two sub-lines for a slightly wavy look
            wx = int(w.x - camera_x)
            wy = int(w.y - camera_y)
            line_surf = pygame.Surface((length, thick + 1), pygame.SRCALPHA)
            for lx in range(length):
                t = lx / max(length - 1, 1)
                a = int(alpha * math.sin(t * math.pi))
                pygame.draw.line(line_surf, (*w.color, a), (lx, 0), (lx, thick - 1))
            surface.blit(line_surf, (wx, wy))
            # Second thinner strand slightly offset
            if w.size >= 2:
                surface.blit(line_surf, (wx - 1, wy + thick))

        # Ambient dust motes — soft diffuse circles
        for d in self.dust_ambient:
            sz = max(1, d.size)
            a = max(0, d.alpha // 4)
            s = pygame.Surface((sz * 3, sz * 3), pygame.SRCALPHA)
            pygame.draw.circle(s, (*d.color, a), (sz + sz // 2, sz + sz // 2), sz + sz // 2)
            surface.blit(s, (int(d.x - camera_x) - sz - sz // 2, int(d.y - camera_y) - sz - sz // 2))


class Deck:
    def __init__(self, name="New Deck"):
        self.name = name
        self.cards: List[CardTemplate] = []

    def add_card(self, card):
        self.cards.append(card)

    def remove_card(self, card):
        if card in self.cards:
            self.cards.remove(card)

    @property
    def count(self):
        return len(self.cards)


_MUSIC_PATH = os.path.join("music", "main_theme.mp3")
_MUSIC_VOL = 0.55


class OverworldState:
    def __init__(self, game):
        self.game = game
        self.particles = ParticleSystem()
        self._music_playing = False

    def _start_music(self):
        """Start looping the overworld background music if not already playing."""
        if not self._music_playing and os.path.exists(_MUSIC_PATH):
            try:
                pygame.mixer.music.load(_MUSIC_PATH)
                pygame.mixer.music.set_volume(_MUSIC_VOL)
                pygame.mixer.music.play(-1)  # loop forever
                self._music_playing = True
            except Exception:
                pass

    def update(self, inp):
        g = self.game
        self.particles.update()
        current_time = pygame.time.get_ticks()

        # Resume overworld music whenever we are in this state
        if not pygame.mixer.music.get_busy():
            self._music_playing = False
        if not self._music_playing:
            self._start_music()

        camera_x = g.pixel_x + TILE_SIZE // 2 - SCREEN_WIDTH // 2
        camera_y = g.pixel_y + TILE_SIZE // 2 - SCREEN_HEIGHT // 2
        self.particles.spawn_wind(camera_x, camera_y)
        self.particles.spawn_ambient_dust(camera_x, camera_y)

        if g.is_moving:
            if g.facing == "down":
                g.asset_mgr.current_anim = g.asset_mgr.player_anims["down_walk"]
            elif g.facing == "up":
                g.asset_mgr.current_anim = g.asset_mgr.player_anims["up_walk"]
            else:
                g.asset_mgr.current_anim = g.asset_mgr.player_anims["side_walk"]
            g.asset_mgr.current_anim.update(16)

            if random.random() < 0.25:
                px = g.pixel_x + TILE_SIZE // 2 + random.randint(-4, 4)
                py = g.pixel_y + TILE_SIZE - 2
                self.particles.add_particle(px, py, (200, 180, 140), size=random.randint(2, 5), life=20, speed=0.5)

            progress = (current_time - g.move_start_time) / MOVE_DURATION
            if progress >= 1.0:
                g.is_moving = False
                g.grid_x = g.target_x
                g.grid_y = g.target_y
                g.pixel_x = g.grid_x * TILE_SIZE
                g.pixel_y = g.grid_y * TILE_SIZE
                self.particles.add_footprint(
                    g.pixel_x + TILE_SIZE // 2,
                    g.pixel_y + TILE_SIZE - 4,
                    g.facing
                )
                self._check_tile_entry()
                self._set_standing_anim()
            else:
                target_px = g.target_x * TILE_SIZE
                target_py = g.target_y * TILE_SIZE
                g.pixel_x = g.start_pixel_x + (target_px - g.start_pixel_x) * progress
                g.pixel_y = g.start_pixel_y + (target_py - g.start_pixel_y) * progress
        else:
            self._set_standing_anim()
            dx, dy = inp["dx"], inp["dy"]
            if dx != 0 or dy != 0:
                if dx != 0 and dy != 0:
                    dy = 0
                target_x = g.grid_x + dx
                target_y = g.grid_y + dy
                if dx > 0:
                    g.facing = "right"
                elif dx < 0:
                    g.facing = "left"
                elif dy > 0:
                    g.facing = "down"
                elif dy < 0:
                    g.facing = "up"

                if 0 <= target_x < g.map_width and 0 <= target_y < g.map_height:
                    if not self._is_blocked(target_x, target_y):
                        g.is_moving = True
                        g.move_start_time = current_time
                        g.start_pixel_x = g.pixel_x
                        g.start_pixel_y = g.pixel_y
                        g.target_x = target_x
                        g.target_y = target_y

        if inp["interact"] and not g.is_moving:
            self._check_interaction()
        if inp["start"]:
            g.state = STATE_MENU

    def _set_standing_anim(self):
        g = self.game
        if g.facing == "down":
            g.asset_mgr.current_anim = g.asset_mgr.player_anims["down_stand"]
        elif g.facing == "up":
            g.asset_mgr.current_anim = g.asset_mgr.player_anims["up_stand"]
        else:
            g.asset_mgr.current_anim = g.asset_mgr.player_anims["side_stand"]

    def _is_blocked(self, tx, ty):
        g = self.game

        for npc in g.npcs:
            if npc.x == tx and npc.y == ty:
                return True

        tile = g.tile_map[ty][tx]

        if tile in BLOCKING_TILES:
            return True
        for lo, hi in BLOCKING_TILE_RANGES:
            if lo <= tile <= hi:
                return True

        if tile >= TILE_VILLAGE_START:
            name = g.asset_mgr.get_tile_name(tile)
            if name:
                walkable_keywords = ("floor", "rug", "grass", "dirt", "door", "trap")
                if any(kw in name for kw in walkable_keywords):
                    return False
                return True

        return False

    def _check_tile_entry(self):
        g = self.game

        tile = g.tile_map[g.grid_y][g.grid_x]
        if tile == TILE_SHOP_ENTRANCE:
            g.quest_flags["shop_visited"] = True
            g.enter_shop()
        elif tile == TILE_SHOP_EXIT:
            g.exit_shop_interior()
        elif tile == TILE_STOCK_EXCHANGE:
            g.enter_stock_exchange()
            g.grid_y += 1
            g.pixel_y = g.grid_y * TILE_SIZE
            g.target_y = g.grid_y
            g.facing = "down"
        elif tile == TILE_ARENA:
            g.enter_arena()
            g.grid_y += 1
            g.pixel_y = g.grid_y * TILE_SIZE
            g.target_y = g.grid_y
            g.facing = "down"
        elif tile == TILE_TENT_ENT:
            g.dialogue_callback = None
            g.dialogue_lines = ["You entered a tent.", "It's empty inside."]
            g.state = STATE_DIALOGUE
            g.grid_y += 1
            g.pixel_y = g.grid_y * TILE_SIZE
            g.target_y = g.grid_y
            g.facing = "down"

    def _get_facing_tile(self):
        g = self.game
        dx, dy = 0, 0
        if g.facing == "up":
            dy = -1
        elif g.facing == "down":
            dy = 1
        elif g.facing == "left":
            dx = -1
        elif g.facing == "right":
            dx = 1
        return g.grid_x + dx, g.grid_y + dy

    def _check_interaction(self):
        g = self.game
        tx, ty = self._get_facing_tile()
        for npc in g.npcs:
            if npc.x == tx and npc.y == ty:
                if npc.npc_type == "shop_vendor":
                    self._interact_vendor(npc)
                elif npc.npc_type == "pack_giver":
                    self._interact_pack_giver(npc)
                else:
                    g.start_npc_interaction(npc)
                return
        if 0 <= tx < g.map_width and 0 <= ty < g.map_height:
            tile = g.tile_map[ty][tx]
            if tile == TILE_SHOP_ENTRANCE:
                g.enter_shop()
            elif tile == TILE_STOCK_EXCHANGE:
                g.enter_stock_exchange()
            elif tile == TILE_ARENA:
                g.enter_arena()

    def _interact_vendor(self, npc):
        g = self.game
        g.quest_flags["shop_visited"] = True
        if g.shop_first_time:
            g.dialogue_lines = [
                "BAZAAR KEEPER: Welcome, traveler!",
                "First time in my shop? Every hero needs a solid foundation.",
                "Take this Starter Deck — 30 cards, hand-picked for a beginner.",
                "It's already loaded into your deck. Go win some duels!",
                "Received Starter Deck (30 cards)!",
            ]
            def on_accept():
                g.shop_first_time = False
                g.give_starter_deck()
            g.dialogue_callback = on_accept
            g.state = STATE_DIALOGUE
        else:
            g.current_interacting_npc = npc
            g.state = STATE_SHOP

    def _interact_pack_giver(self, npc):
        g = self.game
        if g.quest_flags.get("pack_gift_given"):
            g.dialogue_lines = list(npc.dialogue_registered) if npc.dialogue_registered else [
                "DUNE MERCHANT: I've already given you your welcome gift.",
                "The sands are generous, but not twice.",
            ]
            g.dialogue_callback = None
            g.state = STATE_DIALOGUE
        else:
            g.dialogue_lines = list(npc.dialogue)
            def on_accept():
                g.quest_flags["pack_gift_given"] = True
                g.open_pack("starter")   # gives 3 packs + opens pack-opening state
            g.dialogue_callback = on_accept
            g.state = STATE_DIALOGUE

    def _get_interaction_target(self):
        g = self.game
        tx, ty = self._get_facing_tile()
        for npc in g.npcs:
            if npc.x == tx and npc.y == ty:
                return (tx, ty)
        if 0 <= tx < g.map_width and 0 <= ty < g.map_height:
            tile = g.tile_map[ty][tx]
            if tile in (TILE_SHOP_ENTRANCE, TILE_STOCK_EXCHANGE, TILE_ARENA):
                return (tx, ty)
        return None

    def draw(self):
        g = self.game
        r = g.renderer
        screen = g.screen
        assets = g.asset_mgr

        screen.fill(COLOR_BG)

        camera_x = g.pixel_x + TILE_SIZE // 2 - SCREEN_WIDTH // 2
        camera_y = g.pixel_y + TILE_SIZE // 2 - SCREEN_HEIGHT // 2

        for y in range(g.map_height):
            for x in range(g.map_width):
                draw_x = x * TILE_SIZE - camera_x
                draw_y = y * TILE_SIZE - camera_y
                if draw_x < -TILE_SIZE * 2 or draw_x > SCREEN_WIDTH + TILE_SIZE:
                    continue
                if draw_y < -TILE_SIZE * 2 or draw_y > SCREEN_HEIGHT + TILE_SIZE:
                    continue

                if g.is_interior:
                    pygame.draw.rect(screen, (45, 32, 22), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                else:
                    sand_key = "sand_a" if (x + y) % 2 == 0 else "sand_b"
                    sand_sprite = assets.get(sand_key)
                    if sand_sprite:
                        screen.blit(sand_sprite, (draw_x, draw_y))
                    else:
                        color = COLOR_SAND_A if (x + y) % 2 == 0 else COLOR_SAND_B
                        pygame.draw.rect(screen, color, (draw_x, draw_y, TILE_SIZE, TILE_SIZE))

                tile = g.tile_map[y][x]
                if tile == TILE_SAND:
                    continue

                if tile in (TILE_TENT_TL, TILE_TENT_TM, TILE_TENT_TR,
                            TILE_TENT_BL, TILE_TENT_ENT, TILE_TENT_BR):
                    self._draw_shadow(screen, draw_x + 4, draw_y + TILE_SIZE - 6, TILE_SIZE - 8, 6)

                self._draw_tile(tile, draw_x, draw_y, assets, screen)

        self.particles.draw(screen, camera_x, camera_y)

        for npc in g.npcs:
            nx = npc.x * TILE_SIZE - camera_x
            ny = npc.y * TILE_SIZE - camera_y
            if -TILE_SIZE < nx < SCREEN_WIDTH and -TILE_SIZE < ny < SCREEN_HEIGHT:
                self._draw_shadow(screen, nx + 8, ny + TILE_SIZE - 6, 24, 6)

                bob = math.sin(pygame.time.get_ticks() / 400.0 + hash(npc.name)) * 1.5
                sprite = assets.get(npc.sprite_name)
                if sprite:
                    screen.blit(sprite, (nx + 4, ny + 4 + int(bob)))
                else:
                    pygame.draw.rect(screen, (200, 100, 100), (nx + 4, ny + 4 + int(bob), 32, 32), border_radius=4)

                name_surf = r.fonts.small.render(npc.name, True, (255, 255, 255))
                label_w = name_surf.get_width() + 8
                label_x = nx + TILE_SIZE // 2 - label_w // 2
                label_y = ny - 16 + int(bob)
                draw_rect_alpha(screen, (0, 0, 0, 140), (label_x, label_y, label_w, 16), border_radius=4)
                screen.blit(name_surf, (label_x + 4, label_y + 1))

        px = g.pixel_x - camera_x
        py = g.pixel_y - camera_y
        self._draw_shadow(screen, px + 8, py + TILE_SIZE - 6, 24, 6)

        player_img = assets.current_anim.get_frame() if assets.current_anim else None
        if player_img:
            if g.facing == "left":
                player_img = pygame.transform.flip(player_img, True, False)
            screen.blit(player_img, (px + 4, py + 4))
        else:
            pygame.draw.rect(screen, COLOR_PLAYER, (px + 4, py + 4, 32, 32), border_radius=4)

        target = self._get_interaction_target()
        if target:
            tx_pos, ty_pos = target
            dx = tx_pos * TILE_SIZE - camera_x
            dy = ty_pos * TILE_SIZE - camera_y
            offset = math.sin(pygame.time.get_ticks() / 200) * 3
            cx = int(dx + TILE_SIZE // 2)
            cy = int(dy - 12 + offset)
            s = pygame.Surface((28, 28), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 255, 255, 200), (14, 14), 13)
            pygame.draw.circle(s, (0, 0, 0, 100), (14, 14), 13, 2)
            screen.blit(s, (cx - 14, cy - 14))
            hint = r.fonts.stat.render("!", True, (40, 40, 40))
            screen.blit(hint, (cx - hint.get_width() // 2, cy - hint.get_height() // 2))

        r.draw_hud(g.coins)

    def _draw_shadow(self, screen, x, y, w, h):
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 40), (0, 0, w, h))
        screen.blit(s, (int(x), int(y)))

    def _draw_tile(self, tile, draw_x, draw_y, assets, screen):
        if tile == TILE_SHOP_FLOOR:
            c = (78, 56, 38) if (draw_x + draw_y) // TILE_SIZE % 2 == 0 else (90, 65, 42)
            pygame.draw.rect(screen, c, (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
            pygame.draw.rect(screen, (60, 42, 28), (draw_x, draw_y, TILE_SIZE, TILE_SIZE), 1)
            return

        if tile == TILE_SHOP_WALL:
            pygame.draw.rect(screen, (100, 75, 50), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
            pygame.draw.rect(screen, (120, 90, 60), (draw_x + 2, draw_y + 2, TILE_SIZE - 4, TILE_SIZE // 2 - 2))
            pygame.draw.rect(screen, (80, 58, 38), (draw_x + 2, draw_y + TILE_SIZE // 2, TILE_SIZE - 4, TILE_SIZE // 2 - 2))
            return

        if tile == TILE_SHOP_SHELF:
            pygame.draw.rect(screen, (78, 56, 38), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
            pygame.draw.rect(screen, (110, 80, 50), (draw_x + 2, draw_y + 4, TILE_SIZE - 4, 14))
            pygame.draw.rect(screen, (110, 80, 50), (draw_x + 2, draw_y + 22, TILE_SIZE - 4, 14))
            for i in range(3):
                cx = draw_x + 8 + i * 12
                pygame.draw.rect(screen, (180, 140, 80), (cx, draw_y + 6, 8, 10))
                pygame.draw.rect(screen, (140, 100, 200), (cx, draw_y + 24, 8, 10))
            return

        if tile == TILE_SHOP_COUNTER:
            pygame.draw.rect(screen, (78, 56, 38), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
            pygame.draw.rect(screen, (140, 105, 60), (draw_x, draw_y + 8, TILE_SIZE, TILE_SIZE - 16))
            pygame.draw.rect(screen, (160, 125, 75), (draw_x + 2, draw_y + 10, TILE_SIZE - 4, 6))
            return

        if tile == TILE_SHOP_EXIT:
            pygame.draw.rect(screen, (78, 56, 38), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
            pygame.draw.rect(screen, (200, 180, 120), (draw_x + 8, draw_y + 2, TILE_SIZE - 16, TILE_SIZE - 4), 2)
            t = math.sin(pygame.time.get_ticks() / 300) * 0.3 + 0.7
            alpha = int(t * 200)
            s = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
            pygame.draw.rect(s, (255, 220, 150, alpha), (10, 4, 20, TILE_SIZE - 8), border_radius=3)
            screen.blit(s, (draw_x, draw_y))
            txt = self.game.renderer.fonts.tiny.render("EXIT", True, (255, 230, 180))
            screen.blit(txt, (draw_x + TILE_SIZE // 2 - txt.get_width() // 2, draw_y + TILE_SIZE + 2))
            return

        if tile >= TILE_VILLAGE_START:
            name = assets.get_tile_name(tile)
            if name:
                sprite = assets.get(name)
                if sprite:
                    screen.blit(sprite, (draw_x, draw_y))
            return

        if TILE_ROCK1 <= tile <= TILE_LILYPAD:
            name = self._tile_id_to_name(tile)
            if name:
                sprite = assets.get(name)
                if sprite:
                    screen.blit(sprite, (draw_x, draw_y))
            return

        tent_map = {
            TILE_TENT_TL: "tent_tl", TILE_TENT_TM: "tent_tm", TILE_TENT_TR: "tent_tr",
            TILE_TENT_BL: "tent_bl", TILE_TENT_ENT: "tent_ent", TILE_TENT_BR: "tent_br",
        }
        if tile in tent_map:
            sprite = assets.get(tent_map[tile])
            if sprite:
                screen.blit(sprite, (draw_x, draw_y))
            return

        if tile == TILE_SHOP_ENTRANCE:
            sprite = assets.get("tent_ent")
            if sprite:
                screen.blit(sprite, (draw_x, draw_y))
            text = self.game.renderer.fonts.tiny.render("SHOP", True, (255, 215, 0))
            screen.blit(text, (draw_x + 8, draw_y - 5))
            return

        if tile == TILE_STOCK_EXCHANGE:
            sprite = assets.get("door_wood")
            if sprite:
                screen.blit(sprite, (draw_x, draw_y))
            text = self.game.renderer.fonts.tiny.render("EXCHANGE", True, (80, 200, 255))
            screen.blit(text, (draw_x + 2, draw_y - 5))
            return

        if tile == TILE_ARENA:
            sprite = assets.get("tent_ent")
            if sprite:
                screen.blit(sprite, (draw_x, draw_y))
            text = self.game.renderer.fonts.tiny.render("GLORY", True, (200, 50, 50))
            screen.blit(text, (draw_x + 5, draw_y - 5))
            return

        if tile == TILE_CACTUS:
            sprite = assets.get("cactus")
            if sprite:
                screen.blit(sprite, (draw_x, draw_y))
            else:
                pygame.draw.rect(screen, (34, 139, 34), (draw_x + 10, draw_y + 10, 20, 20))

    def _tile_id_to_name(self, tile):
        if TILE_ROCK1 <= tile <= TILE_ROCK10:
            return f"rock{tile - TILE_ROCK1 + 1}"
        plant_names = ["bush1", "bush2", "grass1", "grass2", "flower1", "cactus2", "cactus3", "cactus4", "palm_base", "palm_top"]
        if TILE_BUSH1 <= tile <= TILE_PALM_TOP:
            return plant_names[tile - TILE_BUSH1]
        ruin_names = ["pillar_base", "pillar_mid", "pillar_top", "wall_horiz", "wall_vert", "corner", "floor_tile1", "floor_tile2", "statue_head", "rubble"]
        if TILE_PILLAR_BASE <= tile <= TILE_RUBBLE:
            return ruin_names[tile - TILE_PILLAR_BASE]
        bone_names = ["skull", "ribcage", "bone1", "bone2", "fossil"]
        if TILE_SKULL <= tile <= TILE_FOSSIL:
            return bone_names[tile - TILE_SKULL]
        prop_names = ["pot1", "pot2", "crate", "barrel", "sign", "fence_h", "fence_v", "campfire", "bedroll", "jug"]
        if TILE_POT1 <= tile <= TILE_JUG:
            return prop_names[tile - TILE_POT1]
        water_names = ["water1", "water2", "water_edge1", "water_edge2", "lilypad"]
        if TILE_WATER1 <= tile <= TILE_LILYPAD:
            return water_names[tile - TILE_WATER1]
        return None
