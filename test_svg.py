
import pygame
import os

pygame.init()
screen = pygame.display.set_mode((100, 100))

try:
    path = "assets/icons/card_icons/atk_sword.svg"
    if os.path.exists(path):
        print(f"File exists: {path}")
        img = pygame.image.load(path)
        print(f"Loaded successfully: {img}")
    else:
        print(f"File not found: {path}")
except Exception as e:
    print(f"Error loading SVG: {e}")

pygame.quit()
