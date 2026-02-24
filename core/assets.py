import pygame
import os
from core.constants import TILE_SIZE, TILE_VILLAGE_START
from cards import ALL_CARDS


class Animation:
    def __init__(self, frames, duration, loop=True):
        self.frames = frames
        self.duration = duration
        self.loop = loop
        self.current_frame = 0
        self.timer = 0

    def update(self, dt):
        self.timer += dt
        if self.timer >= self.duration:
            self.timer = 0
            self.current_frame += 1
            if self.current_frame >= len(self.frames):
                self.current_frame = 0 if self.loop else len(self.frames) - 1

    def get_frame(self):
        if not self.frames:
            return None
        return self.frames[self.current_frame]


class AssetManager:
    def __init__(self):
        self.assets = {}
        self.asset_id_map = {}
        self.player_anims = {}
        self.card_assets = {}
        self.current_anim = None

    def load_all(self):
        self._load_sprites()
        self._build_id_map()
        self._load_player_anims()
        self._load_card_art()
        self._generate_missing_card_art()

    def _load_sprite(self, name, size=None):
        path = os.path.join("assets", "sprites", f"{name}.png")
        if os.path.exists(path):
            try:
                img = pygame.image.load(path).convert_alpha()
                if size:
                    img = pygame.transform.scale(img, size)
                return img
            except Exception:
                pass
        return None

    def _load_sprites(self):
        ts = (TILE_SIZE, TILE_SIZE)

        for name in ["tent_tl", "tent_tm", "tent_tr", "tent_bl", "tent_ent", "tent_br"]:
            self.assets[name] = self._load_sprite(name, ts)

        self.assets["cactus"] = self._load_sprite("env_cactus", ts) or self._load_sprite("cactus", ts)

        self._env_asset_names = [
            "rock1", "rock2", "rock3", "rock4", "rock5", "rock6", "rock7", "rock8", "rock9", "rock10",
            "bush1", "bush2", "grass1", "grass2", "flower1", "cactus2", "cactus3", "cactus4", "palm_base", "palm_top",
            "pillar_base", "pillar_mid", "pillar_top", "wall_horiz", "wall_vert", "corner", "floor_tile1", "floor_tile2", "statue_head", "rubble",
            "skull", "ribcage", "bone1", "bone2", "fossil",
            "pot1", "pot2", "crate", "barrel", "sign", "fence_h", "fence_v", "campfire", "bedroll", "jug",
            "water1", "water2", "water_edge1", "water_edge2", "lilypad"
        ]

        village_names = []
        for s in ["wall_adobe", "wall_brick", "wall_stone"]:
            for suffix in ["_tl", "_tm", "_tr", "_ml", "_mm", "_mr", "_bl", "_bm", "_br"]:
                village_names.append(s + suffix)
        for r in ["roof_thatch", "roof_tile"]:
            for suffix in ["_tl", "_tm", "_tr"]:
                village_names.append(r + suffix)
        village_names.extend([
            "floor_wood", "floor_tile_w", "floor_tile_b", "floor_rug_r", "floor_rug_b",
            "floor_dirt", "floor_grass", "floor_water", "floor_lava", "floor_gold",
            "win_wood", "win_iron", "win_gold", "door_wood", "door_iron", "door_gold",
            "goods_apple", "goods_fish", "goods_bread", "goods_gem", "goods_potion", "stall_canopy",
            "table_round", "chair_front", "bed_top", "bed_bot",
            "pillar_gold", "altar", "trap_spikes", "cliff_v", "tree_dead",
            "item_key", "item_scroll", "item_heart", "item_mana", "item_coin"
        ])
        for i in range(19):
            village_names.append(f"gen_pot_{i}")
            village_names.append(f"gen_block_{i}")
            village_names.append(f"gen_tile_{i}")

        self._all_tile_names = self._env_asset_names + village_names

        for name in self._all_tile_names:
            sprite = self._load_sprite(name, ts)
            if sprite:
                self.assets[name] = sprite

        self.assets["card_back"] = self._load_sprite("card_back", (120, 160))
        self.assets["npc_traveler"] = self._load_sprite("npc_traveler", (32, 32))
        self.assets["npc_merchant"] = self._load_sprite("npc_merchant", (32, 32))
        self.assets["npc_guard"] = self._load_sprite("npc_guard", (32, 32))
        self.assets["coin"] = self._load_sprite("coin", (24, 24))
        self.assets["cursor"] = self._load_sprite("cursor", (24, 24))
        self.assets["ui_panel"] = self._load_sprite("ui_panel")

    def _build_id_map(self):
        for i in range(min(50, len(self._all_tile_names))):
            name = self._all_tile_names[i]
            tid = 30 + i
            self.asset_id_map[name] = tid
            self.asset_id_map[tid] = name

        for i in range(50, len(self._all_tile_names)):
            name = self._all_tile_names[i]
            tid = TILE_VILLAGE_START + (i - 50)
            self.asset_id_map[name] = tid
            self.asset_id_map[tid] = name

    def _load_player_anims(self):
        def load_anim(frame_names, duration=150):
            frames = []
            for fn in frame_names:
                img = self._load_sprite(fn, (32, 32))
                if not img:
                    img = pygame.Surface((32, 32), pygame.SRCALPHA)
                    img.fill((56, 189, 248))
                frames.append(img)
            return Animation(frames, duration)

        self.player_anims["down_stand"] = load_anim(["player_00"])
        self.player_anims["down_walk"] = load_anim(["player_01", "player_02", "player_03", "player_00"])
        self.player_anims["up_stand"] = load_anim(["player_12"])
        self.player_anims["up_walk"] = load_anim(["player_13", "player_14", "player_15", "player_12"])
        self.player_anims["side_stand"] = load_anim(["player_04"])
        self.player_anims["side_walk"] = load_anim(["player_05", "player_06", "player_07", "player_04"])
        self.current_anim = self.player_anims["down_stand"]

    def _load_card_art(self):
        for card in ALL_CARDS:
            safe_name = "".join(c for c in card.name if c.isalnum() or c in (' ', '_', '-')).strip()
            path = os.path.join("assets", "cards", f"{safe_name}.png")
            if os.path.exists(path):
                try:
                    img = pygame.image.load(path).convert()
                    self.card_assets[card.name] = pygame.transform.scale(img, (120, 160))
                except Exception:
                    pass

    def get(self, name):
        return self.assets.get(name)

    def get_tile_name(self, tile_id):
        return self.asset_id_map.get(tile_id)

    def get_tile_id(self, name):
        return self.asset_id_map.get(name, 0)
