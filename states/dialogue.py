import pygame
from core.constants import *


class DialogueState:
    def __init__(self, game):
        self.game = game

    def update(self, inp):
        g = self.game
        if inp["interact"]:
            g.state = STATE_OVERWORLD
            if g.dialogue_callback:
                g.dialogue_callback()
                g.dialogue_callback = None

        elif inp["cancel"]:
            g.state = STATE_OVERWORLD
            g.dialogue_callback = None

    def draw(self):
        g = self.game
        g.states["overworld"].draw()
        g.renderer.draw_dialogue_box(g.dialogue_lines)
