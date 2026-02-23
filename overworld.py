import pygame
import sys
import random
import math
import json
import os
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict
from cards import ALL_CARDS, Rarity, CardTemplate
from collections import Counter

# --- Constants ---
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
TILE_SIZE = 40
FPS = 60
MOVE_DURATION = 160  # ms to move one tile (matching JS)

# Colors (Inspired by index.html)
COLOR_BG = (11, 16, 32)        # #0b1020
COLOR_SAND_A = (227, 193, 119) # #e3c177
COLOR_SAND_B = (217, 181, 106) # #d9b56a
COLOR_WALL = (124, 95, 46)     # #7c5f2e
COLOR_PLAYER = (56, 189, 248)  # #38bdf8 (Light Blue)
COLOR_UI_PANEL = (2, 6, 23, 235) # #020617 with alpha
COLOR_UI_BORDER = (75, 85, 99)   # #4b5563
COLOR_TEXT = (229, 231, 235)     # #e5e7eb
COLOR_TEXT_DIM = (156, 163, 175) # #9ca3af
COLOR_HIGHLIGHT = (56, 189, 248) # #38bdf8

# Rarity Colors
COLOR_COMMON = (148, 163, 184) # Slate 400
COLOR_RARE = (59, 130, 246)    # Blue 500
COLOR_EPIC = (147, 51, 234)    # Purple 600

# Map Symbols
TILE_SAND = 0
TILE_TENT = 1
TILE_SHOP_ENTRANCE = 2
TILE_OBSTACLE = 3
TILE_ARENA = 4

# Card Dimensions (2x scale: 127x178 pixels)
CARD_WIDTH = 127
CARD_HEIGHT = 178

# Game States
STATE_TITLE = "TITLE"
STATE_OVERWORLD = "OVERWORLD"
STATE_DIALOGUE = "DIALOGUE"
STATE_PACK_OPENING = "PACK_OPENING"
STATE_COLLECTION = "COLLECTION"
STATE_MENU = "MENU"
STATE_DECK_SELECT = "DECK_SELECT"
STATE_DECK_EDIT = "DECK_EDIT"
STATE_TOURNAMENT = "TOURNAMENT"
STATE_BATTLE_SIM = "BATTLE_SIM"
STATE_NPC_CHOICE = "NPC_CHOICE"
STATE_TRADE = "TRADE"

# --- Helper Functions ---

CARDS_BY_RARITY = {
    Rarity.COMMON: [c for c in ALL_CARDS if c.rarity == Rarity.COMMON],
    Rarity.RARE: [c for c in ALL_CARDS if c.rarity == Rarity.RARE],
    Rarity.EPIC: [c for c in ALL_CARDS if c.rarity == Rarity.EPIC]
}

def get_random_card(rarity):
    pool = CARDS_BY_RARITY.get(rarity)
    if not pool:
        return random.choice(ALL_CARDS) # Fallback
    return random.choice(pool)

def generate_pack(pack_type="regular"):
    pack = []
    if pack_type == "regular":
        # 10 Cards Total
        
        # Slots 1-9: Common: 95%, Rare: 4%, Epic: 1%
        for _ in range(9):
            r = random.random()
            if r < 0.95: rarity = Rarity.COMMON
            elif r < 0.99: rarity = Rarity.RARE
            else: rarity = Rarity.EPIC
            pack.append(get_random_card(rarity))
            
        # Slot 10: Rare: 95%, Epic: 5%
        r = random.random()
        if r < 0.95: rarity = Rarity.RARE
        else: rarity = Rarity.EPIC
        pack.append(get_random_card(rarity))
        
    elif pack_type == "premium":
        # 5 Cards Total
        
        # Slots 1-4: Rare: 90%, Epic: 10%
        for _ in range(4):
            r = random.random()
            if r < 0.90: rarity = Rarity.RARE
            else: rarity = Rarity.EPIC
            pack.append(get_random_card(rarity))
            
        # Slot 5: Epic: 100%
        pack.append(get_random_card(Rarity.EPIC))
        
    return pack

def draw_rect_alpha(surface, color, rect, **kwargs):
    shape_surf = pygame.Surface(pygame.Rect(rect).size, pygame.SRCALPHA)
    pygame.draw.rect(shape_surf, color, shape_surf.get_rect(), **kwargs)
    surface.blit(shape_surf, rect)

# --- Classes ---

@dataclass
class NPC:
    name: str
    x: int
    y: int
    sprite_name: str = "player"
    inventory: List[CardTemplate] = field(default_factory=list)

class Deck:
    def __init__(self, name="New Deck"):
        self.name = name
        self.cards: List[CardTemplate] = []

    def add_card(self, card: CardTemplate):
        self.cards.append(card)

    def remove_card(self, card: CardTemplate):
        if card in self.cards:
            self.cards.remove(card)

    @property
    def count(self):
        return len(self.cards)

