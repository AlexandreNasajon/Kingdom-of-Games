"""
Sound Manager — programmatic 8-bit / 16-bit style sound effects
All audio is synthesised at runtime; no audio files required for SFX.
Music is streamed from disk via pygame.mixer.music.
"""
import math
import os
import pygame

try:
    import numpy as np
    _HAS_NUMPY = True
except ImportError:
    _HAS_NUMPY = False

SAMPLE_RATE = 22050
_CHANNELS = 2   # stereo


# ── low-level waveform helpers (numpy path) ────────────────────────────────

def _sq(t, freq):
    """Square wave ±1."""
    return (np.sign(np.sin(2 * math.pi * freq * t)) * 0.9).astype(np.float32)

def _tri(t, freq):
    """Triangle wave ±1."""
    p = (freq * t) % 1.0
    return (2 * np.abs(2 * p - 1) - 1).astype(np.float32)

def _saw(t, freq):
    """Sawtooth wave ±1."""
    return (2 * ((freq * t) % 1.0) - 1).astype(np.float32)

def _sine(t, freq):
    return np.sin(2 * math.pi * freq * t).astype(np.float32)

def _noise(n):
    return np.random.uniform(-1, 1, n).astype(np.float32)

def _env_ar(frames, attack_f, release_f):
    """Attack-release envelope (0..1)."""
    env = np.ones(frames, dtype=np.float32)
    if attack_f > 0:
        env[:attack_f] = np.linspace(0, 1, attack_f)
    if release_f > 0:
        env[frames - release_f:] = np.linspace(1, 0, release_f)
    return env

def _env_exp_decay(frames, rate=4.0):
    t = np.linspace(0, 1, frames, endpoint=False)
    return np.exp(-rate * t).astype(np.float32)

def _build(mono_f32, volume=0.35):
    """Convert a mono float32 array to a stereo pygame.Sound."""
    clipped = np.clip(mono_f32 * volume * 32767, -32767, 32767).astype(np.int16)
    stereo = np.column_stack([clipped, clipped])
    return pygame.sndarray.make_sound(stereo)


def _note(freq, dur, wave='square', vol=0.35, decay_rate=4.0):
    """Single note as pygame.Sound."""
    frames = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, frames, endpoint=False)
    w = {'square': _sq, 'triangle': _tri, 'sawtooth': _saw, 'sine': _sine}.get(wave, _sq)
    raw = w(t, freq) * _env_exp_decay(frames, decay_rate)
    return _build(raw, vol)


def _sequence(*notes, gap=0.0):
    """Concatenate a list of (freq, dur, wave) tuples into one Sound."""
    parts = []
    gap_frames = int(SAMPLE_RATE * gap)
    silence = np.zeros(gap_frames, dtype=np.float32)
    for item in notes:
        if len(item) == 2:
            freq, dur = item
            wave = 'square'
        else:
            freq, dur, wave = item
        frames = int(SAMPLE_RATE * dur)
        t = np.linspace(0, dur, frames, endpoint=False)
        w = {'square': _sq, 'triangle': _tri, 'sawtooth': _saw, 'sine': _sine}.get(wave, _sq)
        raw = w(t, freq) * _env_exp_decay(frames, 5.0)
        parts.append(raw)
        if gap_frames:
            parts.append(silence)
    mono = np.concatenate(parts)
    return _build(mono, 0.35)


# ── SoundManager ──────────────────────────────────────────────────────────

