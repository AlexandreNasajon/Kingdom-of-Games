import pygame
from core.constants import STATE_OVERWORLD, STATE_COLLECTION

STICK_DEADZONE = 0.4
STICK_REPEAT_DELAY = 300
STICK_REPEAT_INTERVAL = 120
TRIGGER_THRESHOLD = 0.5

XBOX_A = 0
XBOX_B = 1
XBOX_X = 2
XBOX_Y = 3
XBOX_LB = 4
XBOX_RB = 5
XBOX_SELECT = 6
XBOX_START = 7
XBOX_L3 = 8
XBOX_R3 = 9
XBOX_GUIDE = 10


class InputHandler:
    def __init__(self):
        pygame.joystick.init()
        self.joysticks = []
        self._init_joysticks()

        self._stick_dir = (0, 0)
        self._stick_held_since = 0
        self._stick_last_repeat = 0
        self._prev_hat = (0, 0)

    def _init_joysticks(self):
        self.joysticks = []
        for i in range(pygame.joystick.get_count()):
            js = pygame.joystick.Joystick(i)
            js.init()
            self.joysticks.append(js)

    def poll(self, state, is_moving):
        keys = pygame.key.get_pressed()
        events = pygame.event.get()
        now = pygame.time.get_ticks()

        data = {
            "dx": 0, "dy": 0,
            "interact": False,
            "cancel": False,
            "start": False,
            "scroll": 0,
            "tab_left": False,
            "tab_right": False,
            "shoulder_l": False,
            "shoulder_r": False,
            "mouse_clicked": False,
            "mouse_pos": (0, 0),
        }

        for event in events:
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:   # left click
                    data["mouse_clicked"] = True
                    data["mouse_pos"] = event.pos

            if event.type == pygame.JOYDEVICEADDED:
                self._init_joysticks()
            elif event.type == pygame.JOYDEVICEREMOVED:
                self._init_joysticks()

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_z, pygame.K_e):
                    data["interact"] = True
                elif event.key in (pygame.K_ESCAPE, pygame.K_x, pygame.K_q):
                    data["cancel"] = True
                elif event.key in (pygame.K_SPACE, pygame.K_p):
                    data["start"] = True
                elif event.key == pygame.K_TAB:
                    mods = pygame.key.get_mods()
                    if mods & pygame.KMOD_SHIFT:
                        data["tab_left"] = True
                    else:
                        data["tab_right"] = True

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
                btn = event.button
                if btn == XBOX_A:
                    data["interact"] = True
                elif btn == XBOX_B:
                    data["cancel"] = True
                elif btn == XBOX_X:
                    data["tab_left"] = True
                elif btn == XBOX_Y:
                    data["tab_right"] = True
                elif btn == XBOX_START:
                    data["start"] = True
                elif btn == XBOX_SELECT:
                    data["start"] = True
                elif btn == XBOX_LB:
                    data["shoulder_l"] = True
                    data["tab_left"] = True
                elif btn == XBOX_RB:
                    data["shoulder_r"] = True
                    data["tab_right"] = True

            if event.type == pygame.JOYHATMOTION:
                hx, hy = event.value
                px, py = self._prev_hat
                if hx != 0 and px == 0:
                    data["dx"] = hx
                if hy != 0 and py == 0:
                    data["dy"] = -hy
                    if state == STATE_COLLECTION:
                        data["scroll"] = -hy
                self._prev_hat = event.value

        stick_dx, stick_dy = self._read_left_stick()

        if abs(stick_dx) > STICK_DEADZONE or abs(stick_dy) > STICK_DEADZONE:
            new_dir = (
                1 if stick_dx > STICK_DEADZONE else (-1 if stick_dx < -STICK_DEADZONE else 0),
                1 if stick_dy > STICK_DEADZONE else (-1 if stick_dy < -STICK_DEADZONE else 0),
            )

            if new_dir != self._stick_dir:
                self._stick_dir = new_dir
                self._stick_held_since = now
                self._stick_last_repeat = now
                if data["dx"] == 0:
                    data["dx"] = new_dir[0]
                if data["dy"] == 0:
                    data["dy"] = new_dir[1]
                if state == STATE_COLLECTION and new_dir[1] != 0:
                    data["scroll"] = new_dir[1]
            else:
                elapsed = now - self._stick_held_since
                if elapsed > STICK_REPEAT_DELAY:
                    since_last = now - self._stick_last_repeat
                    if since_last > STICK_REPEAT_INTERVAL:
                        self._stick_last_repeat = now
                        if data["dx"] == 0:
                            data["dx"] = new_dir[0]
                        if data["dy"] == 0:
                            data["dy"] = new_dir[1]
                        if state == STATE_COLLECTION and new_dir[1] != 0:
                            data["scroll"] = new_dir[1]
        else:
            self._stick_dir = (0, 0)

        trigger_l, trigger_r = self._read_triggers()
        if trigger_l > TRIGGER_THRESHOLD:
            data["shoulder_l"] = True
            data["tab_left"] = True
        if trigger_r > TRIGGER_THRESHOLD:
            data["shoulder_r"] = True
            data["tab_right"] = True

        if not is_moving and state == STATE_OVERWORLD and data["dx"] == 0 and data["dy"] == 0:
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                data["dy"] = -1
            elif keys[pygame.K_DOWN] or keys[pygame.K_s]:
                data["dy"] = 1
            elif keys[pygame.K_LEFT] or keys[pygame.K_a]:
                data["dx"] = -1
            elif keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                data["dx"] = 1

            if data["dx"] == 0 and data["dy"] == 0 and self._stick_dir != (0, 0):
                data["dx"] = self._stick_dir[0]
                data["dy"] = self._stick_dir[1]

        return data

    def _read_left_stick(self):
        for js in self.joysticks:
            try:
                x = js.get_axis(0)
                y = js.get_axis(1)
                if abs(x) > STICK_DEADZONE or abs(y) > STICK_DEADZONE:
                    return x, y
            except pygame.error:
                continue
        return 0.0, 0.0

    def _read_triggers(self):
        lt, rt = 0.0, 0.0
        for js in self.joysticks:
            try:
                if js.get_numaxes() >= 6:
                    lt = max(lt, (js.get_axis(4) + 1.0) / 2.0)
                    rt = max(rt, (js.get_axis(5) + 1.0) / 2.0)
                elif js.get_numaxes() >= 5:
                    lt = max(lt, max(0.0, js.get_axis(2)))
                    rt = max(rt, max(0.0, js.get_axis(4) if js.get_numaxes() > 4 else 0.0))
            except pygame.error:
                continue
        return lt, rt
