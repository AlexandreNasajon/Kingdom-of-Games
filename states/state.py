class State:
    """Base class for all game states."""

    def __init__(self, game):
        self.game = game

    def enter(self):
        pass

    def exit(self):
        pass

    def update(self, dt):
        pass

    def handle_input(self, events):
        pass

    def draw(self, surface):
        pass