class SoundManager:
    """
    Central sound manager.  Call play(name) to trigger a one-shot SFX.
    Music is handled separately via play_music() / stop_music().
    """

    GLOBAL_SFX_VOL = 0.55
    GLOBAL_MUSIC_VOL = 0.55

    def __init__(self):
        self._sounds: dict[str, pygame.Sound] = {}
        self._sfx_vol = SoundManager.GLOBAL_SFX_VOL
        self._music_vol = SoundManager.GLOBAL_MUSIC_VOL
        self._music_path = os.path.join("music", "main_theme.mp3")
        self._music_loaded = False
        self._enabled = True

        if _HAS_NUMPY and pygame.mixer.get_init():
            self._generate_all()

    # ── public API ──────────────────────────────────────────────────────

    def play(self, name: str):
        if not self._enabled:
            return
        snd = self._sounds.get(name)
        if snd:
            snd.set_volume(self._sfx_vol)
            snd.play()

    def play_music(self):
        """Start overworld background music (loops forever)."""
        if not self._music_loaded:
            if os.path.exists(self._music_path):
                try:
                    pygame.mixer.music.load(self._music_path)
                    pygame.mixer.music.set_volume(self._music_vol)
                    pygame.mixer.music.play(-1)  # -1 = loop forever
                    self._music_loaded = True
                except Exception:
                    pass
        elif not pygame.mixer.music.get_busy():
            try:
                pygame.mixer.music.play(-1)
            except Exception:
                pass

    def play_battle_music(self):
        """Battle uses the same main_theme — keep it playing seamlessly."""
        self.play_music()

    def stop_music(self):
        """Stop background music (e.g. entering battle)."""
        try:
            pygame.mixer.music.fadeout(400)
            self._music_loaded = False
        except Exception:
            pass

    def set_sfx_vol(self, v: float):
        self._sfx_vol = max(0.0, min(1.0, v))
        SoundManager.GLOBAL_SFX_VOL = self._sfx_vol

    def set_music_vol(self, v: float):
        self._music_vol = max(0.0, min(1.0, v))
        SoundManager.GLOBAL_MUSIC_VOL = self._music_vol
        try:
            pygame.mixer.music.set_volume(self._music_vol)
        except Exception:
            pass

    @classmethod
    def set_global_volumes(cls, sfx=None, music=None):
        if sfx is not None:
            cls.GLOBAL_SFX_VOL = max(0.0, min(1.0, float(sfx)))
        if music is not None:
            cls.GLOBAL_MUSIC_VOL = max(0.0, min(1.0, float(music)))
            try:
                pygame.mixer.music.set_volume(cls.GLOBAL_MUSIC_VOL)
            except Exception:
                pass

    # ── generation ──────────────────────────────────────────────────────

    def _generate_all(self):
        try:
            self._sounds["navigate"]      = self._gen_navigate()
            self._sounds["confirm"]       = self._gen_confirm()
            self._sounds["cancel"]        = self._gen_cancel()
            self._sounds["deploy"]        = self._gen_deploy()
            self._sounds["combat"]        = self._gen_combat()
            self._sounds["direct_attack"] = self._gen_direct_attack()
            self._sounds["destroy"]       = self._gen_destroy()
            self._sounds["poison"]        = self._gen_poison()
            self._sounds["burn"]          = self._gen_burn()
            self._sounds["heal"]          = self._gen_heal()
            self._sounds["ability"]       = self._gen_ability()
            self._sounds["defend"]        = self._gen_defend()
            self._sounds["draw"]          = self._gen_draw()
            self._sounds["coin"]          = self._gen_coin()
            self._sounds["victory"]       = self._gen_victory()
            self._sounds["defeat"]        = self._gen_defeat()
            self._sounds["phase_change"]  = self._gen_phase_change()
            self._sounds["buff"]          = self._gen_buff()
            self._sounds["debuff"]        = self._gen_debuff()
            self._sounds["token"]         = self._gen_token()
            self._sounds["shuffle"]       = self._gen_shuffle()
            self._sounds["your_turn"]     = self._gen_your_turn()
            self._sounds["select"]        = self._gen_select()
            self._sounds["collect"]       = self._gen_collect()
            self._sounds["inspect"]       = self._gen_inspect()
        except Exception:
            pass  # silently degrade if generation fails

    # ── individual sound recipes ──────────────────────────────────────

    def _gen_navigate(self):
        # Tiny square blip, very short
        frames = int(SAMPLE_RATE * 0.06)
        t = np.linspace(0, 0.06, frames, endpoint=False)
        raw = _sq(t, 660) * _env_exp_decay(frames, 8.0)
        return _build(raw, 0.22)

    def _gen_confirm(self):
        # Two-note ascending chord: 440 → 660
        return _sequence((440, 0.07, 'square'), (660, 0.09, 'square'))

    def _gen_cancel(self):
        # Descending: 440 → 330
        return _sequence((440, 0.07, 'square'), (330, 0.09, 'square'))

    def _gen_deploy(self):
        # Rising arpeggio: 220 → 330 → 440 → 660, with sparkle
        n = 4
        parts = []
        for i, freq in enumerate([220, 330, 440, 660]):
            dur = 0.06
            frames = int(SAMPLE_RATE * dur)
            t = np.linspace(0, dur, frames, endpoint=False)
            raw = _sq(t, freq) * _env_exp_decay(frames, 6.0)
            parts.append(raw)
        mono = np.concatenate(parts)
        return _build(mono, 0.30)

    def _gen_combat(self):
        # Impact: short noise burst + low thump
        frames_noise = int(SAMPLE_RATE * 0.08)
        frames_thump = int(SAMPLE_RATE * 0.12)
        noise_part = _noise(frames_noise) * _env_exp_decay(frames_noise, 10.0)
        t_thump = np.linspace(0, 0.12, frames_thump, endpoint=False)
        # Pitch-bending thump (freq drops)
        freq_sweep = 180 - 80 * np.linspace(0, 1, frames_thump)
        phase = np.cumsum(freq_sweep / SAMPLE_RATE) * 2 * math.pi
        thump = np.sin(phase).astype(np.float32) * _env_exp_decay(frames_thump, 8.0)
        mono = np.concatenate([noise_part * 0.5, thump])
        return _build(mono, 0.45)

    def _gen_direct_attack(self):
        # Dramatic low whoosh + impact
        frames = int(SAMPLE_RATE * 0.25)
        t = np.linspace(0, 0.25, frames, endpoint=False)
        freq_sweep = 300 * np.exp(-5 * t / 0.25)  # frequency drops fast
        phase = np.cumsum(freq_sweep / SAMPLE_RATE) * 2 * math.pi
        sweep = np.sin(phase).astype(np.float32)
        noise_hit = _noise(frames)
        env = _env_exp_decay(frames, 5.0)
        mono = (sweep * 0.6 + noise_hit * 0.4) * env
        return _build(mono, 0.50)

    def _gen_destroy(self):
        # Descending squeal: 880 → 110
        frames = int(SAMPLE_RATE * 0.22)
        t = np.linspace(0, 0.22, frames, endpoint=False)
        freq = 880 * np.exp(-math.log(8) * t / 0.22)  # 880 → 110
        phase = np.cumsum(freq / SAMPLE_RATE) * 2 * math.pi
        raw = np.sign(np.sin(phase)).astype(np.float32)
        env = _env_exp_decay(frames, 3.0)
        mono = raw * env
        # Add noise crunch
        mono += _noise(frames) * _env_exp_decay(frames, 12.0) * 0.3
        return _build(mono, 0.38)

    def _gen_poison(self):
        # Eerie warble: triangle wave with slow vibrato
        frames = int(SAMPLE_RATE * 0.30)
        t = np.linspace(0, 0.30, frames, endpoint=False)
        vibrato = 1 + 0.04 * np.sin(2 * math.pi * 5 * t)
        freq = 220 * vibrato
        p = (freq * t) % 1.0
        raw = (2 * np.abs(2 * p - 1) - 1).astype(np.float32)
        env = _env_ar(frames, int(0.05 * SAMPLE_RATE), int(0.10 * SAMPLE_RATE))
        return _build(raw * env, 0.28)

    def _gen_burn(self):
        # Crackling fire: filtered noise with envelope pops
        frames = int(SAMPLE_RATE * 0.20)
        raw = _noise(frames)
        # High-pass: just use raw noise, make it crackle with envelope pops
        env = np.ones(frames, dtype=np.float32)
        for _ in range(6):
            start = np.random.randint(0, frames - 10)
            env[start:start + 10] *= 3.0
        env = np.clip(env, 0, 1)
        return _build(raw * env * _env_exp_decay(frames, 3.0), 0.32)

    def _gen_heal(self):
        # Pleasant ascending arpeggio: C major chord 261 → 329 → 392 → 523
        return _sequence(
            (261, 0.08, 'sine'),
            (329, 0.08, 'sine'),
            (392, 0.08, 'sine'),
            (523, 0.12, 'sine'),
        )

    def _gen_ability(self):
        # Magical swoosh: rising sine sweep
        frames = int(SAMPLE_RATE * 0.25)
        t = np.linspace(0, 0.25, frames, endpoint=False)
        freq = 200 + 600 * (t / 0.25) ** 1.5
        phase = np.cumsum(freq / SAMPLE_RATE) * 2 * math.pi
        raw = np.sin(phase).astype(np.float32)
        env = _env_ar(frames, int(0.04 * SAMPLE_RATE), int(0.10 * SAMPLE_RATE))
        # Add sparkle triangle
        t2 = np.linspace(0, 0.25, frames, endpoint=False)
        sparkle = _tri(t2, 880) * 0.3 * _env_exp_decay(frames, 6.0)
        return _build((raw * 0.7 + sparkle) * env, 0.35)

    def _gen_defend(self):
        # Shield clank: metallic noise + mid-freq sine ping
        frames_noise = int(SAMPLE_RATE * 0.06)
        frames_ping  = int(SAMPLE_RATE * 0.18)
        noise_part = _noise(frames_noise) * _env_exp_decay(frames_noise, 15.0)
        t_ping = np.linspace(0, 0.18, frames_ping, endpoint=False)
        ping = _sine(t_ping, 520) * _env_exp_decay(frames_ping, 6.0)
        mono = np.concatenate([noise_part, ping])
        return _build(mono, 0.38)

    def _gen_draw(self):
        # Quick rising tick: very short square blip pair
        return _sequence((330, 0.04, 'square'), (440, 0.05, 'square'))

    def _gen_coin(self):
        # Bright ding: two sine pings
        return _sequence((880, 0.06, 'sine'), (1100, 0.09, 'sine'))

    def _gen_phase_change(self):
        # Bass thud + high ping — signals a meaningful transition
        frames_thud = int(SAMPLE_RATE * 0.10)
        t_thud = np.linspace(0, 0.10, frames_thud, endpoint=False)
        freq_sweep = 180 - 100 * np.linspace(0, 1, frames_thud)
        phase = np.cumsum(freq_sweep / SAMPLE_RATE) * 2 * math.pi
        thud = np.sin(phase).astype(np.float32) * _env_exp_decay(frames_thud, 8.0) * 0.8
        frames_ping = int(SAMPLE_RATE * 0.12)
        t_ping = np.linspace(0, 0.12, frames_ping, endpoint=False)
        ping = _sine(t_ping, 880) * _env_exp_decay(frames_ping, 7.0) * 0.6
        mono = np.concatenate([thud, ping])
        return _build(mono, 0.40)

    def _gen_your_turn(self):
        # Rising 3-note arpeggio C4→E4→G4 — uplifting "your turn" signal
        return _sequence(
            (262, 0.10, 'square'),
            (330, 0.10, 'square'),
            (392, 0.18, 'square'),
        )

    def _gen_select(self):
        # Ultra-short triangle tick — cursor movement feedback
        frames = int(SAMPLE_RATE * 0.05)
        t = np.linspace(0, 0.05, frames, endpoint=False)
        raw = _tri(t, 880) * _env_exp_decay(frames, 12.0)
        return _build(raw, 0.18)

    def _gen_collect(self):
        # Sparkle shimmer: descending sine + triangle shimmer — card collected
        frames = int(SAMPLE_RATE * 0.18)
        t = np.linspace(0, 0.18, frames, endpoint=False)
        freq = 1400 - 500 * (t / 0.18)  # descend from 1400→900
        phase = np.cumsum(freq / SAMPLE_RATE) * 2 * math.pi
        sweep = np.sin(phase).astype(np.float32)
        shimmer = _tri(t, 1200) * 0.3
        env = _env_ar(frames, int(0.01 * SAMPLE_RATE), int(0.06 * SAMPLE_RATE))
        return _build((sweep * 0.7 + shimmer) * env, 0.32)

    def _gen_inspect(self):
        # Soft sine pluck — card zoom/inspect feedback
        frames = int(SAMPLE_RATE * 0.12)
        t = np.linspace(0, 0.12, frames, endpoint=False)
        raw = _sine(t, 660) * _env_exp_decay(frames, 9.0)
        return _build(raw, 0.25)

    def _gen_buff(self):
        # Ascending two-note power-up
        return _sequence((440, 0.06, 'triangle'), (660, 0.09, 'triangle'))

    def _gen_debuff(self):
        # Descending low moan
        return _sequence((330, 0.08, 'triangle'), (220, 0.10, 'triangle'))

    def _gen_token(self):
        # Summon token: quick flurry of square beeps
        return _sequence(
            (330, 0.04, 'square'),
            (440, 0.04, 'square'),
            (330, 0.04, 'square'),
            (440, 0.07, 'square'),
        )

    def _gen_shuffle(self):
        # Card riffle: noise burst with rhythmic amplitude modulation
        dur = 0.38
        frames = int(SAMPLE_RATE * dur)
        noise = _noise(frames)
        t = np.linspace(0, dur, frames, endpoint=False)
        # 9 "flicks" across the duration — rhythmic chopping
        riffles = 9
        mod = np.abs(np.sin(math.pi * riffles * t / dur)) ** 0.6
        env = _env_ar(frames, int(0.02 * SAMPLE_RATE), int(0.14 * SAMPLE_RATE))
        # Opening thump (squaring up the deck)
        thump_frames = int(SAMPLE_RATE * 0.04)
        thump_t = np.linspace(0, 0.04, thump_frames, endpoint=False)
        thump = _sine(thump_t, 100) * _env_exp_decay(thump_frames, 10.0) * 0.7
        noise[:thump_frames] += thump
        return _build(noise * mod * env, 0.40)

    def _gen_victory(self):
        # 8-bit fanfare jingle (C major arpeggio then full chord)
        notes = [
            (262, 0.10, 'square'),
            (330, 0.10, 'square'),
            (392, 0.10, 'square'),
            (523, 0.10, 'square'),
            (659, 0.14, 'square'),
            (523, 0.07, 'square'),
            (659, 0.28, 'square'),
        ]
        return _sequence(*notes)

    def _gen_defeat(self):
        # Descending sad tune
        notes = [
            (392, 0.12, 'triangle'),
            (330, 0.12, 'triangle'),
            (294, 0.12, 'triangle'),
            (262, 0.20, 'triangle'),
            (196, 0.30, 'triangle'),
        ]
        return _sequence(*notes)
