import pygame
import sys
import asyncio
from core.constants import *
from core.assets import AssetManager
from core.renderer import Fonts, Renderer
from core.input_handler import InputHandler
from systems.economy import Economy
from systems.sound_manager import SoundManager
from systems.pack_system import generate_pack
from systems.map_generator import generate_village_map, generate_npcs, generate_shop_interior
from systems.save_system import save_game, load_game
from states.title import TitleState
from states.overworld_state import OverworldState, Deck
from states.dialogue import DialogueState
from states.menu import MenuState
from states.shop import ShopState
from states.collection import CollectionState, DeckSelectState, DeckEditState
from states.tournament import TournamentState
from states.trade import NPCChoiceState, TradeState, PackOpenState
from states.match_state import MatchState
from states.settings_state import SettingsState


class Game:
    def __init__(self):
        # Pre-init mixer before pygame.init() for better audio latency
        pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Kingdom of Games")
        self.clock = pygame.time.Clock()

        self.asset_mgr = AssetManager()
        self.asset_mgr.load_all()

        fonts = Fonts()
        self.renderer = Renderer(self.screen, fonts, self.asset_mgr)
        self.input_handler = InputHandler()

        self.state = STATE_TITLE
        self.coins = 0
        self.inventory = []
        self.decks = []
        self.active_deck_index = 0
        self.shop_first_time = True
        self.tournament_rank = 0
        self.current_league = "Bronze"
        self.unlocked_leagues = ["Bronze"]
        self.expansion_released = False
        self.quest_flags = {}
        self.economy = None
        self.meta_cards = [] # List of card names that won tournaments
        self.qol_settings = {
            "reduced_motion": False,
            "screen_shake_scale": 1.0,
            "show_tutorial_hints": True,
            "show_fps": False,
            "compact_hud": False,
            "ui_scale": 1.0,
            "music_volume": 0.55,
            "sfx_volume": 0.55,
            "auto_save_after_duels": True,
        }
        self.settings_return_state = STATE_TITLE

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
        self.npcs = []
        self.is_interior = False
        self.saved_overworld = None

        self.dialogue_lines = []
        self.dialogue_callback = None
        self.current_pack = []
        self.pack_selected_index = 0
        self.pack_zoomed = False
        self.current_editing_deck = None
        self.current_interacting_npc = None
        self.trade_cursor = 0

        # Tournament tracking
        self.tournament_active = False
        self.tournament_round = 0       # 1-3 during a tournament
        self.tournament_wins = 0        # wins accumulated this tournament
        self.tournament_last_result = None   # "win" or "loss" after each round
        self.tournament_opponents = []  # 3 opponent names for current tournament
        self.tournament_prize = 0       # prize pool for current tournament
        self.tournament_won_league = "" # the league the player just won (for display)

        self.states = {
            "title": TitleState(self),
            "overworld": OverworldState(self),
            "dialogue": DialogueState(self),
            "menu": MenuState(self),
            "shop": ShopState(self),
            "collection": CollectionState(self),
            "deck_select": DeckSelectState(self),
            "deck_edit": DeckEditState(self),
            "tournament": TournamentState(self),
            "npc_choice": NPCChoiceState(self),
            "trade": TradeState(self),
            "pack_opening": PackOpenState(self),
            "match": MatchState(self),
            "settings": SettingsState(self),
        }

        self._state_map = {
            STATE_TITLE: "title",
            STATE_OVERWORLD: "overworld",
            STATE_DIALOGUE: "dialogue",
            STATE_MENU: "menu",
            STATE_SHOP: "shop",
            STATE_COLLECTION: "collection",
            STATE_DECK_SELECT: "deck_select",
            STATE_DECK_EDIT: "deck_edit",
            STATE_TOURNAMENT: "tournament",
            STATE_NPC_CHOICE: "npc_choice",
            STATE_TRADE: "trade",
            STATE_PACK_OPENING: "pack_opening",
            STATE_MATCH: "match",
            STATE_SETTINGS: "settings",
        }

    def start_new_game(self):
        self.state = STATE_OVERWORLD
        self.coins = 100
        self.inventory = []
        self.decks = [Deck("Starter Deck")]
        self.active_deck_index = 0
        self.shop_first_time = True
        self.tournament_rank = 0
        self.current_league = "Bronze"
        self.quest_flags = {}

        self.economy = Economy()
        self.economy.initialize_prices()

        self.map_width = SCREEN_WIDTH // TILE_SIZE
        self.map_height = SCREEN_HEIGHT // TILE_SIZE
        self.tile_map = generate_village_map(self.map_width, self.map_height, self.asset_mgr.asset_id_map)
        self.npcs = generate_npcs(self.map_width, self.map_height, self.tile_map, self.asset_mgr.asset_id_map)

        self.grid_x = self.map_width // 2
        self.grid_y = self.map_height // 2 + 3
        self.pixel_x = self.grid_x * TILE_SIZE
        self.pixel_y = self.grid_y * TILE_SIZE
        self.target_x = self.grid_x
        self.target_y = self.grid_y
        self.is_moving = False
        self.facing = "down"
        self.is_interior = False
        self.saved_overworld = None

        self.dialogue_lines = []
        self.current_pack = []
        self.pack_selected_index = 0
        self.pack_zoomed = False
        self.current_editing_deck = None
        self.dialogue_callback = None
        self.settings_return_state = STATE_OVERWORLD
        SoundManager.set_global_volumes(
            sfx=self.qol_settings.get("sfx_volume", 0.55),
            music=self.qol_settings.get("music_volume", 0.55),
        )

        # Reset tournament state
        self.tournament_active = False
        self.tournament_round = 0
        self.tournament_wins = 0
        self.tournament_last_result = None
        self.tournament_opponents = []
        self.tournament_prize = 0
        self.tournament_won_league = ""

    def do_load_game(self):
        if load_game(self):
            SoundManager.set_global_volumes(
                sfx=self.qol_settings.get("sfx_volume", 0.55),
                music=self.qol_settings.get("music_volume", 0.55),
            )
            self.is_interior = False
            self.saved_overworld = None
            self.tile_map = generate_village_map(self.map_width, self.map_height, self.asset_mgr.asset_id_map)
            self.npcs = generate_npcs(self.map_width, self.map_height, self.tile_map, self.asset_mgr.asset_id_map)
            self.pixel_x = self.grid_x * TILE_SIZE
            self.pixel_y = self.grid_y * TILE_SIZE
            self.target_x = self.grid_x
            self.target_y = self.grid_y
            self.is_moving = False
            self.state = STATE_OVERWORLD

    def enter_shop(self):
        self.saved_overworld = {
            "tile_map": self.tile_map,
            "map_width": self.map_width,
            "map_height": self.map_height,
            "npcs": self.npcs,
            "grid_x": self.grid_x,
            "grid_y": self.grid_y,
            "pixel_x": self.pixel_x,
            "pixel_y": self.pixel_y,
            "target_x": self.target_x,
            "target_y": self.target_y,
            "facing": self.facing,
        }

        shop_map, sw, sh, vendor = generate_shop_interior()
        self.tile_map = shop_map
        self.map_width = sw
        self.map_height = sh
        self.npcs = [vendor]
        self.is_interior = True

        self.grid_x = sw // 2
        self.grid_y = sh - 3
        self.pixel_x = self.grid_x * TILE_SIZE
        self.pixel_y = self.grid_y * TILE_SIZE
        self.target_x = self.grid_x
        self.target_y = self.grid_y
        self.is_moving = False
        self.facing = "up"
        self.state = STATE_OVERWORLD

    def exit_shop_interior(self):
        if not self.saved_overworld:
            return
        s = self.saved_overworld
        self.tile_map = s["tile_map"]
        self.map_width = s["map_width"]
        self.map_height = s["map_height"]
        self.npcs = s["npcs"]
        self.grid_x = s["grid_x"]
        self.grid_y = s["grid_y"]
        self.pixel_x = s["pixel_x"]
        self.pixel_y = s["pixel_y"]
        self.target_x = s["target_x"]
        self.target_y = s["target_y"]
        self.facing = s["facing"]
        self.saved_overworld = None
        self.is_interior = False
        self.is_moving = False
        self.state = STATE_OVERWORLD

    def enter_arena(self):
        self.state = STATE_TOURNAMENT

    def start_tournament_match(self):
        """Start the current tournament round as a real match."""
        opp_idx = self.tournament_round - 1
        if 0 <= opp_idx < len(self.tournament_opponents):
            opp_name = self.tournament_opponents[opp_idx]
        else:
            opp_name = f"Round {self.tournament_round} Opponent"
        self.start_match(opp_name=opp_name)

    def start_match(self, opp_name=None, is_npc=False, npc_ref=None):
        deck = self.decks[self.active_deck_index] if self.decks else None
        self.dialogue_callback = None
        if not deck or not deck.cards:
            self.dialogue_lines = [
                "You need a deck with cards to duel!",
                "Open the Menu, go to Decks, and add cards from your Collection.",
            ]
            self.state = STATE_DIALOGUE
            return
        if len(deck.cards) < 10:
            self.dialogue_lines = [
                f"Your deck only has {len(deck.cards)} card(s)!",
                "Add at least 10 cards to your deck before dueling.",
                "A stronger deck needs at least 20 cards.",
            ]
            self.state = STATE_DIALOGUE
            return
        self.states["match"].start_match(deck.cards, opp_name, is_npc, npc_ref)
        self.state = STATE_MATCH

    def start_npc_interaction(self, npc):
        self.current_interacting_npc = npc
        self.dialogue_callback = None
        self.states["npc_choice"].index = 0
        self.state = STATE_NPC_CHOICE

    def give_starter_deck(self):
        """Grant the player a curated 30-card starter deck (common units + supports).

        Cards are added to the inventory AND auto-loaded into the first deck slot
        so the player can duel immediately after the tutorial dialogue.
        """
        from systems.pack_system import generate_starter_deck
        cards = generate_starter_deck()
        self.inventory.extend(cards)
        # Fill the first deck ("Starter Deck") with the same cards
        if self.decks:
            self.decks[0].cards = list(cards)

    def open_pack(self, pack_type):
        self.state = STATE_PACK_OPENING
        self.current_pack = []
        self.pack_selected_index = 0
        self.pack_zoomed = False
        # Reset the pack opening state's internal cursor/zoom each time
        pack_state = self.states.get("pack_opening")
        if pack_state:
            pack_state.pack_cursor = 0
            pack_state.zoom_mode = False
            pack_state._opened_sound_played = False
        if pack_type == "starter":
            for _ in range(3):
                new_cards = generate_pack("regular")
                self.current_pack.extend(new_cards)
                self.inventory.extend(new_cards)
            if self.economy:
                for _ in range(3):
                    self.economy.on_pack_opened()
        else:
            new_cards = generate_pack(pack_type)
            self.current_pack.extend(new_cards)
            self.inventory.extend(new_cards)
            if self.economy:
                self.economy.on_pack_opened()

    async def run(self):
        import math
        _prev_state = self.state
        _fade_alpha = 0          # 0 = fully visible, 255 = black screen
        _fade_dir = 0            # -1 = fading in (clearing black), 0 = idle
        _fade_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        _fade_surf.fill((0, 0, 0))

        while True:
            inp = self.input_handler.poll(self.state, self.is_moving)
            state_key = self._state_map.get(self.state)
            if state_key and state_key in self.states:
                self.states[state_key].update(inp)
                self.states[state_key].draw()

            # Fade transition: when state changes, start a fade-in from black
            if self.state != _prev_state:
                _prev_state = self.state
                _fade_alpha = 200   # start from near-black and fade in
                _fade_dir = -1      # fade in direction

            if _fade_dir == -1:
                _fade_alpha = max(0, _fade_alpha - 18)
                if _fade_alpha == 0:
                    _fade_dir = 0
                _fade_surf.set_alpha(_fade_alpha)
                self.screen.blit(_fade_surf, (0, 0))

            pygame.display.flip()
            self.clock.tick(FPS)
            await asyncio.sleep(0)


if __name__ == "__main__":
    game = Game()
    asyncio.run(game.run())
