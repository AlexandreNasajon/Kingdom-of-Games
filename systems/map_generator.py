import random

from core.constants import *
from systems.npc_system import create_npc_from_template


# Fixed tent positions exported for NPC placement.
SHOP_TENT_X, SHOP_TENT_Y = 1, 2
ARENA_TENT_X, ARENA_TENT_Y = 15, 2


def generate_village_map(map_width, map_height, asset_id_map):
    """Generate a clean village: two tents + central well + open sand."""
    tile_map = [[TILE_SAND for _ in range(map_width)] for _ in range(map_height)]

    def get_id(name):
        return asset_id_map.get(name, TILE_SAND)

    def safe_set(tx, ty, val):
        if 0 <= ty < map_height and 0 <= tx < map_width:
            tile_map[ty][tx] = val

    def build_tent(tx, ty, entrance_tile=TILE_TENT_ENT):
        safe_set(tx, ty, TILE_TENT_TL)
        safe_set(tx + 1, ty, TILE_TENT_TM)
        safe_set(tx + 2, ty, TILE_TENT_TR)
        safe_set(tx, ty + 1, TILE_TENT_BL)
        safe_set(tx + 1, ty + 1, entrance_tile)
        safe_set(tx + 2, ty + 1, TILE_TENT_BR)

    # Two destination tents.
    build_tent(SHOP_TENT_X, SHOP_TENT_Y, TILE_SHOP_ENTRANCE)
    build_tent(ARENA_TENT_X, ARENA_TENT_Y, TILE_ARENA)

    # One central well with a tiny stone plaza.
    cx, cy = map_width // 2, map_height // 2
    safe_set(cx, cy, TILE_WELL)
    floor_tile = get_id("floor_tile_b")
    if floor_tile != TILE_SAND:
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                if dx == 0 and dy == 0:
                    continue
                safe_set(cx + dx, cy + dy, floor_tile)

    return tile_map


def generate_npcs(map_width, map_height, tile_map, asset_id_map):
    """Keep the overworld minimal: exactly 5 NPCs."""
    npcs = []

    def get_id(name):
        return asset_id_map.get(name, TILE_SAND)

    walkable_ids = {
        TILE_SAND,
        get_id("floor_tile_b"),
        get_id("floor_tile_w"),
        get_id("floor_dirt"),
        get_id("floor_grass"),
    }

    fixed = [
        ("pack_giver", SHOP_TENT_X + 4, SHOP_TENT_Y + 3),
        ("sergeant_drava", SHOP_TENT_X + 5, SHOP_TENT_Y + 5),
        ("grandpa", map_width // 2 - 1, map_height // 2 + 2),
        ("tournament_keeper", ARENA_TENT_X - 1, ARENA_TENT_Y + 3),
        ("leila", map_width - 5, map_height - 4),
    ]

    for template_key, px, py in fixed:
        px = max(0, min(map_width - 1, px))
        py = max(0, min(map_height - 1, py))

        placed = False
        for attempt in range(20):
            nx = px + (0 if attempt == 0 else random.randint(-2, 2))
            ny = py + (0 if attempt == 0 else random.randint(-2, 2))
            nx = max(0, min(map_width - 1, nx))
            ny = max(0, min(map_height - 1, ny))
            if (
                tile_map[ny][nx] in walkable_ids
                and not any(n.x == nx and n.y == ny for n in npcs)
            ):
                npc = create_npc_from_template(template_key, nx, ny)
                if npc:
                    npcs.append(npc)
                    placed = True
                    break

        if not placed:
            npc = create_npc_from_template(template_key, px, py)
            if npc:
                npcs.append(npc)

    return npcs


def generate_shop_interior():
    W, H = 10, 8
    tile_map = [[TILE_SHOP_WALL for _ in range(W)] for _ in range(H)]

    for y in range(1, H - 1):
        for x in range(1, W - 1):
            tile_map[y][x] = TILE_SHOP_FLOOR

    for x in range(2, W - 2):
        tile_map[1][x] = TILE_SHOP_SHELF

    tile_map[3][2] = TILE_SHOP_COUNTER
    tile_map[3][3] = TILE_SHOP_COUNTER
    tile_map[3][4] = TILE_SHOP_COUNTER

    tile_map[1][W - 2] = TILE_SHOP_SHELF
    tile_map[2][W - 2] = TILE_SHOP_SHELF

    tile_map[H - 2][W // 2] = TILE_SHOP_EXIT

    vendor_npc = create_npc_from_template("shop_vendor", 3, 2)
    return tile_map, W, H, vendor_npc
