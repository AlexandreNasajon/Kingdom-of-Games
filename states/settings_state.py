import pygame
import math
from core.constants import *
from core.renderer import draw_rect_alpha, draw_panel, draw_gradient_rect
from systems.sound_manager import SoundManager


class SettingsState:
    def __init__(self, game):
        self.game = game
        self.anim_timer = 0
        self.section_idx = 0
        self.option_idx = 0
        self.roadmap_scroll = 0
        self._volume_values = [i / 10.0 for i in range(0, 11)]

    def _ensure_defaults(self):
        if not hasattr(self.game, "qol_settings") or not isinstance(self.game.qol_settings, dict):
            self.game.qol_settings = {}
        defaults = {
            "reduced_motion": False,
            "screen_shake_scale": 1.0,
            "show_tutorial_hints": True,
            "show_fps": False,
            "compact_hud": False,
            "ui_scale": 1.0,
            "music_volume": 0.55,
            "sfx_volume": 0.55,
            "auto_save_after_duels": True,
        }
        for k, v in defaults.items():
            self.game.qol_settings.setdefault(k, v)

    def _sections(self):
        return [
            {
                "name": "Gameplay QoL",
                "items": [
                    ("auto_save_after_duels", "Auto-save after duels", [True, False], "Save after each duel"),
                    ("show_tutorial_hints", "Show tutorial hints", [True, False], "Show helper prompts"),
                    ("screen_shake_scale", "Screen shake", [0.0, 0.5, 1.0], "Combat impact intensity"),
                ],
            },
            {
                "name": "Accessibility",
                "items": [
                    ("reduced_motion", "Reduced motion", [False, True], "Lower particle density"),
                    ("show_fps", "Show FPS counter", [False, True], "Display frame rate"),
                    ("ui_scale", "UI scale", [1.0, 1.15, 1.3], "HUD and menus size"),
                ],
            },
            {
                "name": "Audio",
                "items": [
                    ("music_volume", "Music volume", self._volume_values, "Background music level"),
                    ("sfx_volume", "SFX volume", self._volume_values, "Effects loudness"),
                ],
            },
            {
                "name": "UI",
                "items": [
                    ("compact_hud", "Compact HUD", [False, True], "Use smaller HUD panels"),
                ],
            },
            {
                "name": "AAA Roadmap",
                "items": [],
            },
        ]

    def _format_value(self, key, value):
        if isinstance(value, bool):
            return "On" if value else "Off"
        if key.endswith("_volume"):
            return f"{int(value * 100)}%"
        if key == "screen_shake_scale":
            if value <= 0.0:
                return "Off"
            if value < 1.0:
                return "Low"
            return "Normal"
        if key == "ui_scale":
            return f"{int(value * 100)}%"
        return str(value)

    def _roadmap_rows(self):
        return [
            ("Implemented", "Settings + QoL toggles", "done"),
            ("Implemented", "Split game speed profiles", "done"),
            ("Implemented", "Overworld and match visual polish pass", "done"),
            ("Next", "Key remapping and controller profiles", "next"),
            ("Next", "Full combat log filters and bookmarks", "next"),
            ("Next", "Advanced deck analytics and matchup stats", "next"),
            ("Planned", "Accessibility color modes", "planned"),
            ("Planned", "Replay system and timeline scrubbing", "planned"),
            ("Planned", "Cloud saves and profile slots", "planned"),
            ("Planned", "Localization and subtitle controls", "planned"),
            ("Planned", "Daily quests and battle pass shell", "planned"),
            ("Planned", "Performance profiler overlay", "planned"),
            ("Planned", "Photo mode and spectator camera", "planned"),
            ("Planned", "Network-ready menu architecture", "planned"),
            ("Planned", "Narrative codex and lore journal", "planned"),
        ]

    def _apply_audio(self):
        s = self.game.qol_settings
        SoundManager.set_global_volumes(sfx=s.get("sfx_volume", 0.55), music=s.get("music_volume", 0.55))
        for st in self.game.states.values():
            snd = getattr(st, "_sound", None)
            if snd:
                snd.set_sfx_vol(s.get("sfx_volume", 0.55))
                snd.set_music_vol(s.get("music_volume", 0.55))

    def _change_current_option(self, direction):
        sections = self._sections()
        sec = sections[self.section_idx]
        items = sec.get("items", [])
        if not items:
            return
        self.option_idx = max(0, min(self.option_idx, len(items) - 1))
        key, _, values, _ = items[self.option_idx]
        current = self.game.qol_settings.get(key, values[0])
        try:
            idx = values.index(current)
        except ValueError:
            idx = 0
        idx = (idx + direction) % len(values)
        self.game.qol_settings[key] = values[idx]
        if key in ("music_volume", "sfx_volume"):
            self._apply_audio()

    def update(self, inp):
        self._ensure_defaults()
        self.anim_timer += UI_SPEED_MULTIPLIER

        sections = self._sections()
        sec = sections[self.section_idx]
        items = sec.get("items", [])
        if items:
            self.option_idx = max(0, min(self.option_idx, len(items) - 1))
        else:
            self.option_idx = 0

        if inp["cancel"] or inp["start"]:
            self.game.state = getattr(self.game, "settings_return_state", STATE_TITLE)
            return

        if inp.get("tab_left"):
            self.section_idx = (self.section_idx - 1) % len(sections)
            self.option_idx = 0
            return
        if inp.get("tab_right"):
            self.section_idx = (self.section_idx + 1) % len(sections)
            self.option_idx = 0
            return

        if items:
            if inp["dy"] != 0:
                self.option_idx = (self.option_idx + inp["dy"]) % len(items)
                pygame.time.wait(90)
                return
            if inp["dx"] != 0:
                self._change_current_option(inp["dx"])
                pygame.time.wait(90)
                return
            if inp["interact"]:
                self._change_current_option(1)
                pygame.time.wait(90)
                return
        else:
            rows = self._roadmap_rows()
            if inp["dy"] != 0 and rows:
                self.roadmap_scroll = max(0, min(max(0, len(rows) - 10), self.roadmap_scroll + inp["dy"]))
                pygame.time.wait(70)

    def draw(self):
        self._ensure_defaults()
        g = self.game
        r = g.renderer
        screen = g.screen

        t = self.anim_timer / 60.0
        draw_gradient_rect(screen, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (44, 30, 12), (18, 11, 4))
        for i in range(5):
            wy = int(330 + i * 32 + math.sin(t * 0.45 + i * 0.8) * 6)
            draw_rect_alpha(screen, (198, 152, 78, 12 - i * 2), (0, wy, SCREEN_WIDTH, 20))

        frame = pygame.Rect(22, 18, SCREEN_WIDTH - 44, SCREEN_HEIGHT - 36)
        draw_panel(screen, frame, border_radius=12)
        inner = frame.inflate(-8, -8)
        draw_gradient_rect(screen, inner, (42, 30, 16), (20, 13, 8))

        title = r.fonts.title.render("SETTINGS AND ROADMAP", True, (242, 216, 150))
        screen.blit(title, (frame.x + 16, frame.y + 10))
        sub = r.fonts.tiny.render("Tab: Section   Left/Right: Change   Esc: Back", True, (170, 145, 100))
        screen.blit(sub, (frame.x + 18, frame.y + 44))

        sections = self._sections()
        left = pygame.Rect(frame.x + 12, frame.y + 64, 190, frame.h - 82)
        right = pygame.Rect(left.right + 10, left.y, frame.w - left.w - 34, left.h)
        draw_rect_alpha(screen, (20, 14, 8, 190), left, border_radius=8)
        draw_rect_alpha(screen, (16, 11, 7, 180), right, border_radius=8)
        pygame.draw.rect(screen, (140, 112, 55), left, 1, border_radius=8)
        pygame.draw.rect(screen, (140, 112, 55), right, 1, border_radius=8)

        y = left.y + 10
        for i, sec in enumerate(sections):
            row = pygame.Rect(left.x + 8, y, left.w - 16, 32)
            is_sel = (i == self.section_idx)
            if is_sel:
                pulse = (math.sin(t * 2.8) + 1) * 0.5
                draw_rect_alpha(screen, (220, 170, 70, int(30 + pulse * 35)), row, border_radius=6)
                pygame.draw.rect(screen, (220, 182, 95), row, 1, border_radius=6)
            txt = r.fonts.small.render(sec["name"], True, (245, 220, 150) if is_sel else (190, 165, 120))
            screen.blit(txt, (row.x + 8, row.y + 7))
            y += 38

        sec = sections[self.section_idx]
        items = sec.get("items", [])
        if items:
            oy = right.y + 14
            for i, (key, label, _values, desc) in enumerate(items):
                row = pygame.Rect(right.x + 10, oy, right.w - 20, 56)
                is_sel = (i == self.option_idx)
                if is_sel:
                    draw_gradient_rect(screen, row, (70, 52, 24), (45, 31, 14))
                    pygame.draw.rect(screen, (214, 178, 82), row, 1, border_radius=7)
                else:
                    draw_rect_alpha(screen, (28, 19, 11, 140), row, border_radius=7)
                    pygame.draw.rect(screen, (90, 72, 40), row, 1, border_radius=7)

                value = self._format_value(key, g.qol_settings.get(key))
                label_s = r.fonts.normal.render(label, True, (235, 212, 158))
                value_s = r.fonts.normal.render(value, True, (255, 224, 110))
                desc_s = r.fonts.tiny.render(desc, True, (155, 132, 92))
                screen.blit(label_s, (row.x + 10, row.y + 6))
                screen.blit(value_s, (row.right - value_s.get_width() - 12, row.y + 6))
                screen.blit(desc_s, (row.x + 10, row.y + 32))
                oy += 64
        else:
            rows = self._roadmap_rows()
            visible = rows[self.roadmap_scroll:self.roadmap_scroll + 10]
            oy = right.y + 12
            for bucket, task, status in visible:
                row = pygame.Rect(right.x + 10, oy, right.w - 20, 42)
                draw_rect_alpha(screen, (28, 19, 11, 150), row, border_radius=6)
                if status == "done":
                    col = (95, 215, 120)
                elif status == "next":
                    col = (255, 210, 100)
                else:
                    col = (190, 160, 120)
                tag = r.fonts.tiny.render(bucket, True, col)
                txt = r.fonts.small.render(task, True, (230, 210, 165))
                screen.blit(tag, (row.x + 8, row.y + 5))
                screen.blit(txt, (row.x + 8, row.y + 20))
                oy += 46

            foot = r.fonts.tiny.render("Roadmap status: done / next / planned", True, (165, 140, 95))
            screen.blit(foot, (right.x + 12, right.bottom - 18))