class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("KoG: Desert Overworld")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Segoe UI", 24)
        self.small_font = pygame.font.SysFont("Segoe UI", 16)
        self.card_font = pygame.font.SysFont("Segoe UI", 12)
        self.tiny_font = pygame.font.SysFont("Segoe UI", 10)
        self.stat_font = pygame.font.SysFont("Segoe UI", 16, bold=True)
        self.title_font = pygame.font.SysFont("Segoe UI", 32, bold=True)
        
        # Controller
        self.joysticks = []
        for i in range(pygame.joystick.get_count()):
            self.joysticks.append(pygame.joystick.Joystick(i))
            self.joysticks[-1].init()

        self.state = STATE_TITLE
        self.title_index = 0
        
        # Game Data (Initialized in start_new_game)
        self.coins = 0
        self.inventory = []
        self.decks = []
        self.active_deck_index = 0
        self.shop_first_time = True
        
        # Initialize safe defaults for all state variables to avoid AttributeError
        self.is_moving = False
        self.grid_x = 0
        self.grid_y = 0
        self.pixel_x = 0
        self.pixel_y = 0
        self.target_x = 0
        self.target_y = 0
        self.move_start_time = 0
        self.start_pixel_x = 0
        self.start_pixel_y = 0
        self.facing = "down"
        self.map_width = SCREEN_WIDTH // TILE_SIZE
        self.map_height = SCREEN_HEIGHT // TILE_SIZE
        self.tile_map = []
        
        self.collection_scroll = 0
        self.collection_cursor_index = 0
        self.deck_select_index = 0
        self.deck_edit_scroll = 0
        self.deck_edit_mode = "pool"
        self.deck_pool_cursor = 0
        self.deck_list_cursor = 0
        self.current_editing_deck = None
        self.menu_index = 0
        self.dialogue_callback = None
        self.dialogue_lines = []
        self.current_pack = []
        self.tournament_rank = 0
        self.npcs = []
        self.current_interacting_npc = None
        self.npc_choice_index = 0
        self.trade_cursor = 0
        
        self.load_assets()

    def load_assets(self):
        self.assets = {}
        
        # Helper to load and scale
        def load_sprite(name, size=None):
            path = os.path.join("assets", "sprites", f"{name}.png")
            if os.path.exists(path):
                try:
                    img = pygame.image.load(path).convert_alpha()
                    if size:
                        img = pygame.transform.scale(img, size)
                    return img
                except Exception as e:
                    print(f"Error loading {path}: {e}")
            return None

        self.assets["player"] = load_sprite("player", (32, 32))
        self.assets["sand_a"] = load_sprite("sand_a", (TILE_SIZE, TILE_SIZE))
        self.assets["sand_b"] = load_sprite("sand_b", (TILE_SIZE, TILE_SIZE))
        self.assets["tent"] = load_sprite("tent", (TILE_SIZE, TILE_SIZE))
        self.assets["shop"] = load_sprite("shop", (TILE_SIZE, TILE_SIZE))
        self.assets["arena"] = load_sprite("arena", (TILE_SIZE, TILE_SIZE))
        self.assets["cactus"] = load_sprite("cactus", (TILE_SIZE, TILE_SIZE))
        self.assets["card_back"] = load_sprite("card_back", (120, 160))
        self.assets["npc_traveler"] = load_sprite("player", (TILE_SIZE, TILE_SIZE)) # Reusing player sprite for now
        
        # Load Card Art
        self.card_assets = {}
        for card in ALL_CARDS:
            safe_name = "".join(c for c in card.name if c.isalnum() or c in (' ', '_', '-')).strip()
            path = os.path.join("assets", "cards", f"{safe_name}.png")
            if os.path.exists(path):
                try:
                    img = pygame.image.load(path).convert()
                    self.card_assets[card.name] = pygame.transform.scale(img, (120, 160))
                except:
                    pass

    def save_game(self):
        data = {
            "coins": self.coins,
            "inventory": [c.name for c in self.inventory],
            "decks": [{"name": d.name, "cards": [c.name for c in d.cards]} for d in self.decks],
            "active_deck_index": self.active_deck_index,
            "shop_first_time": self.shop_first_time,
            "tournament_rank": self.tournament_rank,
            "position": {"x": self.grid_x, "y": self.grid_y}
        }
        with open("save_data.json", "w") as f:
            json.dump(data, f)
            
    def load_game(self):
        if not os.path.exists("save_data.json"):
            return False
        try:
            with open("save_data.json", "r") as f:
                data = json.load(f)
                
            self.coins = data.get("coins", 100)
            self.shop_first_time = data.get("shop_first_time", True)
            self.active_deck_index = data.get("active_deck_index", 0)
            self.tournament_rank = data.get("tournament_rank", 0)
            
            # Inventory
            self.inventory = []
            for name in data.get("inventory", []):
                card = next((c for c in ALL_CARDS if c.name == name), None)
                if card: self.inventory.append(card)
                
            # Decks
            self.decks = []
            for d_data in data.get("decks", []):
                deck = Deck(d_data["name"])
                for name in d_data.get("cards", []):
                    card = next((c for c in ALL_CARDS if c.name == name), None)
                    if card: deck.add_card(card)
                self.decks.append(deck)
                
            # Position
            pos = data.get("position", {"x": 10, "y": 7})
            self.grid_x = pos["x"]
            self.grid_y = pos["y"]
            self.pixel_x = self.grid_x * TILE_SIZE
            self.pixel_y = self.grid_y * TILE_SIZE
            self.target_x = self.grid_x
            self.target_y = self.grid_y
            
            # Map (Regenerate for now)
            self.map_width = SCREEN_WIDTH // TILE_SIZE
            self.map_height = SCREEN_HEIGHT // TILE_SIZE
            self.tile_map = [[TILE_SAND for _ in range(self.map_width)] for _ in range(self.map_height)]
            self._generate_map()
            
            self.state = STATE_OVERWORLD
            return True
        except Exception as e:
            print(f"Error loading save: {e}")
            return False

    def start_new_game(self):
        self.state = STATE_OVERWORLD
        self.coins = 100
        self.inventory = []
        self.decks = [Deck("Starter Deck")]
        self.active_deck_index = 0
        self.shop_first_time = True
        self.tournament_rank = 0 # 0=Bronze, 1=Silver, etc.
        
        # Map Setup
        self.map_width = SCREEN_WIDTH // TILE_SIZE
        self.map_height = SCREEN_HEIGHT // TILE_SIZE
        self.tile_map = [[TILE_SAND for _ in range(self.map_width)] for _ in range(self.map_height)]
        self._generate_map()
        
        # Player Movement State
        self.grid_x = 10
        self.grid_y = 7
        self.pixel_x = self.grid_x * TILE_SIZE
        self.pixel_y = self.grid_y * TILE_SIZE
        self.target_x = self.grid_x
        self.target_y = self.grid_y
        self.is_moving = False
        self.move_start_time = 0
        self.start_pixel_x = self.pixel_x
        self.start_pixel_y = self.pixel_y
        self.facing = "down" # down, up, left, right
        
        # UI State
        self.dialogue_lines = []
        self.current_pack = []
        self.collection_scroll = 0
        self.deck_select_index = 0
        self.deck_edit_scroll = 0
        self.deck_edit_mode = "pool" # "pool" or "deck" (focus)
        self.deck_pool_cursor = 0
        self.deck_list_cursor = 0
        self.current_editing_deck = None
        self.menu_index = 0
        self.dialogue_callback = None
        
    def _generate_map(self):
        # Checkerboard sand pattern
        for y in range(self.map_height):
            for x in range(self.map_width):
                # We'll handle visual checkerboard in draw
                pass

        # Shop Tent
        shop_x, shop_y = 10, 5
        self.tile_map[shop_y][shop_x] = TILE_TENT
        self.tile_map[shop_y][shop_x+1] = TILE_TENT
        self.tile_map[shop_y+1][shop_x] = TILE_SHOP_ENTRANCE
        self.tile_map[shop_y+1][shop_x+1] = TILE_TENT
        
        # Arena
        arena_x, arena_y = 14, 5
        self.tile_map[arena_y][arena_x] = TILE_TENT
        self.tile_map[arena_y][arena_x+1] = TILE_TENT
        self.tile_map[arena_y+1][arena_x] = TILE_ARENA
        self.tile_map[arena_y+1][arena_x+1] = TILE_TENT
        
        # Obstacles
        for _ in range(20):
            rx, ry = random.randint(0, self.map_width-1), random.randint(0, self.map_height-1)
            if self.tile_map[ry][rx] == TILE_SAND and (rx, ry) != (10, 7):
                self.tile_map[ry][rx] = TILE_OBSTACLE

        # NPCs
        self.npcs = []
        npc_names = ["Aldric", "Kaelen", "Mira", "Thorn", "Zara"]
        for i in range(5):
            while True:
                nx, ny = random.randint(0, self.map_width-1), random.randint(0, self.map_height-1)
                if self.tile_map[ny][nx] == TILE_SAND and (nx, ny) != (10, 7) and (nx, ny) != (10, 5) and (nx, ny) != (14, 5):
                    # Check collision with other NPCs
                    if not any(n.x == nx and n.y == ny for n in self.npcs):
                        # Give random inventory
                        inv = []
                        for _ in range(5):
                             inv.append(get_random_card(Rarity.COMMON if random.random() < 0.7 else Rarity.RARE))
                        self.npcs.append(NPC(name=npc_names[i], x=nx, y=ny, inventory=inv))
                        break

    def get_input(self):
        keys = pygame.key.get_pressed()
        events = pygame.event.get()
        
        input_data = {
            "dx": 0, "dy": 0,
            "interact": False,
            "cancel": False,
            "start": False,
            "scroll": 0
        }
        
        for event in events:
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_z, pygame.K_e): input_data["interact"] = True
                elif event.key in (pygame.K_ESCAPE, pygame.K_x, pygame.K_q): input_data["cancel"] = True
                elif event.key in (pygame.K_SPACE, pygame.K_p): input_data["start"] = True
                
                # Directional Input (Discrete) - Works for Menus & Initial Move
                if event.key in (pygame.K_UP, pygame.K_w): input_data["dy"] = -1
                elif event.key in (pygame.K_DOWN, pygame.K_s): input_data["dy"] = 1
                elif event.key in (pygame.K_LEFT, pygame.K_a): input_data["dx"] = -1
                elif event.key in (pygame.K_RIGHT, pygame.K_d): input_data["dx"] = 1
                
                if self.state == STATE_COLLECTION:
                    if event.key in (pygame.K_DOWN, pygame.K_s): input_data["scroll"] = 1
                    elif event.key in (pygame.K_UP, pygame.K_w): input_data["scroll"] = -1

            if event.type == pygame.JOYBUTTONDOWN:
                if event.button == 0: input_data["interact"] = True
                elif event.button == 1: input_data["cancel"] = True
                elif event.button == 7: input_data["start"] = True
            
            if event.type == pygame.JOYHATMOTION:
                hat = event.value
                input_data["dx"], input_data["dy"] = hat[0], -hat[1]
                if self.state == STATE_COLLECTION:
                    input_data["scroll"] = -hat[1]

        # Continuous movement check (only if not moving)
        if not self.is_moving and self.state == STATE_OVERWORLD and input_data["dx"] == 0 and input_data["dy"] == 0:
            if keys[pygame.K_UP] or keys[pygame.K_w]: input_data["dy"] = -1
            elif keys[pygame.K_DOWN] or keys[pygame.K_s]: input_data["dy"] = 1
            elif keys[pygame.K_LEFT] or keys[pygame.K_a]: input_data["dx"] = -1
            elif keys[pygame.K_RIGHT] or keys[pygame.K_d]: input_data["dx"] = 1
            
        return input_data

    def update(self):
        inp = self.get_input()
        current_time = pygame.time.get_ticks()

        # --- TITLE STATE ---
        if self.state == STATE_TITLE:
            if inp["dy"] != 0:
                self.title_index += inp["dy"]
                if self.title_index < 0: self.title_index = 4
                if self.title_index > 4: self.title_index = 0
                pygame.time.wait(150)
                
            if inp["interact"]:
                if self.title_index == 0: # Continue
                    if os.path.exists("save_data.json"):
                        self.load_game()
                elif self.title_index == 1: # New Game
                    self.start_new_game()
                elif self.title_index == 2: # Multiplayer
                    pass
                elif self.title_index == 3: # Settings
                    pass
                elif self.title_index == 4: # Credits
                    pass
                pygame.time.wait(200)

        # --- MOVEMENT LOGIC ---
        elif self.state == STATE_OVERWORLD:
            if self.is_moving:
                # Interpolate
                progress = (current_time - self.move_start_time) / MOVE_DURATION
                if progress >= 1.0:
                    self.is_moving = False
                    self.grid_x = self.target_x
                    self.grid_y = self.target_y
                    self.pixel_x = self.grid_x * TILE_SIZE
                    self.pixel_y = self.grid_y * TILE_SIZE
                else:
                    target_px = self.target_x * TILE_SIZE
                    target_py = self.target_y * TILE_SIZE
                    self.pixel_x = self.start_pixel_x + (target_px - self.start_pixel_x) * progress
                    self.pixel_y = self.start_pixel_y + (target_py - self.start_pixel_y) * progress
            else:
                # Try to move
                dx, dy = inp["dx"], inp["dy"]
                if dx != 0 or dy != 0:
                    # Prefer one axis if diagonal
                    if dx != 0 and dy != 0: dy = 0 
                    
                    target_x = self.grid_x + dx
                    target_y = self.grid_y + dy
                    
                    # Update facing
                    if dx > 0: self.facing = "right"
                    elif dx < 0: self.facing = "left"
                    elif dy > 0: self.facing = "down"
                    elif dy < 0: self.facing = "up"

                    # Check Bounds & Collision
                    if 0 <= target_x < self.map_width and 0 <= target_y < self.map_height:
                        tile = self.tile_map[target_y][target_x]
                        if tile not in (TILE_TENT, TILE_OBSTACLE):
                            self.is_moving = True
                            self.move_start_time = current_time
                            self.start_pixel_x = self.pixel_x
                            self.start_pixel_y = self.pixel_y
                            self.target_x = target_x
                            self.target_y = target_y

            # Interactions
            if inp["interact"] and not self.is_moving:
                self.check_interaction()
            
            if inp["start"]:
                self.state = STATE_MENU

        # --- DECK EDIT STATE ---
        elif self.state == STATE_DECK_EDIT:
            if inp["cancel"]:
                self.state = STATE_DECK_SELECT
                pygame.time.wait(200)
                
            # Prepare lists for logic (Must match Draw logic!)
            unique_cards_pool = sorted(list({c.name: c for c in self.inventory}.values()), key=lambda x: x.name)
            deck_cards_sorted = sorted(self.current_editing_deck.cards, key=lambda x: x.name)

            # Switch Panels
            if inp["dx"] != 0:
                if self.deck_edit_mode == "pool" and inp["dx"] > 0:
                    self.deck_edit_mode = "deck"
                elif self.deck_edit_mode == "deck" and inp["dx"] < 0:
                    self.deck_edit_mode = "pool"
                pygame.time.wait(150)
                
            # Scroll
            if inp["dy"] != 0:
                if self.deck_edit_mode == "pool":
                    self.deck_pool_cursor += inp["dy"]
                    if self.deck_pool_cursor < 0: self.deck_pool_cursor = 0
                    if self.deck_pool_cursor >= len(unique_cards_pool): self.deck_pool_cursor = max(0, len(unique_cards_pool) - 1)
                else:
                    self.deck_list_cursor += inp["dy"]
                    if self.deck_list_cursor < 0: self.deck_list_cursor = 0
                    if self.deck_list_cursor >= len(deck_cards_sorted): self.deck_list_cursor = max(0, len(deck_cards_sorted) - 1)
                pygame.time.wait(100)
                
            # Add/Remove Cards
            if inp["interact"]:
                if self.deck_edit_mode == "pool" and unique_cards_pool:
                    # Add card
                    if self.deck_pool_cursor < len(unique_cards_pool):
                        card = unique_cards_pool[self.deck_pool_cursor]
                        # Count existing copies in deck
                        in_deck_count = sum(1 for c in self.current_editing_deck.cards if c.name == card.name)
                        # Count total owned
                        total_owned = sum(1 for c in self.inventory if c.name == card.name)
                        
                        if in_deck_count < total_owned: # And maybe < 3 limit?
                            self.current_editing_deck.add_card(card)
                elif self.deck_edit_mode == "deck" and deck_cards_sorted:
                    # Remove card
                    if self.deck_list_cursor < len(deck_cards_sorted):
                        card_to_remove = deck_cards_sorted[self.deck_list_cursor]
                        self.current_editing_deck.remove_card(card_to_remove)
                        
                        # Re-calculate sorted list length for cursor adjustment
                        new_len = len(self.current_editing_deck.cards)
                        if self.deck_list_cursor >= new_len:
                            self.deck_list_cursor = max(0, new_len - 1)
                pygame.time.wait(200)

        # --- DIALOGUE STATE ---
        elif self.state == STATE_DIALOGUE:
            if inp["interact"]:
                # Special handling for Shop Dialogue
                # Check bounds before accessing list indices to prevent crash
                is_shop_dialogue = False
                pack_cost = 10 # Default Regular Pack Cost
                pack_type = "regular"

                if len(self.dialogue_lines) >= 2:
                    if "Would you like to buy a pack?" in self.dialogue_lines[-2]:
                        is_shop_dialogue = True
                if len(self.dialogue_lines) >= 1:
                    if "Coins:" in self.dialogue_lines[0]:
                        is_shop_dialogue = True
                
                if is_shop_dialogue:
                    if self.coins >= pack_cost:
                        self.coins -= pack_cost
                        self.open_pack(pack_type)
                        # Add notification to new state
                        self.dialogue_lines = ["You opened a pack!", "Cards added to collection."]
                        self.state = STATE_PACK_OPENING # Go to pack opening
                    else:
                        self.dialogue_lines = ["Not enough coins!"]
                        self.dialogue_callback = None
                elif len(self.dialogue_lines) > 0 and "Received 3 Starter Packs!" in self.dialogue_lines[-1]:
                     # Trigger pack opening after this
                     self.open_pack("starter")
                else:
                    self.state = STATE_OVERWORLD
                    if self.dialogue_callback:
                        self.dialogue_callback()
                        self.dialogue_callback = None
            elif inp["cancel"]:
                self.state = STATE_OVERWORLD
                self.dialogue_callback = None

        # --- PACK OPENING STATE ---
        elif self.state == STATE_PACK_OPENING:
            if self.pack_zoomed:
                if inp["cancel"] or inp["interact"]:
                    self.pack_zoomed = False
                    pygame.time.wait(200)
            else:
                if inp["dx"] != 0:
                    self.pack_selected_index += inp["dx"]
                    count = len(self.current_pack)
                    if self.pack_selected_index < 0: self.pack_selected_index = count - 1
                    if self.pack_selected_index >= count: self.pack_selected_index = 0
                    pygame.time.wait(150)
                
                if inp["interact"]:
                    self.pack_zoomed = True
                    pygame.time.wait(200)

                elif inp["cancel"]:
                    self.state = STATE_OVERWORLD
                    if self.shop_first_time:
                        self.shop_first_time = False
                        self.dialogue_lines = ["You received 3 Starter Packs!", "Come back to buy more for 10 coins."]
                        self.state = STATE_DIALOGUE
                    else:
                        # Return to shop dialogue to buy more
                        self.enter_shop()

        # --- COLLECTION STATE ---
        elif self.state == STATE_COLLECTION:
            if inp["cancel"] or inp["start"]:
                self.state = STATE_MENU # Go back to Menu instead of Overworld
                pygame.time.wait(200)

            # Navigation
            dx, dy = inp["dx"], inp["dy"]
            if dx != 0 or dy != 0:
                cols = 5
                total_cards = len(self.inventory)
                
                if total_cards > 0:
                    # Move cursor
                    self.collection_cursor_index += dx + dy * cols
                    
                    # Clamp cursor
                    if self.collection_cursor_index < 0: self.collection_cursor_index = 0
                    if self.collection_cursor_index >= total_cards: self.collection_cursor_index = total_cards - 1
                    
                    # Update scroll to keep cursor visible
                    row = self.collection_cursor_index // cols
                    visible_rows = 3
                    
                    if row < self.collection_scroll:
                        self.collection_scroll = row
                    elif row >= self.collection_scroll + visible_rows:
                        self.collection_scroll = row - visible_rows + 1
                    
                    pygame.time.wait(150)
                
        # --- MENU STATE ---
        elif self.state == STATE_MENU:
            if inp["cancel"] or inp["start"]:
                self.state = STATE_OVERWORLD
                pygame.time.wait(200)

            if inp["dy"] != 0:
                self.menu_index += inp["dy"]
                if self.menu_index < 0: self.menu_index = 3
                if self.menu_index > 3: self.menu_index = 0
                pygame.time.wait(150)
            
            if inp["interact"]:
                if self.menu_index == 0: # Collection
                    self.state = STATE_COLLECTION
                elif self.menu_index == 1: # Decks
                    self.state = STATE_DECK_SELECT
                elif self.menu_index == 2: # Save
                    self.save_game()
                    self.dialogue_lines = ["Game Saved!"]
                    self.state = STATE_DIALOGUE
                    self.dialogue_callback = lambda: setattr(self, 'state', STATE_MENU)
                elif self.menu_index == 3: # Exit
                    self.state = STATE_TITLE
                pygame.time.wait(200)

        # --- DECK SELECT STATE ---
        elif self.state == STATE_DECK_SELECT:
            if inp["cancel"]:
                self.state = STATE_MENU
                pygame.time.wait(200)

            if inp["dy"] != 0:
                self.deck_select_index += inp["dy"]
                max_idx = len(self.decks) # New Deck option is last
                if self.deck_select_index < 0: self.deck_select_index = max_idx
                if self.deck_select_index > max_idx: self.deck_select_index = 0
                pygame.time.wait(150)

            if inp["interact"]:
                if self.deck_select_index == len(self.decks):
                    # Create New Deck
                    self.decks.append(Deck(f"Deck {len(self.decks)+1}"))
                    self.active_deck_index = len(self.decks) - 1
                    self.current_editing_deck = self.decks[-1]
                    self.state = STATE_DECK_EDIT
                else:
                    # Select/Edit Deck
                    self.active_deck_index = self.deck_select_index
                    self.current_editing_deck = self.decks[self.deck_select_index]
                    self.state = STATE_DECK_EDIT
                pygame.time.wait(200)

        # --- TOURNAMENT STATE ---
        elif self.state == STATE_TOURNAMENT:
            if inp["cancel"]:
                self.state = STATE_OVERWORLD
                pygame.time.wait(200)
            elif inp["interact"]:
                self.state = STATE_BATTLE_SIM
                pygame.time.wait(200)

        # --- BATTLE SIM STATE ---
        elif self.state == STATE_BATTLE_SIM:
            if inp["cancel"]: # Surrender
                self.state = STATE_TOURNAMENT
                self.dialogue_lines = ["You surrendered the match."]
                self.state = STATE_DIALOGUE
                self.dialogue_callback = lambda: setattr(self, 'state', STATE_TOURNAMENT)
            
            elif inp["start"]: # Win (Space)
                self.coins += 20
                if self.tournament_rank < 6:
                    self.tournament_rank += 1
                self.dialogue_lines = [
                    "Victory!", 
                    f"You earned 20 Coins!", 
                    f"Rank: {['Bronze', 'Silver', 'Gold', 'Platinum', 'Diamond', 'Master', 'Kingdom Crown'][self.tournament_rank]}"
                ]
                self.state = STATE_DIALOGUE
                self.dialogue_callback = lambda: setattr(self, 'state', STATE_TOURNAMENT)

        # --- NPC CHOICE STATE ---
        elif self.state == STATE_NPC_CHOICE:
            if inp["cancel"]:
                self.state = STATE_OVERWORLD
                self.current_interacting_npc = None
            
            if inp["dy"] != 0:
                self.npc_choice_index += inp["dy"]
                if self.npc_choice_index < 0: self.npc_choice_index = 1
                if self.npc_choice_index > 1: self.npc_choice_index = 0
                pygame.time.wait(150)
                
            if inp["interact"]:
                if self.npc_choice_index == 0: # Trade
                    self.state = STATE_TRADE
                    self.trade_cursor = 0
                elif self.npc_choice_index == 1: # Duel
                    # Setup duel (for now just go to Battle Sim)
                    # Ideally we set opponent name
                    self.state = STATE_BATTLE_SIM
                pygame.time.wait(200)

        # --- TRADE STATE ---
        elif self.state == STATE_TRADE:
            if inp["cancel"]:
                self.state = STATE_NPC_CHOICE
                pygame.time.wait(200)
                
            # Grid Navigation (NPC Inventory)
            npc = self.current_interacting_npc
            if npc and npc.inventory:
                cols = 5
                if inp["dx"] != 0:
                    self.trade_cursor += inp["dx"]
                if inp["dy"] != 0:
                    self.trade_cursor += inp["dy"] * cols
                    
                # Clamp
                if self.trade_cursor < 0: self.trade_cursor = 0
                if self.trade_cursor >= len(npc.inventory): self.trade_cursor = len(npc.inventory) - 1
                
                if inp["dx"] != 0 or inp["dy"] != 0:
                    pygame.time.wait(150)
                
                if inp["interact"]:
                    # Buy Card
                    card = npc.inventory[self.trade_cursor]
                    cost = 50 if card.rarity == Rarity.EPIC else (25 if card.rarity == Rarity.RARE else 10)
                    
                    if self.coins >= cost:
                        self.coins -= cost
                        self.inventory.append(card)
                        # Remove from NPC? Maybe not, infinite stock or one-time?
                        # Let's remove it to simulate trading
                        npc.inventory.pop(self.trade_cursor)
                        if self.trade_cursor >= len(npc.inventory):
                            self.trade_cursor = max(0, len(npc.inventory) - 1)
                        
                        # Feedback
                        # Ideally flash screen or sound
                    else:
                        # Not enough coins
                        pass
                    pygame.time.wait(200)

    def check_interaction(self):
        # Interact with tile in front of player
        dx, dy = 0, 0
        if self.facing == "up": dy = -1
        elif self.facing == "down": dy = 1
        elif self.facing == "left": dx = -1
        elif self.facing == "right": dx = 1
        
        tx = self.grid_x + dx
        ty = self.grid_y + dy
        
        # Check NPCs
        for npc in self.npcs:
            if npc.x == tx and npc.y == ty:
                self.start_npc_interaction(npc)
                return

        if 0 <= tx < self.map_width and 0 <= ty < self.map_height:
            tile = self.tile_map[ty][tx]
            if tile == TILE_SHOP_ENTRANCE:
                self.enter_shop()
            elif tile == TILE_ARENA:
                self.enter_arena()

    def start_npc_interaction(self, npc):
        self.current_interacting_npc = npc
        self.npc_choice_index = 0
        self.state = STATE_NPC_CHOICE

    def enter_arena(self):
        self.state = STATE_TOURNAMENT

    def enter_shop(self):
        self.state = STATE_DIALOGUE
        if self.shop_first_time:
            self.dialogue_lines = [
                "MERCHANT: Welcome to the Desert Bazaar!",
                "Here is a gift for a new traveler.",
                "Received 3 Starter Packs! (Press A)"
            ]
        else:
            self.dialogue_lines = [
                f"MERCHANT: Welcome back! Coins: {self.coins}",
                "Would you like to buy a pack? (10 Coins)",
                "(Press A to Buy, B to Leave)"
            ]

    def open_pack(self, pack_type):
        self.state = STATE_PACK_OPENING
        self.current_pack = []
        self.pack_selected_index = 0
        self.pack_zoomed = False
        
        if pack_type == "starter":
            # Give 3 regular packs
            for _ in range(3):
                new_cards = generate_pack("regular")
                self.current_pack.extend(new_cards)
                self.inventory.extend(new_cards)
        else:
            new_cards = generate_pack(pack_type)
            self.current_pack.extend(new_cards)
            self.inventory.extend(new_cards)
            
    # --- DRAWING ---

    def draw_selection_aura(self, x, y, w, h):
        # Create a glow effect with multiple transparent layers
        glow_color = (0, 191, 255) # Deep Sky Blue
        
        # --- Pulse Animation ---
        t = pygame.time.get_ticks() / 500.0 # Speed
        pulse = (math.sin(t) + 1) * 0.5 # 0.0 to 1.0
        
        # Outer glow (faint, wide) - Pulse alpha
        alpha_outer = 30 + int(pulse * 20) # 30-50
        draw_rect_alpha(self.screen, (*glow_color, alpha_outer), (x - 6, y - 6, w + 12, h + 12), border_radius=12)
        
        # Mid glow
        alpha_mid = 80 + int(pulse * 40) # 80-120
        draw_rect_alpha(self.screen, (*glow_color, alpha_mid), (x - 4, y - 4, w + 8, h + 8), border_radius=10)
        
        # Inner/Brightest border
        pygame.draw.rect(self.screen, glow_color, (x - 2, y - 2, w + 4, h + 4), 2, border_radius=9)

    def draw_card(self, card, x, y, w=CARD_WIDTH, h=CARD_HEIGHT, hover=False, surface=None, show_rarity=False):
        target = surface if surface else self.screen
        
        # --- Constants for Styling ---
        COLOR_FRAME_OUTER = (184, 134, 11)
        COLOR_FRAME_MID = (255, 215, 0)
        COLOR_FRAME_INNER = (218, 165, 32)
        COLOR_CARD_BG = (40, 40, 50)
        COLOR_TEXT_HEADER = (255, 255, 255)
        
        # --- 1. Background Frame (Stylized) ---
        # Outer Border
        pygame.draw.rect(target, COLOR_FRAME_OUTER, (x, y, w, h), border_radius=8)
        # Mid Highlight
        pygame.draw.rect(target, COLOR_FRAME_MID, (x+2, y+2, w-4, h-4), border_radius=6)
        # Inner Shadow
        pygame.draw.rect(target, COLOR_FRAME_INNER, (x+4, y+4, w-8, h-8), border_radius=5)
        
        # Card Body (Dark Background)
        body_rect = (x+6, y+6, w-12, h-12)
        pygame.draw.rect(target, COLOR_CARD_BG, body_rect, border_radius=4)
        
        # --- 2. Header (Name) ---
        # Metallic Header Bar
        header_h = 22
        header_rect = (x+8, y+8, w-16, header_h)
        # Gradient simulation for header
        pygame.draw.rect(target, (60, 60, 70), header_rect, border_top_left_radius=4, border_top_right_radius=4)
        pygame.draw.rect(target, (80, 80, 90), (x+8, y+8, w-16, header_h//2), border_top_left_radius=4, border_top_right_radius=4)
        
        # --- 3. Cost (Top Left) ---
        # Reduced size: Radius 12
        cx, cy = x + 16, y + 16 # Top Left corner
        radius = 12
        
        # Shadow
        pygame.draw.circle(target, (0, 0, 0), (cx+1, cy+1), radius)
        # Main Gold Circle
        pygame.draw.circle(target, (218, 165, 32), (cx, cy), radius)
        # Highlight (Shine)
        pygame.draw.circle(target, (255, 223, 0), (cx-3, cy-3), radius//2)
        
        cost_surf = self.stat_font.render(str(card.cost), True, (0, 0, 0))
        target.blit(cost_surf, (cx - cost_surf.get_width()//2, cy - cost_surf.get_height()//2))
        
        # Name Text (Shifted)
        name_surf = self.card_font.render(card.name, True, COLOR_TEXT_HEADER)
        # Shadow
        name_shadow = self.card_font.render(card.name, True, (0,0,0))
        
        # Shift past the cost circle (approx 24px wide + margin)
        text_x = x + 32
        target.blit(name_shadow, (text_x + 1, y + 12 + 1))
        target.blit(name_surf, (text_x, y + 12))
        
        # --- 4. Art Box ---
        art_y = y + 34
        art_h = h // 2 - 10
        art_rect = pygame.Rect(x + 10, art_y, w - 20, art_h)
        
        # Border for Art
        pygame.draw.rect(target, (0,0,0), (art_rect.x-1, art_rect.y-1, art_rect.w+2, art_rect.h+2))
        
        # Placeholder Art or Cropped Image
        if hasattr(self, "card_assets") and card.name in self.card_assets:
            img = self.card_assets[card.name]
            # Scale to fit width, crop height if needed
            scale = art_rect.width / img.get_width()
            new_h = int(img.get_height() * scale)
            img = pygame.transform.scale(img, (art_rect.width, new_h))
            
            # Center crop vertically
            crop_y = (new_h - art_h) // 2
            if crop_y < 0: crop_y = 0
            
            target.set_clip(art_rect)
            target.blit(img, (art_rect.x, art_rect.y - crop_y))
            target.set_clip(None)
        else:
            # Draw Type Icon/Color based on type
            type_color = (100, 100, 100)
            if card.card_type.name == "UNIT": type_color = (150, 80, 80)
            elif card.card_type.name == "SPELL": type_color = (80, 150, 150)
            elif card.card_type.name == "TRAP": type_color = (150, 80, 150)
            
            pygame.draw.rect(target, type_color, art_rect)
            
        # --- 5. Type Bar ---
        type_y = art_y + art_h + 2
        type_h = 14
        # Beveled bar
        pygame.draw.rect(target, (180, 170, 160), (x+10, type_y, w-20, type_h))
        pygame.draw.rect(target, (160, 150, 140), (x+10, type_y+type_h//2, w-20, type_h//2))
        
        type_str = f"[{card.card_type.name}]"
        if hasattr(card, "subtypes") and card.subtypes:
             type_str += f" / {card.subtypes[0]}"
        elif hasattr(card, "subtype") and card.subtype: # Legacy check
             type_str += f" / {card.subtype.name}"
             
        # Use tiny_font (10px)
        type_surf = self.tiny_font.render(type_str, True, (0, 0, 0))
        target.blit(type_surf, (x + w - 15 - type_surf.get_width(), type_y + 1)) 
        
        # --- 6. Effect Box ---
        effect_y = type_y + type_h + 4
        # Calculate height: (y + h) is bottom of card. We want some margin (e.g. 8px)
        effect_h = (y + h - 8) - effect_y 
        effect_rect = pygame.Rect(x + 12, effect_y, w - 24, max(0, effect_h))
        
        # Background for text
        if effect_h > 0:
            draw_rect_alpha(target, (255, 255, 255, 200), effect_rect) # Light translucent bg
        
        # Wrap Text
        # Construct Description
        desc_text = ""
        
        # Passives
        if hasattr(card, "passives") and card.passives:
            p_names = [p.name.replace("_", " ").title() for p in card.passives]
            desc_text += ", ".join(p_names) + "\n"
            
        # Effects
        if hasattr(card, "effects") and card.effects:
            for effect in card.effects:
                if hasattr(effect, "description"):
                    desc_text += effect.description + "\n"
                    
        # Fallback to Flavor Text
        if not desc_text.strip() and hasattr(card, "flavor_text"):
             desc_text = card.flavor_text
             
        words = desc_text.replace("\n", " \n ").split(' ')
        lines = []
        current_line = []
        
        for word in words:
            if word == "\n":
                lines.append(' '.join(current_line))
                current_line = []
                continue
                
            test_line = ' '.join(current_line + [word])
            if self.card_font.size(test_line)[0] < effect_rect.w - 4:
                current_line.append(word)
            else:
                lines.append(' '.join(current_line))
                current_line = [word]
        lines.append(' '.join(current_line))
        
        # Render Lines
        line_y = effect_rect.y + 4
        for line in lines[:6]: # Limit lines
            txt = self.card_font.render(line, True, (0, 0, 0))
            target.blit(txt, (effect_rect.x + 2, line_y))
            line_y += 12
            
        # --- 7. Stats (Atk/Def) ---
        if card.card_type.name == "UNIT":
            # Get stats (handle Instance vs Template)
            atk = card.attack if hasattr(card, "attack") else getattr(card, "base_attack", 0)
            dfe = card.defense if hasattr(card, "defense") else getattr(card, "base_defense", 0)

            # Bottom Corners
            
            # ATK (Left)
            atk_x, atk_y = x + 16, y + h - 16
            # Diamond Shape
            pts = [(atk_x, atk_y-10), (atk_x+10, atk_y), (atk_x, atk_y+10), (atk_x-10, atk_y)]
            pygame.draw.polygon(target, (200, 50, 50), pts) # Red
            pygame.draw.polygon(target, (0, 0, 0), pts, 1) # Border
            
            atk_surf = self.stat_font.render(str(atk), True, (255, 255, 255))
            target.blit(atk_surf, (atk_x - atk_surf.get_width()//2, atk_y - atk_surf.get_height()//2))
            
            # DEF (Right)
            def_x, def_y = x + w - 16, y + h - 16
            # Shield Shape
            pts = [(def_x-8, def_y-10), (def_x+8, def_y-10), (def_x+8, def_y), (def_x, def_y+10), (def_x-8, def_y)]
            pygame.draw.polygon(target, (50, 50, 200), pts) # Blue
            pygame.draw.polygon(target, (0, 0, 0), pts, 1) # Border
            
            def_surf = self.stat_font.render(str(dfe), True, (255, 255, 255))
            target.blit(def_surf, (def_x - def_surf.get_width()//2, def_y - def_surf.get_height()//2))
            
        # --- 8. Rarity ---
        if show_rarity:
            rarity_str = card.rarity.name if hasattr(card, "rarity") else "COMMON"
            r_surf = self.card_font.render(rarity_str, True, (255, 255, 255))
            # Draw with shadow on frame
            r_shadow = self.card_font.render(rarity_str, True, (0, 0, 0))
            target.blit(r_shadow, (x + w//2 - r_surf.get_width()//2 + 1, y + h - 14 + 1))
            target.blit(r_surf, (x + w//2 - r_surf.get_width()//2, y + h - 14))

        # --- 9. Selection/Hover ---
        if hover:
            # Simple fallback if not using Aura
            pygame.draw.rect(target, (0, 0, 0), (x, y, w, h), 2, border_radius=8)

    def draw_overworld_bg(self):
        self.screen.fill(COLOR_BG)
        
        # Center camera on player
        camera_x = self.pixel_x + TILE_SIZE//2 - SCREEN_WIDTH//2
        camera_y = self.pixel_y + TILE_SIZE//2 - SCREEN_HEIGHT//2
        
        # Draw Map
        for y in range(self.map_height):
            for x in range(self.map_width):
                draw_x = x * TILE_SIZE - camera_x
                draw_y = y * TILE_SIZE - camera_y
                
                # Culling (keep a bit of margin)
                if draw_x < -TILE_SIZE*2 or draw_x > SCREEN_WIDTH+TILE_SIZE or draw_y < -TILE_SIZE*2 or draw_y > SCREEN_HEIGHT+TILE_SIZE:
                    continue
                
                # Floor
                # Use sprites if available, otherwise fallback to colors
                sand_sprite = self.assets.get("sand_a") if (x + y) % 2 == 0 else self.assets.get("sand_b")
                if sand_sprite:
                    self.screen.blit(sand_sprite, (draw_x, draw_y))
                else:
                    color = COLOR_SAND_A if (x + y) % 2 == 0 else COLOR_SAND_B
                    pygame.draw.rect(self.screen, color, (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                
                # Objects
                tile = self.tile_map[y][x]
                if tile == TILE_TENT:
                    if self.assets.get("tent"):
                        self.screen.blit(self.assets["tent"], (draw_x, draw_y))
                    else:
                        pygame.draw.rect(self.screen, COLOR_WALL, (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                        pygame.draw.polygon(self.screen, (160, 120, 60), [
                            (draw_x, draw_y + TILE_SIZE), 
                            (draw_x + TILE_SIZE//2, draw_y), 
                            (draw_x + TILE_SIZE, draw_y + TILE_SIZE)
                        ])
                elif tile == TILE_SHOP_ENTRANCE:
                    if self.assets.get("shop"):
                        self.screen.blit(self.assets["shop"], (draw_x, draw_y))
                    else:
                        pygame.draw.rect(self.screen, (80, 50, 20), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                        text = self.small_font.render("SHOP", True, COLOR_TEXT)
                        self.screen.blit(text, (draw_x + 2, draw_y + 10))
                elif tile == TILE_ARENA:
                    if self.assets.get("arena"):
                        self.screen.blit(self.assets["arena"], (draw_x, draw_y))
                    else:
                        pygame.draw.rect(self.screen, (100, 20, 20), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                        text = self.small_font.render("ARENA", True, COLOR_TEXT)
                        self.screen.blit(text, (draw_x, draw_y + 10))
                elif tile == TILE_OBSTACLE:
                    if self.assets.get("cactus"):
                        self.screen.blit(self.assets["cactus"], (draw_x, draw_y))
                    else:
                        pygame.draw.rect(self.screen, (34, 139, 34), (draw_x + 10, draw_y + 10, 20, 20)) # Cactus
        
        # Draw NPCs
        for npc in self.npcs:
            nx = npc.x * TILE_SIZE - camera_x
            ny = npc.y * TILE_SIZE - camera_y
            
            if -TILE_SIZE < nx < SCREEN_WIDTH and -TILE_SIZE < ny < SCREEN_HEIGHT:
                # Use player sprite tinted or something for now, or just same sprite
                if self.assets.get("npc_traveler"):
                    self.screen.blit(self.assets["npc_traveler"], (nx + 4, ny + 4))
                else:
                    pygame.draw.rect(self.screen, (200, 100, 100), (nx + 4, ny + 4, 32, 32), border_radius=4)
                
                # Name tag
                name_surf = self.small_font.render(npc.name, True, (255, 255, 255))
                draw_rect_alpha(self.screen, (0, 0, 0, 100), (nx, ny - 15, name_surf.get_width() + 4, 15))
                self.screen.blit(name_surf, (nx + 2, ny - 15))

        # Draw Player
        px = self.pixel_x - camera_x
        py = self.pixel_y - camera_y
        
        if self.assets.get("player"):
            # Simple facing flip
            img = self.assets["player"]
            if self.facing == "left":
                img = pygame.transform.flip(img, True, False)
            elif self.facing == "right":
                pass # Default is usually right or down, assume right or handle spritesheet later
            elif self.facing == "up":
                pass # Back view? For now just use front
            
            self.screen.blit(img, (px + 4, py + 4)) # +4 because sprite is 32x32 and tile is 40x40
        else:
            pygame.draw.rect(self.screen, COLOR_PLAYER, (px + 4, py + 4, 32, 32), border_radius=4)
            
            # Draw Eyes (to show facing)
            eye_color = (255, 255, 255)
            if self.facing == "down":
                pygame.draw.rect(self.screen, eye_color, (px + 8, py + 20, 8, 4))
                pygame.draw.rect(self.screen, eye_color, (px + 24, py + 20, 8, 4))
            elif self.facing == "up":
                pass # Back of head
            elif self.facing == "left":
                pygame.draw.rect(self.screen, eye_color, (px + 4, py + 12, 4, 8))
            elif self.facing == "right":
                pygame.draw.rect(self.screen, eye_color, (px + 32, py + 12, 4, 8))

        # HUD
        self.draw_hud()

    def draw_npc_choice(self):
        npc = self.current_interacting_npc
        if not npc: return
        
        # Dialog Box
        rect = pygame.Rect(100, 150, SCREEN_WIDTH - 200, 300)
        draw_rect_alpha(self.screen, COLOR_UI_PANEL, rect)
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, rect, 2)
        
        # Header
        name_text = self.title_font.render(npc.name, True, COLOR_HIGHLIGHT)
        self.screen.blit(name_text, (rect.centerx - name_text.get_width()//2, rect.y + 20))
        
        greet_text = self.font.render("Greetings, traveler! What do you seek?", True, COLOR_TEXT)
        self.screen.blit(greet_text, (rect.centerx - greet_text.get_width()//2, rect.y + 70))
        
        # Options
        options = ["Trade", "Duel"]
        for i, opt in enumerate(options):
            y = rect.y + 150 + i * 60
            color = COLOR_HIGHLIGHT if i == self.npc_choice_index else COLOR_TEXT_DIM
            opt_surf = self.title_font.render(opt, True, color)
            self.screen.blit(opt_surf, (rect.centerx - opt_surf.get_width()//2, y))
            
            if i == self.npc_choice_index:
                pygame.draw.circle(self.screen, COLOR_HIGHLIGHT, (rect.centerx - opt_surf.get_width()//2 - 20, y + 15), 5)

    def draw_trade(self):
        # Background Overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        self.screen.blit(overlay, (0, 0))
        
        npc = self.current_interacting_npc
        if not npc: return
        
        # Header
        header_text = self.title_font.render(f"Trading with {npc.name}", True, COLOR_TEXT)
        self.screen.blit(header_text, (30, 20))
        
        coins_text = self.font.render(f"Your Coins: {self.coins}", True, (255, 215, 0))
        self.screen.blit(coins_text, (SCREEN_WIDTH - 200, 30))
        
        help_text = self.small_font.render("Arrow Keys: Select | Enter: Buy | Esc: Cancel", True, COLOR_TEXT_DIM)
        self.screen.blit(help_text, (30, SCREEN_HEIGHT - 30))
        
        # Grid Configuration
        card_w, card_h = CARD_WIDTH, CARD_HEIGHT
        gap_x, gap_y = 20, 20
        cols = 5
        
        start_x = 50
        start_y = 100
        
        if not npc.inventory:
            empty_text = self.font.render("Inventory Empty", True, COLOR_TEXT_DIM)
            self.screen.blit(empty_text, (SCREEN_WIDTH//2 - empty_text.get_width()//2, SCREEN_HEIGHT//2))
        
        for i, card in enumerate(npc.inventory):
            col = i % cols
            row = i // cols
            
            x = start_x + col * (card_w + gap_x)
            y = start_y + row * (card_h + gap_y)
            
            hover = (i == self.trade_cursor)
            self.draw_card(card, x, y, card_w, card_h, hover=False)
            if hover:
                self.draw_selection_aura(x, y, card_w, card_h)
            
            # Price Tag
            cost = 50 if card.rarity == Rarity.EPIC else (25 if card.rarity == Rarity.RARE else 10)
            price_color = (255, 215, 0) if self.coins >= cost else (200, 50, 50)
            
            price_bg = pygame.Rect(x + card_w//2 - 30, y + card_h - 25, 60, 20)
            pygame.draw.rect(self.screen, (0,0,0), price_bg)
            price_surf = self.small_font.render(f"{cost} G", True, price_color)
            self.screen.blit(price_surf, (price_bg.centerx - price_surf.get_width()//2, price_bg.centery - price_surf.get_height()//2))

    def draw(self):
        if self.state == STATE_TITLE:
            self.draw_title_screen()
            pygame.display.flip()
            return

        if self.state == STATE_PACK_OPENING:
            self.draw_pack_opening()
            return
            
        if self.state == STATE_NPC_CHOICE:
            self.draw_overworld_bg() # Draw BG first
            self.draw_npc_choice()
            return
            
        if self.state == STATE_TRADE:
            self.draw_overworld_bg() # Draw BG first
            self.draw_trade()
            return

        self.screen.fill(COLOR_BG)
        
        # Center camera on player
        camera_x = self.pixel_x + TILE_SIZE//2 - SCREEN_WIDTH//2
        camera_y = self.pixel_y + TILE_SIZE//2 - SCREEN_HEIGHT//2
        
        # Clamp camera
        # (Optional, but looks better if map is infinite or bounded with black)
        
        # Draw Map
        for y in range(self.map_height):
            for x in range(self.map_width):
                draw_x = x * TILE_SIZE - camera_x
                draw_y = y * TILE_SIZE - camera_y
                
                # Culling (keep a bit of margin)
                if draw_x < -TILE_SIZE*2 or draw_x > SCREEN_WIDTH+TILE_SIZE or draw_y < -TILE_SIZE*2 or draw_y > SCREEN_HEIGHT+TILE_SIZE:
                    continue
                
                # Floor
                # Use sprites if available, otherwise fallback to colors
                sand_sprite = self.assets.get("sand_a") if (x + y) % 2 == 0 else self.assets.get("sand_b")
                if sand_sprite:
                    self.screen.blit(sand_sprite, (draw_x, draw_y))
                else:
                    color = COLOR_SAND_A if (x + y) % 2 == 0 else COLOR_SAND_B
                    pygame.draw.rect(self.screen, color, (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                
                # Objects
                tile = self.tile_map[y][x]
                if tile == TILE_TENT:
                    if self.assets.get("tent"):
                        self.screen.blit(self.assets["tent"], (draw_x, draw_y))
                    else:
                        pygame.draw.rect(self.screen, COLOR_WALL, (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                        pygame.draw.polygon(self.screen, (160, 120, 60), [
                            (draw_x, draw_y + TILE_SIZE), 
                            (draw_x + TILE_SIZE//2, draw_y), 
                            (draw_x + TILE_SIZE, draw_y + TILE_SIZE)
                        ])
                elif tile == TILE_SHOP_ENTRANCE:
                    if self.assets.get("shop"):
                        self.screen.blit(self.assets["shop"], (draw_x, draw_y))
                    else:
                        pygame.draw.rect(self.screen, (80, 50, 20), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                        text = self.small_font.render("SHOP", True, COLOR_TEXT)
                        self.screen.blit(text, (draw_x + 2, draw_y + 10))
                elif tile == TILE_ARENA:
                    if self.assets.get("arena"):
                        self.screen.blit(self.assets["arena"], (draw_x, draw_y))
                    else:
                        pygame.draw.rect(self.screen, (100, 20, 20), (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
                        text = self.small_font.render("ARENA", True, COLOR_TEXT)
                        self.screen.blit(text, (draw_x, draw_y + 10))
                elif tile == TILE_OBSTACLE:
                    if self.assets.get("cactus"):
                        self.screen.blit(self.assets["cactus"], (draw_x, draw_y))
                    else:
                        pygame.draw.rect(self.screen, (34, 139, 34), (draw_x + 10, draw_y + 10, 20, 20)) # Cactus
        
        # Draw Player
        px = self.pixel_x - camera_x
        py = self.pixel_y - camera_y
        
        if self.assets.get("player"):
            # Simple facing flip
            img = self.assets["player"]
            if self.facing == "left":
                img = pygame.transform.flip(img, True, False)
            elif self.facing == "right":
                pass # Default is usually right or down, assume right or handle spritesheet later
            elif self.facing == "up":
                pass # Back view? For now just use front
            
            self.screen.blit(img, (px + 4, py + 4)) # +4 because sprite is 32x32 and tile is 40x40
        else:
            pygame.draw.rect(self.screen, COLOR_PLAYER, (px + 4, py + 4, 32, 32), border_radius=4)
            
            # Draw Eyes (to show facing)
            eye_color = (255, 255, 255)
            if self.facing == "down":
                pygame.draw.rect(self.screen, eye_color, (px + 8, py + 20, 8, 4))
                pygame.draw.rect(self.screen, eye_color, (px + 24, py + 20, 8, 4))
            elif self.facing == "up":
                pass # Back of head
            elif self.facing == "left":
                pygame.draw.rect(self.screen, eye_color, (px + 4, py + 12, 4, 8))
            elif self.facing == "right":
                pygame.draw.rect(self.screen, eye_color, (px + 32, py + 12, 4, 8))

        # HUD
        self.draw_hud()

        # States Overlay
        if self.state == STATE_DIALOGUE:
            self.draw_dialogue_box()
        elif self.state == STATE_MENU:
            self.draw_menu()
        elif self.state == STATE_COLLECTION:
            self.draw_collection_screen()
        elif self.state == STATE_DECK_SELECT:
            self.draw_deck_select()
        elif self.state == STATE_DECK_EDIT:
            self.draw_deck_edit()
        elif self.state == STATE_TOURNAMENT:
            self.draw_tournament()
        elif self.state == STATE_BATTLE_SIM:
            self.draw_battle_sim()
            
        pygame.display.flip()

    def draw_hud(self):
        # Coins
        coin_text = self.font.render(f"Coins: {self.coins}", True, COLOR_TEXT)
        bg_rect = coin_text.get_rect(topleft=(20, 20))
        bg_rect.inflate_ip(20, 10)
        draw_rect_alpha(self.screen, COLOR_UI_PANEL, bg_rect)
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, bg_rect, 1)
        self.screen.blit(coin_text, (30, 25))
        
        # Help
        help_text = self.small_font.render("Space: Menu", True, COLOR_TEXT_DIM)
        self.screen.blit(help_text, (20, SCREEN_HEIGHT - 30))

    def draw_dialogue_box(self):
        rect = pygame.Rect(50, SCREEN_HEIGHT - 180, SCREEN_WIDTH - 100, 150)
        draw_rect_alpha(self.screen, COLOR_UI_PANEL, rect)
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, rect, 2)
        
        y = rect.y + 20
        for line in self.dialogue_lines:
            text = self.font.render(line, True, COLOR_TEXT)
            self.screen.blit(text, (rect.x + 30, y))
            y += 35

    def draw_collection_screen(self):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill(COLOR_BG)
        self.screen.blit(overlay, (0, 0))
        
        # Header
        header_rect = pygame.Rect(0, 0, SCREEN_WIDTH, 60)
        draw_rect_alpha(self.screen, COLOR_UI_PANEL, header_rect)
        title = self.title_font.render("COLLECTION", True, COLOR_TEXT)
        self.screen.blit(title, (30, 10))
        
        count_text = self.small_font.render(f"Total Cards: {len(self.inventory)}", True, COLOR_TEXT_DIM)
        self.screen.blit(count_text, (SCREEN_WIDTH - 200, 25))
        
        # Grid Configuration
        card_w, card_h = CARD_WIDTH, CARD_HEIGHT
        gap_x, gap_y = 20, 20
        cols = 5
        rows = 3
        
        start_index = self.collection_scroll * cols
        
        # Calculate grid position to center it
        grid_w = cols * card_w + (cols - 1) * gap_x
        grid_h = rows * card_h + (rows - 1) * gap_y
        
        start_x = (SCREEN_WIDTH - grid_w) // 2
        start_y = 100
        
        for i in range(cols * rows):
            idx = start_index + i
            if idx >= len(self.inventory): break
            
            card = self.inventory[idx]
            
            col = i % cols
            row = i // cols
            
            x = start_x + col * (card_w + gap_x)
            y = start_y + row * (card_h + gap_y)
            
            self.draw_card(card, x, y, card_w, card_h)
            
            if idx == self.collection_cursor_index:
                self.draw_selection_aura(x, y, card_w, card_h)
            
        # Scroll Indicator
        total_rows = (len(self.inventory) + cols - 1) // cols
        if total_rows > rows:
            scroll_info = f"Row {self.collection_scroll + 1}/{max(1, total_rows - rows + 1)}"
            scroll_txt = self.small_font.render(scroll_info, True, COLOR_TEXT_DIM)
            self.screen.blit(scroll_txt, (SCREEN_WIDTH - 150, SCREEN_HEIGHT - 30))

    def draw_title_screen(self):
        self.screen.fill(COLOR_BG)
        
        # Title
        title = self.title_font.render("KINGDOM OF GAMES", True, COLOR_TEXT)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 100))
        
        # Options
        options = ["Continue", "New Game", "Multiplayer", "Settings", "Credits"]
        start_y = 250
        
        for i, option in enumerate(options):
            color = COLOR_TEXT
            if i == self.title_index:
                color = COLOR_HIGHLIGHT
                
            # Dim "Continue" if no save
            if i == 0:
                if not os.path.exists("save_data.json"):
                     color = COLOR_TEXT_DIM
                     if i == self.title_index: color = (100, 150, 200) # Dim highlight
            
            text = self.font.render(option, True, color)
            self.screen.blit(text, (SCREEN_WIDTH//2 - text.get_width()//2, start_y + i * 50))
            
    def draw_menu(self):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))
        
        # Menu Box
        width = 200
        height = 250
        x = (SCREEN_WIDTH - width) // 2
        y = (SCREEN_HEIGHT - height) // 2
        
        rect = pygame.Rect(x, y, width, height)
        draw_rect_alpha(self.screen, COLOR_UI_PANEL, rect)
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, rect, 2)
        
        options = ["Collection", "Decks", "Save", "Exit"]
        
        for i, option in enumerate(options):
            color = COLOR_TEXT
            if i == self.menu_index:
                color = COLOR_HIGHLIGHT
                # Draw cursor/highlight bg
                cursor_rect = pygame.Rect(x + 10, y + 20 + i * 50, width - 20, 40)
                draw_rect_alpha(self.screen, (56, 189, 248, 50), cursor_rect)
            
            text = self.font.render(option, True, color)
            text_rect = text.get_rect(center=(x + width // 2, y + 40 + i * 50))
            self.screen.blit(text, text_rect)

    def draw_deck_select(self):
        self.screen.fill(COLOR_BG)
        
        title = self.title_font.render("DECK SELECTION", True, COLOR_TEXT)
        self.screen.blit(title, (50, 30))
        
        start_y = 100
        for i, deck in enumerate(self.decks):
            color = COLOR_TEXT
            if i == self.deck_select_index:
                color = COLOR_HIGHLIGHT
                # Draw Aura around the row
                row_w = 400
                row_h = 30
                self.draw_selection_aura(80 - 10, start_y + i * 40 - 5, row_w, row_h)
                
            text = self.font.render(f"{deck.name} ({deck.count} cards)", True, color)
            self.screen.blit(text, (80, start_y + i * 40))
            
            if i == self.active_deck_index:
                # Indicate active deck
                pygame.draw.circle(self.screen, (0, 255, 0), (60, start_y + i * 40 + 12), 5)

        # New Deck Option
        color = COLOR_TEXT
        if self.deck_select_index == len(self.decks):
            color = COLOR_HIGHLIGHT
        text = self.font.render("+ New Deck", True, color)
        self.screen.blit(text, (80, start_y + len(self.decks) * 40))
        
        help_text = self.small_font.render("Enter: Edit   Esc: Back", True, COLOR_TEXT_DIM)
        self.screen.blit(help_text, (50, SCREEN_HEIGHT - 40))

    def draw_deck_edit(self):
        self.screen.fill(COLOR_BG)
        
        # Header
        deck_name = self.current_editing_deck.name if self.current_editing_deck else "Deck"
        title = self.title_font.render(f"EDITING: {deck_name}", True, COLOR_TEXT)
        self.screen.blit(title, (30, 20))
        
        count_text = self.small_font.render(f"Cards: {self.current_editing_deck.count}", True, COLOR_TEXT_DIM)
        self.screen.blit(count_text, (SCREEN_WIDTH - 150, 30))
        
        # Layout
        margin = 20
        # Make room for preview at top
        list_start_y = 220 
        panel_width = (SCREEN_WIDTH - margin * 3) // 2
        panel_height = SCREEN_HEIGHT - list_start_y - 20
        
        left_panel = pygame.Rect(margin, list_start_y, panel_width, panel_height)
        right_panel = pygame.Rect(margin * 2 + panel_width, list_start_y, panel_width, panel_height)
        
        # Draw Panels
        draw_rect_alpha(self.screen, (30, 41, 59, 100), left_panel)
        draw_rect_alpha(self.screen, (30, 41, 59, 100), right_panel)
        
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, left_panel, 2)
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, right_panel, 2)
        
        # Highlight Active Panel
        if self.deck_edit_mode == "pool":
            pygame.draw.rect(self.screen, COLOR_HIGHLIGHT, left_panel, 2)
        else:
            pygame.draw.rect(self.screen, COLOR_HIGHLIGHT, right_panel, 2)
            
        # Titles
        self.screen.blit(self.font.render("Collection", True, COLOR_TEXT), (left_panel.x + 10, left_panel.y - 30))
        self.screen.blit(self.font.render("Deck", True, COLOR_TEXT), (right_panel.x + 10, right_panel.y - 30))
        
        # --- Left Panel: Collection ---
        visible_items = 10 # Reduced due to preview space
        item_height = 30
        
        # Calculate pool list (unique cards)
        # For simplicity, we just iterate inventory. 
        # Ideally we should group by name.
        # Let's group by name for the display logic
        pool_counts = Counter(c.name for c in self.inventory)
        deck_counts = Counter(c.name for c in self.current_editing_deck.cards)
        
        # We need a consistent list of unique cards for the cursor
        unique_cards = sorted(list({c.name: c for c in self.inventory}.values()), key=lambda x: x.name)
        
        # Adjust cursor if out of bounds (due to grouping)
        if self.deck_pool_cursor >= len(unique_cards): self.deck_pool_cursor = max(0, len(unique_cards) - 1)
        
        start_idx = max(0, self.deck_pool_cursor - 4) # Adjust scroll center
        
        for i in range(visible_items):
            idx = start_idx + i
            if idx >= len(unique_cards): break
            
            card = unique_cards[idx]
            y = left_panel.y + 10 + i * item_height
            
            color = COLOR_TEXT
            if idx == self.deck_pool_cursor and self.deck_edit_mode == "pool":
                color = COLOR_HIGHLIGHT
                # Draw Aura around the row
                row_w = left_panel.width - 20
                row_h = 24
                self.draw_selection_aura(left_panel.x + 10, y, row_w, row_h)
                
            name_text = self.small_font.render(card.name, True, color)
            self.screen.blit(name_text, (left_panel.x + 10, y))
            
            # Counts
            owned = pool_counts[card.name]
            in_deck = deck_counts[card.name]
            count_str = f"{in_deck}/{owned}"
            count_text = self.small_font.render(count_str, True, COLOR_TEXT_DIM)
            self.screen.blit(count_text, (left_panel.right - 50, y))

        # --- Right Panel: Deck ---
        # List all cards in deck
        deck_cards = sorted(self.current_editing_deck.cards, key=lambda x: x.name)
        
        if self.deck_list_cursor >= len(deck_cards): self.deck_list_cursor = max(0, len(deck_cards) - 1)
        start_idx_deck = max(0, self.deck_list_cursor - 4)
        
        for i in range(visible_items):
            idx = start_idx_deck + i
            if idx >= len(deck_cards): break
            
            card = deck_cards[idx]
            y = right_panel.y + 10 + i * item_height
            
            color = COLOR_TEXT
            if idx == self.deck_list_cursor and self.deck_edit_mode == "deck":
                color = COLOR_HIGHLIGHT
                # Draw Aura around the row
                row_w = right_panel.width - 20
                row_h = 24
                self.draw_selection_aura(right_panel.x + 10, y, row_w, row_h)
                
            name_text = self.small_font.render(card.name, True, color)
            self.screen.blit(name_text, (right_panel.x + 10, y))
            
            cost_text = self.small_font.render(str(card.cost), True, COLOR_TEXT_DIM)
            self.screen.blit(cost_text, (right_panel.right - 30, y))

        # --- Preview Selected Card ---
        selected_card = None
        if self.deck_edit_mode == "pool" and unique_cards:
            selected_card = unique_cards[self.deck_pool_cursor]
        elif self.deck_edit_mode == "deck" and deck_cards:
            selected_card = deck_cards[self.deck_list_cursor]
            
        if selected_card:
            # Draw Preview in Top Center
            cw, ch = CARD_WIDTH, CARD_HEIGHT
            px, py = SCREEN_WIDTH // 2 - cw // 2, 50
            
            self.draw_card(selected_card, px, py, cw, ch)
            
            # Info Text next to preview
            info_x = px + cw + 20
            info_y = py
            self.screen.blit(self.font.render(selected_card.name, True, border_color), (info_x, info_y))
            info_y += 30
            self.screen.blit(self.small_font.render(f"Type: {selected_card.card_type.name} - {selected_card.subtype.name}", True, COLOR_TEXT_DIM), (info_x, info_y))
            info_y += 20
            self.screen.blit(self.small_font.render(f"Cost: {selected_card.cost}", True, COLOR_TEXT), (info_x, info_y))
            info_y += 20
            if selected_card.flavor_text:
                 # Wrap flavor text simply
                 words = selected_card.flavor_text.split()
                 line = ""
                 for word in words:
                     if len(line + word) > 30:
                         self.screen.blit(self.small_font.render(line, True, COLOR_TEXT_DIM), (info_x, info_y))
                         info_y += 15
                         line = word + " "
                     else:
                         line += word + " "
                 self.screen.blit(self.small_font.render(line, True, COLOR_TEXT_DIM), (info_x, info_y))

    def draw_tournament(self):
        self.screen.fill(COLOR_BG)
        
        title = self.title_font.render("KINGDOM ARENA", True, COLOR_TEXT)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 50))
        
        ranks = ["Bronze", "Silver", "Gold", "Platinum", "Diamond", "Master", "Kingdom Crown"]
        current_rank_name = ranks[min(self.tournament_rank, len(ranks)-1)]
        
        # Trophy Icon
        pygame.draw.circle(self.screen, (255, 215, 0), (SCREEN_WIDTH//2, 200), 60)
        pygame.draw.circle(self.screen, (200, 150, 0), (SCREEN_WIDTH//2, 200), 50)
        
        rank_text = self.font.render(f"Rank: {current_rank_name}", True, COLOR_HIGHLIGHT)
        self.screen.blit(rank_text, (SCREEN_WIDTH//2 - rank_text.get_width()//2, 300))
        
        info = self.small_font.render("Win battles to climb the ranks and earn coins!", True, COLOR_TEXT_DIM)
        self.screen.blit(info, (SCREEN_WIDTH//2 - info.get_width()//2, 350))
        
        prompt = self.font.render("Press Enter to Battle", True, COLOR_TEXT)
        self.screen.blit(prompt, (SCREEN_WIDTH//2 - prompt.get_width()//2, 450))
        
        esc = self.small_font.render("Press Esc to Leave", True, COLOR_TEXT_DIM)
        self.screen.blit(esc, (SCREEN_WIDTH//2 - esc.get_width()//2, 500))

    def draw_battle_sim(self):
        self.screen.fill((40, 10, 10)) # Dark red background
        
        title = self.title_font.render("BATTLE SIMULATION", True, COLOR_TEXT)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 50))
        
        vs_text = self.font.render("You VS Opponent", True, COLOR_TEXT)
        self.screen.blit(vs_text, (SCREEN_WIDTH//2 - vs_text.get_width()//2, 200))
        
        # Sim Controls
        win_text = self.font.render("Press SPACE to WIN (Simulated)", True, (100, 255, 100))
        lose_text = self.font.render("Press ESC to SURRENDER", True, (255, 100, 100))
        
        self.screen.blit(win_text, (SCREEN_WIDTH//2 - win_text.get_width()//2, 350))
        self.screen.blit(lose_text, (SCREEN_WIDTH//2 - lose_text.get_width()//2, 400))

    def draw_pack_opening(self):
        self.screen.fill(COLOR_BG)
        
        title = self.title_font.render("PACK OPENING", True, COLOR_TEXT)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 30))
        
        # Display Cards
        card_w, card_h = CARD_WIDTH, CARD_HEIGHT
        gap_x = 20
        gap_y = 20
        cols = 5
        
        total_cards = len(self.current_pack)
        rows = (total_cards + cols - 1) // cols
        
        grid_width = min(total_cards, cols) * card_w + (min(total_cards, cols) - 1) * gap_x
        grid_height = rows * card_h + (rows - 1) * gap_y
        
        start_x = (SCREEN_WIDTH - grid_width) // 2
        start_y = (SCREEN_HEIGHT - grid_height) // 2 + 10
        
        for i, card in enumerate(self.current_pack):
            row = i // cols
            col = i % cols
            
            x = start_x + col * (card_w + gap_x)
            y = start_y + row * (card_h + gap_y)
            
            # Highlight selected card
            is_selected = (i == self.pack_selected_index)
            
            # Draw card
            self.draw_card(card, x, y, card_w, card_h)
            
            if is_selected and not self.pack_zoomed:
                # Draw selection aura
                self.draw_selection_aura(x, y, card_w, card_h)
        
        # Instructions
        if not self.pack_zoomed:
            instr = self.small_font.render("Arrows: Select | Enter: Zoom | Esc: Done", True, COLOR_TEXT_DIM)
            self.screen.blit(instr, (SCREEN_WIDTH//2 - instr.get_width()//2, SCREEN_HEIGHT - 30))
        
        # Zoom Overlay
        if self.pack_zoomed and 0 <= self.pack_selected_index < len(self.current_pack):
            # Dim background
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 200))
            self.screen.blit(overlay, (0, 0))
            
            card = self.current_pack[self.pack_selected_index]
            
            # Draw Zoomed Card (Scale up from native resolution)
            zoom_scale = 2.5
            zw = int(card_w * zoom_scale)
            zh = int(card_h * zoom_scale)
            zx = (SCREEN_WIDTH - zw) // 2
            zy = (SCREEN_HEIGHT - zh) // 2
            
            # Render to temp surface first to preserve layout
            temp_surf = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
            self.draw_card(card, 0, 0, card_w, card_h, surface=temp_surf, show_rarity=True)
            
            # Scale up
            zoomed_surf = pygame.transform.smoothscale(temp_surf, (zw, zh))
            self.screen.blit(zoomed_surf, (zx, zy))
            
            # Close instructions
            close_txt = self.small_font.render("Press Enter or Esc to Close", True, COLOR_TEXT)
            self.screen.blit(close_txt, (SCREEN_WIDTH//2 - close_txt.get_width()//2, zy + zh + 20))

        pygame.display.flip()



    def run(self):
        while True:
            self.update()
            self.draw()
            self.clock.tick(FPS)

if __name__ == "__main__":
    game = Game()
    game.run()
