import random
from core.constants import *
from systems.npc_system import create_npc_from_template


# ─────────────────────────────────────────────────────────────────────────────
# Desert village layout  (20 × 15 tiles)
#
#  Three tents, spread across the map:
#    SHOP TENT       (tx=1,  ty=5)  entrance → TILE_SHOP_ENTRANCE  (walks into shop)
#    PACK TENT       (tx=8,  ty=2)  entrance → TILE_TENT_ENT       (NPC blocks it)
#    TOURNAMENT TENT (tx=14, ty=5)  entrance → TILE_ARENA          (enters tournament)
#
#  Everything else is pure desert: sand, rocks, cacti, campfires, barrels.
# ─────────────────────────────────────────────────────────────────────────────

# Fixed tent positions — exported so generate_npcs can read them
SHOP_TENT_X,   SHOP_TENT_Y   = 1,  5
PACK_TENT_X,   PACK_TENT_Y   = 8,  2
ARENA_TENT_X,  ARENA_TENT_Y  = 14, 5


def generate_village_map(map_width, map_height, asset_id_map):
    tile_map = [[TILE_SAND for _ in range(map_width)] for _ in range(map_height)]

    def get_id(n):
        return asset_id_map.get(n, TILE_SAND)

    def safe_set(tx, ty, val):
        if 0 <= ty < map_height and 0 <= tx < map_width:
            tile_map[ty][tx] = val

    # ── Tent builder ──────────────────────────────────────────────────────────
    def build_tent(tx, ty, entrance_tile=TILE_TENT_ENT):
        safe_set(tx,     ty,     TILE_TENT_TL)
        safe_set(tx + 1, ty,     TILE_TENT_TM)
        safe_set(tx + 2, ty,     TILE_TENT_TR)
        safe_set(tx,     ty + 1, TILE_TENT_BL)
        safe_set(tx + 1, ty + 1, entrance_tile)
        safe_set(tx + 2, ty + 1, TILE_TENT_BR)

    # ── The three tents ───────────────────────────────────────────────────────
    build_tent(SHOP_TENT_X,  SHOP_TENT_Y,  TILE_SHOP_ENTRANCE)
    build_tent(PACK_TENT_X,  PACK_TENT_Y,  TILE_TENT_ENT)      # NPC blocks entrance
    build_tent(ARENA_TENT_X, ARENA_TENT_Y, TILE_ARENA)

    # ── Exclusion zones: 2-tile buffer around each tent ───────────────────────
    tent_origins = [
        (SHOP_TENT_X,  SHOP_TENT_Y),
        (PACK_TENT_X,  PACK_TENT_Y),
        (ARENA_TENT_X, ARENA_TENT_Y),
    ]
    exclusion = set()
    for (ox, oy) in tent_origins:
        for dx in range(-2, 6):
            for dy in range(-2, 5):
                exclusion.add((ox + dx, oy + dy))

    # ── Campfires & atmosphere props near each tent ────────────────────────────
    atmosphere = [
        # (x, y, tile_name)
        # Around shop tent
        (SHOP_TENT_X + 3, SHOP_TENT_Y + 1, "campfire"),
        (SHOP_TENT_X - 1, SHOP_TENT_Y + 1, "barrel"),
        (SHOP_TENT_X,     SHOP_TENT_Y + 3, "sign"),
        # Around pack tent
        (PACK_TENT_X + 3, PACK_TENT_Y + 1, "campfire"),
        (PACK_TENT_X - 1, PACK_TENT_Y,     "barrel"),
        (PACK_TENT_X + 1, PACK_TENT_Y + 3, "bedroll"),
        # Around arena tent
        (ARENA_TENT_X + 3, ARENA_TENT_Y + 1, "campfire"),
        (ARENA_TENT_X - 1, ARENA_TENT_Y + 1, "sign"),
        (ARENA_TENT_X + 3, ARENA_TENT_Y - 1, "barrel"),
    ]
    for ax, ay, name in atmosphere:
        tid = get_id(name)
        if tid != TILE_SAND:
            safe_set(ax, ay, tid)
            exclusion.add((ax, ay))

    # ── Random desert scatter (rocks, cacti, plants) ──────────────────────────
    rocks  = list(range(TILE_ROCK1,  TILE_ROCK10  + 1))
    cacti  = [TILE_CACTUS2, TILE_CACTUS3, TILE_CACTUS4]
    plants = [TILE_BUSH1, TILE_BUSH2, TILE_GRASS1, TILE_GRASS2, TILE_FLOWER1]

    rng = random.Random(42)   # fixed seed for reproducible map shape
    for y in range(map_height):
        for x in range(map_width):
            if tile_map[y][x] != TILE_SAND:
                continue
            if (x, y) in exclusion:
                continue
            r = rng.random()
            if r < 0.06:
                tile_map[y][x] = rng.choice(rocks)
            elif r < 0.09:
                tile_map[y][x] = rng.choice(cacti)
            elif r < 0.11:
                tile_map[y][x] = rng.choice(plants)

    return tile_map


def generate_npcs(map_width, map_height, tile_map, asset_id_map):
    npcs = []

    def get_id(n):
        return asset_id_map.get(n, TILE_SAND)

    # Tiles that NPCs can stand on
    walkable_ids = {
        TILE_SAND,
        get_id("floor_tile_b"),
        get_id("floor_tile_w"),
        get_id("floor_dirt"),
        get_id("floor_grass"),
    }

    # ── Fixed NPC placements ──────────────────────────────────────────────────
    #
    # pack_giver: placed AT the pack tent entrance (9, 3) — blocks tile so
    #             player never accidentally walks inside; interact from (9, 4).
    #
    # Others: placed just outside/beside each tent or scattered around.
    #
    fixed = [
        # template              x                           y
        ("pack_giver",         PACK_TENT_X + 1,            PACK_TENT_Y + 1),   # AT entrance
        ("tournament_keeper",  ARENA_TENT_X + 3,           ARENA_TENT_Y),      # right of arena
        ("grandpa",            map_width  // 2,            map_height // 2),   # center
        ("merchant_1",         SHOP_TENT_X + 4,            SHOP_TENT_Y + 3),   # near shop
        ("merchant_2",         ARENA_TENT_X - 2,           ARENA_TENT_Y + 3),
        ("traveler",           map_width  // 2 - 2,        map_height - 3),
        ("influencer",         map_width  - 3,             map_height // 2),
        ("collector",          2,                          map_height - 3),
    ]

    for template_key, px, py in fixed:
        px = max(0, min(map_width  - 1, px))
        py = max(0, min(map_height - 1, py))

        # For pack_giver: place exactly on the tent entrance tile regardless
        # of walkability (they block the tile intentionally).
        if template_key == "pack_giver":
            npc = create_npc_from_template(template_key, px, py)
            if npc:
                npcs.append(npc)
            continue

        # For all others: try preferred position first, then jitter
        placed = False
        for attempt in range(20):
            nx = px + (random.randint(-2, 2) if attempt > 0 else 0)
            ny = py + (random.randint(-2, 2) if attempt > 0 else 0)
            nx = max(0, min(map_width  - 1, nx))
            ny = max(0, min(map_height - 1, ny))
            if (tile_map[ny][nx] in walkable_ids
                    and not any(n.x == nx and n.y == ny for n in npcs)):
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
