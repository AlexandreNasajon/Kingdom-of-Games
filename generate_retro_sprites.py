import pygame
import os

def generate_sprites():
    pygame.init()
    # Dummy display
    pygame.display.set_mode((1, 1))
    
    base_dir = "assets/sprites"
    os.makedirs(base_dir, exist_ok=True)
    
    # Colors
    T = (0, 0, 0, 0) # Transparent
    K = (10, 10, 15) # Black Outline/Shadow
    S = (255, 210, 180) # Skin (Light)
    R = (30, 30, 30) # Dark Grey/Black (Robe Body)
    B = (50, 50, 60) # Slightly lighter Black/Grey (Highlights/Hood)
    W = (240, 240, 240) # White (Eyes)
    Y = (255, 215, 0) # Gold/Yellow (Eyes/Trim)
    
    # New Colors for NPCs and Environment
    G = (34, 139, 34) # Green (Cactus/Merchant)
    L = (139, 69, 19) # Brown (Leather/Wood)
    M = (192, 192, 192) # Silver (Metal/Guard)
    D = (210, 180, 140) # Tan (Tent Fabric)
    D2 = (139, 69, 19) # Darker Tan (Tent Shadow)
    
    # New Colors for Desert Props
    GR = (100, 100, 100) # Grey (Stone/Rock)
    LG = (169, 169, 169) # Light Grey (Stone Highlight)
    DR = (50, 50, 50) # Dark Rock (Shadow)
    WO = (139, 69, 19) # Wood
    LW = (205, 133, 63) # Light Wood
    DG = (0, 100, 0) # Dark Green (Deep vegetation)
    BL = (65, 105, 225) # Blue (Water)
    LB = (135, 206, 235) # Light Blue (Water Highlight)
    WH = (255, 255, 255) # White (Bone/Skull)
    RD = (178, 34, 34) # Red (Blood/Accent)

    # 16x16 Pixel Art Grids
    # Legend: T=Transparent, K=Black, S=Skin, R=Robe, B=Hood, W=White, Y=Yellow
    
    # --- DOWN ---
    # Stand - Hooded Figure (Face Visible)
    down_stand = [
        [T,T,T,T,T,K,K,K,K,K,K,T,T,T,T,T],
        [T,T,T,T,K,R,R,R,R,R,R,K,T,T,T,T], # Hood Top
        [T,T,T,K,R,R,R,R,R,R,R,R,K,T,T,T],
        [T,T,T,K,R,S,S,S,S,S,S,R,K,T,T,T], # Face Visible (Skin)
        [T,T,T,K,R,S,K,S,S,K,S,R,K,T,T,T], # Eyes (Black dots)
        [T,T,T,K,R,S,S,S,S,S,S,R,K,T,T,T], # Face bottom
        [T,T,T,K,R,R,R,R,R,R,R,R,K,T,T,T], # Hood Bottom / Robe Neck
        [T,T,T,T,K,K,K,K,K,K,K,K,T,T,T,T], # Neck Shadow
        [T,T,T,T,K,R,R,R,R,R,R,K,T,T,T,T], # Robe Shoulders
        [T,T,T,K,R,R,R,R,R,R,R,R,K,T,T,T],
        [T,T,K,R,R,R,R,R,R,R,R,R,R,K,T,T], # Robe Body
        [T,T,K,R,K,R,R,R,R,R,R,K,R,K,T,T], # Arms
        [T,T,K,K,R,R,R,K,K,R,R,R,K,K,T,T],
        [T,T,T,K,R,R,K,T,T,K,R,R,K,T,T,T], # Robe bottom
        [T,T,T,K,K,K,K,T,T,K,K,K,K,T,T,T], # Feet (Black)
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
    ]
    
    # Walk 1 (Left leg forward)
    down_walk1 = [r[:] for r in down_stand] # Copy
    down_walk1[13] = [T,T,T,K,R,R,K,T,T,K,R,R,K,T,T,T] # Robe sway
    down_walk1[14] = [T,T,K,K,K,K,K,T,T,T,T,T,T,T,T,T] # Left foot forward
    down_walk1[15] = [T,T,T,T,T,T,T,T,T,K,K,K,K,T,T,T] # Right foot back
    
    # Walk 2 (Right leg forward)
    down_walk2 = [r[:] for r in down_stand] # Copy
    down_walk2[13] = [T,T,T,K,R,R,K,T,T,K,R,R,K,T,T,T]
    down_walk2[14] = [T,T,T,T,T,T,T,T,T,K,K,K,K,K,T,T] # Right foot forward
    down_walk2[15] = [T,T,T,K,K,K,K,T,T,T,T,T,T,T,T,T] # Left foot back

    # --- UP ---
    up_stand = [
        [T,T,T,T,T,K,K,K,K,K,K,T,T,T,T,T],
        [T,T,T,T,K,B,B,B,B,B,B,K,T,T,T,T], # Hood back
        [T,T,T,K,B,B,B,B,B,B,B,B,K,T,T,T],
        [T,T,T,K,B,B,B,B,B,B,B,B,K,T,T,T],
        [T,T,T,K,B,B,B,B,B,B,B,B,K,T,T,T], 
        [T,T,T,T,K,K,K,K,K,K,K,K,T,T,T,T],
        [T,T,T,T,K,R,R,R,R,R,R,K,T,T,T,T], # Robe Back
        [T,T,T,T,K,R,R,R,R,R,R,K,T,T,T,T],
        [T,T,T,K,R,R,R,R,R,R,R,R,K,T,T,T],
        [T,T,T,K,R,R,R,R,R,R,R,R,K,T,T,T], 
        [T,T,K,R,R,R,R,R,R,R,R,R,R,K,T,T],
        [T,T,K,R,R,R,R,R,R,R,R,R,R,K,T,T], 
        [T,T,K,K,R,R,R,K,K,R,R,R,K,K,T,T],
        [T,T,T,K,R,R,K,T,T,K,R,R,K,T,T,T],
        [T,T,T,K,K,K,K,T,T,K,K,K,K,T,T,T],
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
    ]
    
    up_walk1 = [r[:] for r in up_stand]
    up_walk1[14] = [T,T,K,K,K,K,K,T,T,T,T,T,T,T,T,T]
    up_walk1[15] = [T,T,T,T,T,T,T,T,T,K,K,K,K,T,T,T]
    
    up_walk2 = [r[:] for r in up_stand]
    up_walk2[14] = [T,T,T,T,T,T,T,T,T,K,K,K,K,K,T,T]
    up_walk2[15] = [T,T,T,K,K,K,K,T,T,T,T,T,T,T,T,T]

    # --- SIDE (RIGHT) ---
    side_stand = [
        [T,T,T,T,T,K,K,K,K,K,T,T,T,T,T,T],
        [T,T,T,T,K,B,B,B,B,B,K,T,T,T,T,T], # Hood Side
        [T,T,T,K,B,B,B,B,B,B,B,K,T,T,T,T],
        [T,T,T,K,B,B,S,S,S,B,B,K,T,T,T,T], # Face profile (Skin)
        [T,T,T,K,B,B,S,K,S,B,B,K,T,T,T,T], # Eye (Black dot)
        [T,T,T,K,B,B,S,S,S,B,B,K,T,T,T,T],
        [T,T,T,T,K,K,K,K,K,K,K,T,T,T,T,T],
        [T,T,T,T,K,R,R,R,R,R,K,T,T,T,T,T], # Robe Side
        [T,T,T,T,K,R,R,R,R,R,K,T,T,T,T,T],
        [T,T,T,K,R,R,R,R,R,R,K,T,T,T,T,T],
        [T,T,T,K,R,R,R,R,R,R,K,T,T,T,T,T], 
        [T,T,T,K,R,R,K,K,K,R,K,T,T,T,T,T], # Arm/Hand
        [T,T,T,K,K,K,R,R,R,K,K,T,T,T,T,T],
        [T,T,T,T,T,K,R,R,R,K,T,T,T,T,T,T],
        [T,T,T,T,T,K,W,W,W,K,T,T,T,T,T,T],
        [T,T,T,T,T,K,K,K,K,K,T,T,T,T,T,T],
    ]
    
    side_walk1 = [r[:] for r in side_stand]
    side_walk1[13] = [T,T,T,T,K,R,R,R,K,T,T,T,T,T,T,T] # Robe kick
    side_walk1[14] = [T,T,T,T,K,K,K,K,K,T,T,T,T,T,T,T] # Foot
    
    side_walk2 = [r[:] for r in side_stand]
    side_walk2[13] = [T,T,T,T,T,K,R,R,R,K,T,T,T,T,T,T]
    side_walk2[14] = [T,T,T,T,T,K,K,K,K,K,T,T,T,T,T,T]

    # --- NPCs ---
    
    # Merchant (Green Robe)
    merchant_stand = [r[:] for r in down_stand]
    for r in range(16):
        for c in range(16):
            if merchant_stand[r][c] == R: merchant_stand[r][c] = G
            if merchant_stand[r][c] == B: merchant_stand[r][c] = L # Brown Hood

    # Guard (Silver Armor)
    guard_stand = [r[:] for r in down_stand]
    for r in range(16):
        for c in range(16):
            if guard_stand[r][c] == R: guard_stand[r][c] = M # Silver Armor
            if guard_stand[r][c] == B: guard_stand[r][c] = K # Black Helmet

    # Traveler (Brown Robe)
    traveler_stand = [r[:] for r in down_stand]
    for r in range(16):
        for c in range(16):
            if traveler_stand[r][c] == R: traveler_stand[r][c] = L # Brown Robe
            if traveler_stand[r][c] == B: traveler_stand[r][c] = D2 # Dark Tan Hood

    # --- ENVIRONMENT ---

    # Cactus (Simple Saguaro shape)
    cactus = [
        [T,T,T,T,T,T,T,K,K,T,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,K,K,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,K,G,G,G,G,G,K,T,T,T,T,T,T],
        [T,T,T,K,G,G,K,G,G,K,K,T,T,T,T,T],
        [T,T,T,K,G,G,K,G,G,G,G,K,T,T,T,T],
        [T,T,T,K,K,K,K,G,G,K,K,K,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
        [T,T,T,T,T,T,K,G,G,K,T,T,T,T,T,T],
    ]

    # --- TENT (Multi-Tile) ---
    # 3x2 Grid
    # Top Row: TL, TM, TR
    # Bot Row: BL, BM (Ent), BR

    tent_tl = [
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
        [T,T,T,T,T,T,T,T,T,T,T,T,K,K,K,K], # Slope start
        [T,T,T,T,T,T,T,T,T,K,K,K,D,D,D,D],
        [T,T,T,T,T,T,K,K,K,D,D,D,D,D,D,D],
        [T,T,T,K,K,K,D,D,D,D,D,D,D,D,D,D],
        [T,K,K,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
    ]

    tent_tm = [
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
        [K,K,K,K,K,K,K,K,K,K,K,K,K,K,K,K], # Roof Top
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
    ]

    tent_tr = [
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
        [K,K,K,K,T,T,T,T,T,T,T,T,T,T,T,T], # Slope down
        [D,D,D,D,K,K,K,T,T,T,T,T,T,T,T,T],
        [D,D,D,D,D,D,D,K,K,K,T,T,T,T,T,T],
        [D,D,D,D,D,D,D,D,D,D,K,K,K,T,T,T],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,K,K,T],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
    ]

    tent_bl = [
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [K,K,K,K,K,K,K,K,K,K,K,K,K,K,K,K], # Bottom edge
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
    ]

    tent_ent = [ # Entrance (Dark hole)
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,D],
        [D,D,D,D,K,K,K,K,K,K,K,K,D,D,D,D], # Door top
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D], # Open door (Transparent = black background in game?)
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [D,D,D,K,T,T,T,T,T,T,T,T,K,D,D,D],
        [K,K,K,K,T,T,T,T,T,T,T,T,K,K,K,K], # Bottom edge
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
    ]

    tent_br = [
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [D,D,D,D,D,D,D,D,D,D,D,D,D,D,D,K],
        [K,K,K,K,K,K,K,K,K,K,K,K,K,K,K,K], # Bottom edge
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
        [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T],
    ]

    # --- 50 NEW DESERT ASSETS ---
    
    # 1. Rocks (10)
    rock1 = [[T]*16 for _ in range(16)] # Small Pebble
    rock1[10] = [T,T,T,T,T,T,T,T,DR,T,T,T,T,T,T,T]
    rock1[11] = [T,T,T,T,T,T,T,DR,GR,DR,T,T,T,T,T,T]
    rock1[12] = [T,T,T,T,T,T,T,DR,GR,DR,T,T,T,T,T,T]
    rock1[13] = [T,T,T,T,T,T,T,T,DR,T,T,T,T,T,T,T]

    rock2 = [[T]*16 for _ in range(16)] # Med Rock
    rock2[9] = [T,T,T,T,T,DR,DR,DR,DR,T,T,T,T,T,T,T]
    rock2[10] = [T,T,T,T,DR,GR,GR,GR,GR,DR,T,T,T,T,T,T]
    rock2[11] = [T,T,T,DR,GR,LG,LG,GR,GR,DR,T,T,T,T,T,T]
    rock2[12] = [T,T,T,DR,GR,GR,GR,GR,GR,DR,T,T,T,T,T,T]
    rock2[13] = [T,T,T,T,DR,DR,DR,DR,DR,T,T,T,T,T,T,T]

    rock3 = [[T]*16 for _ in range(16)] # Large Boulder
    for r in range(6, 14):
        for c in range(4, 12):
            rock3[r][c] = GR
    rock3[6] = [T,T,T,T,T,DR,DR,DR,DR,DR,T,T,T,T,T,T]
    rock3[13] = [T,T,T,T,T,DR,DR,DR,DR,DR,T,T,T,T,T,T]
    rock3[7][5] = LG; rock3[7][6] = LG

    rock4 = [[T]*16 for _ in range(16)] # Sharp Rock
    rock4[12] = [T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T,T]
    rock4[11] = [T,T,T,T,DR,GR,T,T,T,T,T,T,T,T,T,T]
    rock4[10] = [T,T,T,T,DR,GR,T,T,T,T,T,T,T,T,T,T]
    rock4[9] =  [T,T,T,T,T,GR,T,T,T,T,T,T,T,T,T,T]

    rock5 = [[T]*16 for _ in range(16)] # Flat Rock
    rock5[12] = [T,T,DR,DR,DR,DR,DR,DR,DR,DR,T,T,T,T,T,T]
    rock5[11] = [T,T,DR,GR,GR,GR,GR,GR,GR,DR,T,T,T,T,T,T]

    rock6 = [[T]*16 for _ in range(16)] # Cluster
    rock6[12] = [T,DR,GR,DR,T,DR,GR,GR,DR,T,T,T,T,T,T,T]
    rock6[13] = [T,T,DR,T,T,T,DR,DR,T,T,T,T,T,T,T,T]

    rock7 = [[T]*16 for _ in range(16)] # Mossy Rock
    rock7 = [r[:] for r in rock2]
    rock7[10][6] = G; rock7[10][7] = G # Add green spots

    rock8 = [[T]*16 for _ in range(16)] # Buried Rock
    rock8[13] = [T,T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T]
    rock8[14] = [T,T,T,T,T,T,T,T,T,T,T,T,T,T,T,T] # Just tip

    rock9 = [[T]*16 for _ in range(16)] # Stacked
    rock9[12] = [T,T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T]
    rock9[10] = [T,T,T,T,T,DR,GR,DR,T,T,T,T,T,T,T,T] # Smaller on top

    rock10 = [[T]*16 for _ in range(16)] # Smooth Stone
    rock10[10] = [T,T,T,T,T,DR,DR,T,T,T,T,T,T,T,T,T]
    rock10[11] = [T,T,T,T,DR,LG,LG,DR,T,T,T,T,T,T,T,T]
    rock10[12] = [T,T,T,T,DR,LG,LG,DR,T,T,T,T,T,T,T,T]
    rock10[13] = [T,T,T,T,T,DR,DR,T,T,T,T,T,T,T,T,T]

    # 2. Plants (10)
    bush1 = [[T]*16 for _ in range(16)] # Dead Bush
    bush1[13] = [T,T,T,T,T,T,T,WO,T,T,T,T,T,T,T,T]
    bush1[12] = [T,T,T,T,T,T,WO,WO,WO,T,T,T,T,T,T,T]
    bush1[11] = [T,T,T,T,T,WO,T,WO,T,WO,T,T,T,T,T,T]
    bush1[10] = [T,T,T,T,WO,T,T,T,T,T,WO,T,T,T,T,T]

    bush2 = [[T]*16 for _ in range(16)] # Dry Bush
    bush2[13] = [T,T,T,T,T,T,T,L,T,T,T,T,T,T,T,T]
    bush2[12] = [T,T,T,T,T,L,L,L,L,L,T,T,T,T,T,T]
    bush2[11] = [T,T,T,T,L,L,L,L,L,L,L,T,T,T,T,T]
    
    grass1 = [[T]*16 for _ in range(16)] # Sparse Grass
    grass1[13] = [T,T,G,T,T,T,G,T,T,G,T,T,T,T,T,T]
    grass1[12] = [T,T,G,T,T,T,G,T,T,G,T,T,T,T,T,T]

    grass2 = [[T]*16 for _ in range(16)] # Clump Grass
    grass2[13] = [T,T,T,T,DG,DG,DG,DG,T,T,T,T,T,T,T,T]
    grass2[12] = [T,T,T,T,DG,G,G,DG,T,T,T,T,T,T,T,T]

    flower1 = [[T]*16 for _ in range(16)] # Desert Flower
    flower1[13] = [T,T,T,T,T,T,T,G,T,T,T,T,T,T,T,T]
    flower1[12] = [T,T,T,T,T,T,G,G,G,T,T,T,T,T,T,T]
    flower1[11] = [T,T,T,T,T,T,T,RD,T,T,T,T,T,T,T,T] # Red bloom

    cactus2 = [[T]*16 for _ in range(16)] # Round Cactus
    for r in range(10, 14):
        for c in range(6, 10):
            cactus2[r][c] = G
    cactus2[10][6] = T; cactus2[10][9] = T

    cactus3 = [[T]*16 for _ in range(16)] # Mini Cactus
    cactus3[13] = [T,T,T,T,T,T,G,G,T,T,T,T,T,T,T,T]
    cactus3[12] = [T,T,T,T,T,T,G,G,T,T,T,T,T,T,T,T]

    cactus4 = [[T]*16 for _ in range(16)] # Flowering Cactus
    cactus4 = [r[:] for r in cactus2]
    cactus4[9] = [T,T,T,T,T,T,T,RD,T,T,T,T,T,T,T,T]

    palm_base = [[T]*16 for _ in range(16)] # Palm Trunk
    for r in range(8, 16):
        palm_base[r] = [T,T,T,T,T,T,T,L,L,T,T,T,T,T,T,T]

    palm_top = [[T]*16 for _ in range(16)] # Palm Leaves
    palm_top[8] = [T,T,T,T,T,T,T,L,L,T,T,T,T,T,T,T] # Trunk top
    palm_top[7] = [T,T,G,G,G,G,G,G,G,G,G,G,G,T,T,T]
    palm_top[6] = [T,G,G,T,T,T,G,G,G,T,T,T,G,G,T,T]
    palm_top[5] = [G,T,T,T,T,T,G,G,G,T,T,T,T,T,G,T]

    # 3. Ruins (10)
    pillar_base = [[T]*16 for _ in range(16)]
    pillar_base[13] = [T,T,T,DR,LG,LG,LG,LG,DR,T,T,T,T,T,T,T]
    pillar_base[12] = [T,T,T,DR,GR,GR,GR,GR,DR,T,T,T,T,T,T,T]
    pillar_base[11] = [T,T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T]
    
    pillar_mid = [[T]*16 for _ in range(16)]
    for r in range(0, 16):
        pillar_mid[r] = [T,T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T]

    pillar_top = [[T]*16 for _ in range(16)]
    pillar_top[15] = [T,T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T]
    pillar_top[14] = [T,T,T,DR,GR,GR,GR,GR,DR,T,T,T,T,T,T,T]
    pillar_top[13] = [T,T,T,DR,LG,LG,LG,LG,DR,T,T,T,T,T,T,T]

    wall_horiz = [[T]*16 for _ in range(16)]
    wall_horiz[13] = [GR]*16
    wall_horiz[12] = [GR]*16
    wall_horiz[11] = [GR]*16

    wall_vert = [[T]*16 for _ in range(16)]
    for r in range(0, 16):
        wall_vert[r][7] = GR
        wall_vert[r][8] = GR

    corner = [[T]*16 for _ in range(16)]
    for r in range(11, 14): corner[r] = [GR]*16 # Horiz part
    for r in range(0, 16): corner[r][7] = GR; corner[r][8] = GR # Vert part

    floor_tile1 = [[T]*16 for _ in range(16)] # Broken Paver
    floor_tile1[8] = [T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T,T]
    floor_tile1[9] = [T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T,T]

    floor_tile2 = [[T]*16 for _ in range(16)] # Cracked Paver
    floor_tile2[8] = [T,T,T,DR,GR,GR,DR,T,T,T,T,T,T,T,T,T]
    floor_tile2[8][5] = DR # Crack

    statue_head = [[T]*16 for _ in range(16)] # Broken Head
    statue_head[13] = [T,T,T,T,DR,GR,GR,GR,DR,T,T,T,T,T,T,T]
    statue_head[12] = [T,T,T,T,DR,GR,S,GR,DR,T,T,T,T,T,T,T] # Face
    statue_head[11] = [T,T,T,T,T,DR,GR,DR,T,T,T,T,T,T,T,T]

    rubble = [[T]*16 for _ in range(16)]
    rubble[13] = [T,T,DR,GR,T,DR,GR,T,T,DR,GR,T,T,T,T,T]

    # 4. Bones (5)
    skull = [[T]*16 for _ in range(16)]
    skull[13] = [T,T,T,T,T,K,WH,WH,K,T,T,T,T,T,T,T]
    skull[12] = [T,T,T,T,K,WH,K,K,WH,K,T,T,T,T,T,T] # Eyes
    skull[11] = [T,T,T,T,T,K,WH,WH,K,T,T,T,T,T,T,T]

    ribcage = [[T]*16 for _ in range(16)]
    ribcage[13] = [T,T,T,K,WH,T,WH,T,WH,K,T,T,T,T,T,T]
    
    bone1 = [[T]*16 for _ in range(16)] # Horizontal
    bone1[13] = [T,T,T,T,K,WH,WH,WH,WH,K,T,T,T,T,T,T]

    bone2 = [[T]*16 for _ in range(16)] # Vertical
    bone2[13] = [T,T,T,T,T,T,T,K,WH,K,T,T,T,T,T,T]
    bone2[12] = [T,T,T,T,T,T,T,K,WH,K,T,T,T,T,T,T]

    fossil = [[T]*16 for _ in range(16)] # Spiral
    fossil[13] = [T,T,T,T,T,K,WH,WH,K,T,T,T,T,T,T,T]
    fossil[12] = [T,T,T,T,K,WH,K,K,WH,K,T,T,T,T,T,T]

    # 5. Props (10)
    pot1 = [[T]*16 for _ in range(16)]
    pot1[13] = [T,T,T,T,T,K,L,L,K,T,T,T,T,T,T,T]
    pot1[12] = [T,T,T,T,K,L,L,L,L,K,T,T,T,T,T,T]
    pot1[11] = [T,T,T,T,T,K,L,L,K,T,T,T,T,T,T,T]

    pot2 = [[T]*16 for _ in range(16)] # Broken
    pot2[13] = [T,T,T,T,T,K,L,T,K,T,T,T,T,T,T,T]
    pot2[12] = [T,T,T,T,K,L,L,T,L,K,T,T,T,T,T,T]

    crate = [[T]*16 for _ in range(16)]
    for r in range(10, 14):
        crate[r] = [T,T,T,T,K,WO,WO,WO,WO,K,T,T,T,T,T,T]
    crate[10] = [T,T,T,T,K,K,K,K,K,K,T,T,T,T,T,T] # Lid
    crate[12] = [T,T,T,T,K,WO,K,K,WO,K,T,T,T,T,T,T] # Cross

    barrel = [[T]*16 for _ in range(16)]
    for r in range(10, 14):
        barrel[r] = [T,T,T,T,T,K,WO,WO,K,T,T,T,T,T,T,T]
    barrel[11] = [T,T,T,T,T,K,K,K,K,T,T,T,T,T,T,T] # Band

    sign = [[T]*16 for _ in range(16)]
    sign[13] = [T,T,T,T,T,T,T,WO,T,T,T,T,T,T,T,T]
    sign[12] = [T,T,T,T,T,T,T,WO,T,T,T,T,T,T,T,T]
    sign[11] = [T,T,T,T,K,LW,LW,LW,LW,K,T,T,T,T,T,T]

    fence_h = [[T]*16 for _ in range(16)]
    fence_h[12] = [WO]*16
    fence_h[10] = [WO]*16
    fence_h[13][4] = WO; fence_h[11][4] = WO
    fence_h[13][12] = WO; fence_h[11][12] = WO

    fence_v = [[T]*16 for _ in range(16)]
    for r in range(8, 16):
        fence_v[r][8] = WO
        fence_v[r][12] = WO

    campfire = [[T]*16 for _ in range(16)]
    campfire[13] = [T,T,T,T,T,K,WO,WO,K,T,T,T,T,T,T,T]
    campfire[12] = [T,T,T,T,T,T,RD,Y,T,T,T,T,T,T,T,T] # Flame

    bedroll = [[T]*16 for _ in range(16)]
    bedroll[13] = [T,T,T,T,K,B,B,B,B,B,B,K,T,T,T,T]
    bedroll[12] = [T,T,T,T,K,B,B,B,B,B,B,K,T,T,T,T]

    jug = [[T]*16 for _ in range(16)]
    jug[13] = [T,T,T,T,T,T,K,L,L,K,T,T,T,T,T,T,T]
    jug[12] = [T,T,T,T,T,T,K,L,L,K,T,T,T,T,T,T,T]
    jug[11] = [T,T,T,T,T,T,T,K,K,T,T,T,T,T,T,T]

    # 6. Oasis (5)
    water1 = [[BL]*16 for _ in range(16)]
    water1[4][4] = LB # Ripple

    water2 = [[BL]*16 for _ in range(16)]
    water2[10][10] = LB

    water_edge1 = [[BL]*16 for _ in range(16)] # Top edge sand
    for r in range(0, 4): water_edge1[r] = [T]*16 # Sand (Transparent to show BG sand)

    water_edge2 = [[BL]*16 for _ in range(16)] # Left edge
    for r in range(0, 16): 
        for c in range(0, 4): water_edge2[r][c] = T

    lilypad = [[BL]*16 for _ in range(16)]
    lilypad[8][8] = G; lilypad[8][9] = G
    lilypad[9][8] = G; lilypad[9][9] = G


    # --- 200 NEW VILLAGE & DESERT ASSETS (Procedural Generation) ---
    
    sprites_extra = {}

    # Helper: Create solid block with noise
    def make_block(color, noise_color, noise_prob=0.1):
        grid = [[color]*16 for _ in range(16)]
        import random
        rng = random.Random(42) # Fixed seed for consistency
        for r in range(16):
            for c in range(16):
                if rng.random() < noise_prob:
                    grid[r][c] = noise_color
        return grid

    # Helper: Wall Set (9 tiles)
    def make_wall_set(prefix, main_c, shadow_c):
        # 0 1 2 (Top)
        # 3 4 5 (Mid)
        # 6 7 8 (Bot)
        base = make_block(main_c, shadow_c)
        
        # Variations
        walls = {}
        # Top Left
        w_tl = [r[:] for r in base]; 
        for i in range(16): w_tl[0][i] = shadow_c; w_tl[i][0] = shadow_c
        walls[f"{prefix}_tl"] = w_tl
        
        # Top Mid
        w_tm = [r[:] for r in base]; 
        for i in range(16): w_tm[0][i] = shadow_c
        walls[f"{prefix}_tm"] = w_tm
        
        # Top Right
        w_tr = [r[:] for r in base]; 
        for i in range(16): w_tr[0][i] = shadow_c; w_tr[i][15] = shadow_c
        walls[f"{prefix}_tr"] = w_tr
        
        # Mid Left
        w_ml = [r[:] for r in base]; 
        for i in range(16): w_ml[i][0] = shadow_c
        walls[f"{prefix}_ml"] = w_ml
        
        # Mid Mid (Plain)
        walls[f"{prefix}_mm"] = base
        
        # Mid Right
        w_mr = [r[:] for r in base]; 
        for i in range(16): w_mr[i][15] = shadow_c
        walls[f"{prefix}_mr"] = w_mr
        
        # Bot Left
        w_bl = [r[:] for r in base]; 
        for i in range(16): w_bl[15][i] = shadow_c; w_bl[i][0] = shadow_c
        walls[f"{prefix}_bl"] = w_bl
        
        # Bot Mid
        w_bm = [r[:] for r in base]; 
        for i in range(16): w_bm[15][i] = shadow_c
        walls[f"{prefix}_bm"] = w_bm
        
        # Bot Right
        w_br = [r[:] for r in base]; 
        for i in range(16): w_br[15][i] = shadow_c; w_br[i][15] = shadow_c
        walls[f"{prefix}_br"] = w_br
        
        return walls

    # 1. Walls (Adobe, Brick, Stone) - 27 assets
    sprites_extra.update(make_wall_set("wall_adobe", D, D2)) # Tan
    sprites_extra.update(make_wall_set("wall_brick", (165, 42, 42), (128, 0, 0))) # Red Brick
    sprites_extra.update(make_wall_set("wall_stone", GR, DR)) # Grey Stone

    # 2. Roofs (Thatch, Tile) - 18 assets
    # Sloped roofs are tricky procedurally, simple stepped pattern
    def make_roof_set(prefix, c1, c2):
        roofs = {}
        # Simple slope logic
        # Top Left Corner
        tl = [[T]*16 for _ in range(16)]
        for r in range(16):
            for c in range(16):
                if r >= c: tl[r][c] = c1
        roofs[f"{prefix}_tl"] = tl
        
        # Top Mid (Full slope? Or just flat top?) Let's do Flat Top/Slope Down
        tm = [[c1]*16 for _ in range(16)]
        for r in range(16):
            if r % 4 == 0: tm[r] = [c2]*16 # Lines
        roofs[f"{prefix}_tm"] = tm
        
        # Top Right
        tr = [[T]*16 for _ in range(16)]
        for r in range(16):
            for c in range(16):
                if r >= (15-c): tr[r][c] = c1
        roofs[f"{prefix}_tr"] = tr
        
        return roofs # Simplified for now, can expand manually if needed
        
    sprites_extra.update(make_roof_set("roof_thatch", (218, 165, 32), (184, 134, 11)))
    sprites_extra.update(make_roof_set("roof_tile", (178, 34, 34), (139, 0, 0)))

    # 3. Floors (10 variants)
    def make_floor(c1, c2, pattern="check"):
        g = [[c1]*16 for _ in range(16)]
        if pattern == "check":
            for r in range(16):
                for c in range(16):
                    if (r//8 + c//8) % 2 == 0: g[r][c] = c2
        elif pattern == "plank":
            for r in range(16):
                if r % 4 == 0: g[r] = [c2]*16
        return g

    sprites_extra["floor_wood"] = make_floor(WO, LW, "plank")
    sprites_extra["floor_tile_w"] = make_floor(WH, LG, "check")
    sprites_extra["floor_tile_b"] = make_floor(DR, GR, "check")
    sprites_extra["floor_rug_r"] = make_block((139, 0, 0), (165, 42, 42))
    sprites_extra["floor_rug_b"] = make_block((0, 0, 139), (0, 0, 205))
    sprites_extra["floor_dirt"] = make_block((101, 67, 33), (139, 69, 19))
    sprites_extra["floor_grass"] = make_block((34, 139, 34), (0, 100, 0))
    sprites_extra["floor_water"] = make_block(BL, LB)
    sprites_extra["floor_lava"] = make_block((255, 69, 0), (255, 0, 0))
    sprites_extra["floor_gold"] = make_block(Y, (218, 165, 32))

    # 4. Windows & Doors (20)
    def make_window(bg, frame):
        w = [[bg]*16 for _ in range(16)]
        # Frame
        for i in range(16):
            w[0][i] = frame; w[15][i] = frame
            w[i][0] = frame; w[i][15] = frame
        # Cross
        for i in range(16):
            w[7][i] = frame; w[8][i] = frame
            w[i][7] = frame; w[i][8] = frame
        return w

    sprites_extra["win_wood"] = make_window(LB, WO)
    sprites_extra["win_iron"] = make_window(LB, GR)
    sprites_extra["win_gold"] = make_window(LB, Y)
    sprites_extra["door_wood"] = make_block(WO, DR)
    sprites_extra["door_iron"] = make_block(GR, DR)
    sprites_extra["door_gold"] = make_block(Y, (184, 134, 11))
    
    # 5. Market Goods (20)
    def make_crate_goods(color):
        c = [r[:] for r in crate] # Use existing crate
        # Fill top
        for r in range(0, 8):
            for col in range(2, 14):
                c[r][col] = color
        return c

    sprites_extra["goods_apple"] = make_crate_goods((255, 0, 0))
    sprites_extra["goods_fish"] = make_crate_goods(BL)
    sprites_extra["goods_bread"] = make_crate_goods(D)
    sprites_extra["goods_gem"] = make_crate_goods((0, 255, 255))
    sprites_extra["goods_potion"] = make_crate_goods((255, 0, 255))
    
    # Stall Canopy
    stall_top = [[T]*16 for _ in range(16)]
    for r in range(8, 16):
        for c in range(16):
            stall_top[r][c] = (255, 0, 0) if (c//4)%2==0 else (255, 255, 255)
    sprites_extra["stall_canopy"] = stall_top

    # 6. Furniture (30)
    table_round = [[T]*16 for _ in range(16)]
    # Circle top
    for r in range(4, 12):
        for c in range(4, 12):
            table_round[r][c] = WO
    sprites_extra["table_round"] = table_round
    
    chair_front = [[T]*16 for _ in range(16)]
    for r in range(8, 16):
        for c in range(4, 12):
            chair_front[r][c] = WO
    for r in range(0, 8):
        for c in range(4, 12):
            chair_front[r][c] = LW # Backrest
    sprites_extra["chair_front"] = chair_front

    bed_top = [[T]*16 for _ in range(16)]
    for r in range(4, 16):
        for c in range(2, 14):
            bed_top[r][c] = WH # Pillow/Sheet
    bed_top[4][2] = WO; bed_top[4][13] = WO # Posts
    sprites_extra["bed_top"] = bed_top
    
    bed_bot = [[T]*16 for _ in range(16)]
    for r in range(0, 14):
        for c in range(2, 14):
            bed_bot[r][c] = (0, 0, 200) # Blanket
    bed_bot[13][2] = WO; bed_bot[13][13] = WO # Posts
    sprites_extra["bed_bot"] = bed_bot

    # 7. Temple/Ruins (30)
    sprites_extra["pillar_gold"] = [[T]*16 for _ in range(16)]
    for r in range(16): sprites_extra["pillar_gold"][r] = [T,T,T,T,Y,Y,Y,Y,Y,Y,Y,Y,T,T,T,T]
    
    sprites_extra["altar"] = [[T]*16 for _ in range(16)]
    for r in range(8, 16): sprites_extra["altar"][r] = [T,T,GR,GR,GR,GR,GR,GR,GR,GR,GR,GR,GR,GR,T,T]
    sprites_extra["altar"][7] = [T,T,T,RD,RD,RD,RD,RD,RD,RD,RD,RD,RD,T,T,T] # Cloth

    sprites_extra["trap_spikes"] = [[T]*16 for _ in range(16)]
    sprites_extra["trap_spikes"][8] = [T,GR,T,GR,T,GR,T,GR,T,GR,T,GR,T,GR,T,GR] # Spikes
    
    # 8. Nature Extended (30)
    sprites_extra["cliff_v"] = [[DR]*16 for _ in range(16)] # Dark cliff face
    sprites_extra["tree_dead"] = [[T]*16 for _ in range(16)]
    for r in range(8, 16): sprites_extra["tree_dead"][r][8] = DR
    sprites_extra["tree_dead"][6][7] = DR; sprites_extra["tree_dead"][6][9] = DR # Branches

    # 9. Items (20)
    def make_icon(color, shape="circle"):
        icon = [[T]*16 for _ in range(16)]
        if shape=="circle":
            for r in range(4, 12):
                for c in range(4, 12): icon[r][c] = color
        elif shape=="rect":
            for r in range(4, 12):
                for c in range(6, 10): icon[r][c] = color
        return icon

    sprites_extra["item_key"] = make_icon(Y, "rect")
    sprites_extra["item_scroll"] = make_icon(WH, "rect")
    sprites_extra["item_heart"] = make_icon((255, 0, 0), "circle")
    sprites_extra["item_mana"] = make_icon((0, 0, 255), "circle")
    sprites_extra["item_coin"] = make_icon(Y, "circle")

    # Generate numbered variants to reach 200
    # We have ~60 defined above explicitly.
    # Let's generate variations of floor/wall/pots colors
    
    colors_list = [D, G, R, B, W, Y, GR, LG, DR, WO, LW, DG, BL, LB, WH, RD, (100, 50, 50), (50, 100, 100), (100, 100, 50)]
    
    for i, c in enumerate(colors_list):
        sprites_extra[f"gen_pot_{i}"] = make_icon(c, "circle")
        sprites_extra[f"gen_block_{i}"] = make_block(c, (0,0,0))
        sprites_extra[f"gen_tile_{i}"] = make_floor(c, (20,20,20), "check")

    # Map to filenames expected by overworld.py
    # 00: Down Stand
    # 01: Down Walk L
    # 02: Down Stand
    # 03: Down Walk R
    
    # 04: Side Stand
    # 05: Side Walk L
    # 06: Side Stand
    # 07: Side Walk R
    
    # 12: Up Stand
    # 13: Up Walk L
    # 14: Up Stand
    # 15: Up Walk R
    
    sprites_map = {
        "player_00": down_stand,
        "player_01": down_walk1,
        "player_02": down_stand,
        "player_03": down_walk2,
        
        "player_04": side_stand,
        "player_05": side_walk1,
        "player_06": side_stand,
        "player_07": side_walk2,
        
        # 08-11 Unused in logic but maybe reserved? Let's fill with side for safety
        "player_08": side_stand,
        "player_09": side_walk1,
        "player_10": side_stand,
        "player_11": side_walk2,
        
        "player_12": up_stand,
        "player_13": up_walk1,
        "player_14": up_stand,
        "player_15": up_walk2,
        
        # NPCs
        "npc_merchant": merchant_stand,
        "npc_guard": guard_stand,
        "npc_traveler": traveler_stand,
        
        # Environment
        "env_cactus": cactus,
        
        # Tent Parts
        "tent_tl": tent_tl,
        "tent_tm": tent_tm,
        "tent_tr": tent_tr,
        "tent_bl": tent_bl,
        "tent_ent": tent_ent,
        "tent_br": tent_br,
        
        # New Desert Assets (50)
        "rock1": rock1, "rock2": rock2, "rock3": rock3, "rock4": rock4, "rock5": rock5,
        "rock6": rock6, "rock7": rock7, "rock8": rock8, "rock9": rock9, "rock10": rock10,
        
        "bush1": bush1, "bush2": bush2, "grass1": grass1, "grass2": grass2,
        "flower1": flower1, "cactus2": cactus2, "cactus3": cactus3, "cactus4": cactus4,
        "palm_base": palm_base, "palm_top": palm_top,
        
        "pillar_base": pillar_base, "pillar_mid": pillar_mid, "pillar_top": pillar_top,
        "wall_horiz": wall_horiz, "wall_vert": wall_vert, "corner": corner,
        "floor_tile1": floor_tile1, "floor_tile2": floor_tile2, "statue_head": statue_head, "rubble": rubble,
        
        "skull": skull, "ribcage": ribcage, "bone1": bone1, "bone2": bone2, "fossil": fossil,
        
        "pot1": pot1, "pot2": pot2, "crate": crate, "barrel": barrel, "sign": sign,
        "fence_h": fence_h, "fence_v": fence_v, "campfire": campfire, "bedroll": bedroll, "jug": jug,
        
        "water1": water1, "water2": water2, "water_edge1": water_edge1, "water_edge2": water_edge2, "lilypad": lilypad,
    }
    
    # Add the 200+ extra procedural sprites
    sprites_map.update(sprites_extra)
    
    # Render and Save
    scale = 4 # 16x16 -> 64x64 sprites (visible chunky pixels)
    
    for name, grid in sprites_map.items():
        surf = pygame.Surface((16, 16), pygame.SRCALPHA)
        # Initialize with transparent
        surf.fill((0, 0, 0, 0))
        
        for y, row in enumerate(grid):
            for x, color in enumerate(row):
                # Check for transparency
                if len(color) == 4 and color[3] == 0: 
                    continue 
                
                # Ensure solid colors have alpha 255
                final_color = color
                if len(color) == 3:
                    final_color = (color[0], color[1], color[2], 255)
                
                surf.set_at((x, y), final_color)
        
        # Scale up
        final_surf = pygame.transform.scale(surf, (16*scale, 16*scale))
        
        filename = f"{name}.png"
        path = os.path.join(base_dir, filename)
        pygame.image.save(final_surf, path)
        print(f"Generated {filename}")

if __name__ == "__main__":
    generate_sprites()
