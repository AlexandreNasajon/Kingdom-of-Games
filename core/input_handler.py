import pygame
from core.constants import STATE_OVERWORLD, STATE_COLLECTION


class InputHandler:
    def __init__(self):
        self.joysticks = []
        for i in range(pygame.joystick.get_count()):
            js = pygame.joystick.Joystick(i)
            js.init()
            self.joysticks.append(js)

    def poll(self, state, is_moving):
        keys = pygame.key.get_pressed()
        events = pygame.event.get()

        data = {
            "dx": 0, "dy": 0,
            "interact": False,
            "cancel": False,
            "start": False,
            "scroll": 0,
        }

        for event in events:
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_z, pygame.K_e):
                    data["interact"] = True
                elif event.key in (pygame.K_ESCAPE, pygame.K_x, pygame.K_q):
                    data["cancel"] = True
                elif event.key in (pygame.K_SPACE, pygame.K_p):
                    data["start"] = True

                if event.key in (pygame.K_UP, pygame.K_w):
                    data["dy"] = -1
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    data["dy"] = 1
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    data["dx"] = -1
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    data["dx"] = 1

                if state == STATE_COLLECTION:
                    if event.key in (pygame.K_DOWN, pygame.K_s):
                        data["scroll"] = 1
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        data["scroll"] = -1

            if event.type == pygame.JOYBUTTONDOWN:
                if event.button == 0:
                    data["interact"] = True
                elif event.button == 1:
                    data["cancel"] = True
                elif event.button == 7:
                    data["start"] = True

            if event.type == pygame.JOYHATMOTION:
                hat = event.value
                data["dx"], data["dy"] = hat[0], -hat[1]
                if state == STATE_COLLECTION:
                    data["scroll"] = -hat[1]

        if not is_moving and state == STATE_OVERWORLD and data["dx"] == 0 and data["dy"] == 0:
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                data["dy"] = -1
            elif keys[pygame.K_DOWN] or keys[pygame.K_s]:
                data["dy"] = 1
            elif keys[pygame.K_LEFT] or keys[pygame.K_a]:
                data["dx"] = -1
            elif keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                data["dx"] = 1

        return data
