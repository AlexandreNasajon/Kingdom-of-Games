import random
from core.constants import *
from systems.npc_system import create_npc_from_template


def generate_village_map(map_width, map_height, asset_id_map):
    tile_map = [[TILE_SAND for _ in range(map_width)] for _ in range(map_height)]

    def get_id(n):
        return asset_id_map.get(n, TILE_SAND)

    center_x = map_width // 2
    center_y = map_height // 2

    for _ in range(15):
        cx = random.randint(0, map_width)
        cy = random.randint(0, map_height)
        w = random.randint(3, 6)
        h = random.randint(3, 6)
        tile_type = get_id("floor_grass") if random.random() < 0.3 else get_id("floor_dirt")
        for y in range(max(0, cy - h), min(map_height, cy + h)):
            for x in range(max(0, cx - w), min(map_width, cx + w)):
                if (x - cx) ** 2 + (y - cy) ** 2 <= (w / 2) ** 2:
                    if random.random() < 0.8:
                        tile_map[y][x] = tile_type

    road_width = 3
    for y in range(map_height):
        for dx in range(-road_width // 2, road_width // 2 + 1):
            rx = center_x + dx
            if 0 <= rx < map_width:
                tile_map[y][rx] = get_id("floor_tile_b")
    for x in range(map_width):
        for dy in range(-road_width // 2, road_width // 2 + 1):
            ry = center_y + dy
            if 0 <= ry < map_height:
                tile_map[ry][x] = get_id("floor_tile_b")

    for y in range(center_y - 4, center_y + 5):
        for x in range(center_x - 4, center_x + 5):
            if 0 <= y < map_height and 0 <= x < map_width:
                tile_map[y][x] = get_id("floor_tile_w")
    tile_map[center_y][center_x] = TILE_WATER1
    tile_map[center_y][center_x + 1] = TILE_WATER2
    tile_map[center_y + 1][center_x] = TILE_WATER_EDGE2
    tile_map[center_y + 1][center_x + 1] = TILE_LILYPAD

    def safe_set(tx, ty, val):
        if 0 <= ty < map_height and 0 <= tx < map_width:
            tile_map[ty][tx] = val

    def build_house(hx, hy, style="adobe"):
        wall_set = f"wall_{style}"
        roof_set = "roof_thatch" if style == "adobe" else "roof_tile"
        safe_set(hx, hy, get_id(f"{roof_set}_tl"))
        safe_set(hx + 1, hy, get_id(f"{roof_set}_tm"))
        safe_set(hx + 2, hy, get_id(f"{roof_set}_tr"))
        safe_set(hx, hy + 1, get_id(f"{wall_set}_ml"))
        safe_set(hx + 1, hy + 1, get_id("win_wood"))
        safe_set(hx + 2, hy + 1, get_id(f"{wall_set}_mr"))
        safe_set(hx, hy + 2, get_id(f"{wall_set}_bl"))
        safe_set(hx + 1, hy + 2, get_id("door_wood"))
        safe_set(hx + 2, hy + 2, get_id(f"{wall_set}_br"))
        safe_set(hx + 1, hy + 3, get_id("floor_tile_b"))

    def build_tent(tx, ty, is_shop=False):
        safe_set(tx, ty, TILE_TENT_TL)
        safe_set(tx + 1, ty, TILE_TENT_TM)
        safe_set(tx + 2, ty, TILE_TENT_TR)
        safe_set(tx, ty + 1, TILE_TENT_BL)
        if is_shop:
            safe_set(tx + 1, ty + 1, TILE_SHOP_ENTRANCE)
            safe_set(tx + 2, ty + 2, get_id("sign"))
        else:
            safe_set(tx + 1, ty + 1, TILE_TENT_ENT)
        safe_set(tx + 2, ty + 1, TILE_TENT_BR)

    mentors_house_x = center_x - 8
    mentors_house_y = center_y - 8
    build_house(mentors_house_x, mentors_house_y, "adobe")

    glory_x = center_x + 6
    glory_y = center_y - 7
    build_tent(glory_x, glory_y, is_shop=False)
    safe_set(glory_x + 1, glory_y + 1, TILE_ARENA)

    shop_x = center_x - 8
    shop_y = center_y + 5
    build_tent(shop_x, shop_y, is_shop=True)

    for _ in range(4):
        tx = random.randint(2, center_x - 5)
        ty = random.randint(2, center_y - 5)
        if abs(tx - mentors_house_x) > 4 or abs(ty - mentors_house_y) > 5:
            build_house(tx, ty, "adobe")

    for _ in range(3):
        tx = random.randint(center_x + 5, map_width - 5)
        ty = random.randint(2, center_y - 5)
        if abs(tx - glory_x) > 4 or abs(ty - glory_y) > 4:
            build_house(tx, ty, "brick")

    for _ in range(4):
        tx = random.randint(2, center_x - 4)
        ty = random.randint(center_y + 4, map_height - 3)
        if abs(tx - shop_x) > 4 or abs(ty - shop_y) > 3:
            stall_tile = get_id("stall_canopy")
            goods = get_id(random.choice(["goods_apple", "goods_fish", "goods_bread", "goods_potion"]))
            safe_set(tx, ty, stall_tile)
            safe_set(tx, ty + 1, goods)

    for _ in range(6):
        tx = random.randint(center_x + 4, map_width - 3)
        ty = random.randint(center_y + 4, map_height - 4)
        r_type = random.choice(["pillar", "statue", "rubble"])
        if r_type == "pillar":
            safe_set(tx, ty, get_id("pillar_base"))
            safe_set(tx, ty - 1, get_id("pillar_mid"))
            safe_set(tx, ty - 2, get_id("pillar_top"))
        elif r_type == "statue":
            safe_set(tx, ty, get_id("statue_head"))
        else:
            safe_set(tx, ty, get_id("rubble"))

    # Keep a clear zone around every tent so nothing blocks access.
    # Each tent is 3 wide x 2 tall; add a 2-tile buffer on all sides.
    tent_origins = [(shop_x, shop_y), (glory_x, glory_y)]
    tent_exclusion = set()
    for (ox, oy) in tent_origins:
        for dx in range(-2, 5):   # -2 .. +4 covers 3-wide tent + 2-tile margin
            for dy in range(-2, 5):   # -2 .. +4 covers 2-tall tent + sign + margin
                tent_exclusion.add((ox + dx, oy + dy))

    rocks = list(range(TILE_ROCK1, TILE_ROCK10 + 1))
    plants = list(range(TILE_BUSH1, TILE_PALM_TOP + 1))
    for y in range(map_height):
        for x in range(map_width):
            if tile_map[y][x] == TILE_SAND and (x, y) not in tent_exclusion:
                r = random.random()
                if r < 0.02:
                    tile_map[y][x] = random.choice(rocks)
                elif r < 0.04:
                    tile_map[y][x] = random.choice(plants)
                elif r < 0.05:
                    prop = random.choice(["pot1", "barrel", "crate", "sign", "campfire"])
                    tile_map[y][x] = get_id(prop)

    return tile_map


def generate_npcs(map_width, map_height, tile_map, asset_id_map):
    npcs = []
    center_x = map_width // 2
    center_y = map_height // 2

    # shop_x = center_x - 8, shop_y = center_y + 5
    # entrance tile: (shop_x+1, shop_y+1) = (center_x-7, center_y+6)
    # only approach path is the tile directly below the entrance
    shop_passage_tiles = {
        (center_x - 7, center_y + 6),
        (center_x - 7, center_y + 7),
    }

    def get_id(n):
        return asset_id_map.get(n, TILE_SAND)

    placements = [
        ("grandpa", center_x - 7, center_y - 5),
        ("kid", center_x - 5, center_y - 5),
        ("clerk", center_x + 7, center_y - 5),
        ("merchant_1", center_x + 2, center_y + 4),
        ("merchant_2", center_x - 3, center_y + 7),
        ("guard", center_x + 3, center_y - 1),
        ("traveler", center_x - 2, center_y + 3),
        ("influencer", center_x + 6, center_y + 5),
        ("collector", center_x + 8, center_y + 8),
    ]

    walkable_ids = {TILE_SAND, get_id("floor_tile_b"), get_id("floor_tile_w"), get_id("floor_dirt"), get_id("floor_grass")}

    for template_key, px, py in placements:
        px = max(1, min(map_width - 2, px))
        py = max(1, min(map_height - 2, py))

        placed = False
        for attempt in range(20):
            nx = px + random.randint(-2, 2) if attempt > 0 else px
            ny = py + random.randint(-2, 2) if attempt > 0 else py
            nx = max(0, min(map_width - 1, nx))
            ny = max(0, min(map_height - 1, ny))
            if (tile_map[ny][nx] in walkable_ids
                    and not any(n.x == nx and n.y == ny for n in npcs)
                    and (nx, ny) not in shop_passage_tiles):
                npc = create_npc_from_template(template_key, nx, ny)
                if npc:
                    npcs.append(npc)
                    placed = True
                    break

        if not placed:
            if (px, py) not in shop_passage_tiles:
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


def generate_ground_coins(map_width, map_height, tile_map, count=12):
    """Scatter coin pickups on open sandy ground, away from structures."""
    coins = []
    center_x = map_width // 2
    center_y = map_height // 2

    shop_x = center_x - 8
    shop_y = center_y + 5
    glory_x = center_x + 6
    glory_y = center_y - 7

    # Mirror the tent exclusion from generate_village_map
    tent_exclusion = set()
    for (ox, oy) in [(shop_x, shop_y), (glory_x, glory_y)]:
        for dx in range(-2, 5):
            for dy in range(-2, 5):
                tent_exclusion.add((ox + dx, oy + dy))

    occupied = set()
    attempts = 0
    while len(coins) < count and attempts < 1000:
        attempts += 1
        x = random.randint(2, map_width - 3)
        y = random.randint(2, map_height - 3)
        if tile_map[y][x] != TILE_SAND:
            continue
        if (x, y) in tent_exclusion:
            continue
        if (x, y) in occupied:
            continue
        occupied.add((x, y))
        amount = random.choice([1, 1, 2, 2, 3, 5])
        coins.append({"x": x, "y": y, "amount": amount})

    return coins
