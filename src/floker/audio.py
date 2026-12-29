"""Процедурные звуки и музыка: синтез WAV и управление громкостью."""

import math
import random
import tempfile
import wave
from array import array
from pathlib import Path

import pygame

SR = 22050  # частота дискретизации

# Аккорды космического ambient (низкие и средние обертона — тёплые, без резких высоких)
_AMBIENT_CHORDS = [
    # Dm(add9)
    [73.42, 110.00, 146.83, 164.81, 174.61, 220.00],
    # Bbmaj7
    [58.27, 87.31, 116.54, 146.83, 174.61, 220.00],
    # Fmaj7(add9)
    [87.31, 130.81, 164.81, 196.00, 220.00, 261.63],
    # Csus2 / Am7
    [65.41, 98.00, 130.81, 146.83, 196.00, 220.00],
]


def _project_audio_dir() -> Path:
    root_dir = Path(__file__).resolve().parents[2] / "assets" / "audio"
    try:
        root_dir.mkdir(parents=True, exist_ok=True)
        test = root_dir / ".write_test"
        test.write_text("ok")
        test.unlink()
        return root_dir
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "floker_audio"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _write_wav(path: Path, samples: list[float], peak: float) -> None:
    max_val = max((abs(s) for s in samples), default=1.0) or 1.0
    scale = 32767 * peak / max_val
    pcm = array("h", (int(max(-32767, min(32767, round(s * scale)))) for s in samples))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def _synth_ambient(duration: float = 18.0) -> list[float]:
    """Медленные перекрывающиеся аккорды-пэды, колокольчики и круговое эхо (бесшовный цикл)."""
    n = int(duration * SR)
    buf = [0.0] * n
    seg = n / len(_AMBIENT_CHORDS)
    fade = seg * 0.38  # длинный мягкий кроссфейд между аккордами

    for ci, chord in enumerate(_AMBIENT_CHORDS):
        start = int(ci * seg - fade)
        end = int((ci + 1) * seg + fade)
        length = end - start
        env = [0.0] * length
        for j in range(length):
            pos = j
            if pos < fade:
                e = 0.5 - 0.5 * math.cos(math.pi * pos / fade)
            elif pos > length - fade:
                e = 0.5 - 0.5 * math.cos(math.pi * (length - pos) / fade)
            else:
                e = 1.0
            # Медленное «дыхание» громкости
            swell = 0.82 + 0.18 * math.sin(math.tau * 0.11 * ((start + j) / SR) + ci)
            env[j] = e * swell

        for note_idx, freq in enumerate(chord):
            base_amp = 0.16 / (1 + note_idx * 0.22)
            # Две слегка расстроенные копии дают мягкий хорус-эффект
            for detune, weight in ((1.0, 1.0), (1.0035, 0.7)):
                f = freq * detune
                step = math.tau * f / SR
                phase = (ci * 0.7 + note_idx * 1.3) % math.tau
                for j in range(length):
                    ph = phase + j * step
                    # Основной тон + мягкие октава/квинта обертона без резкости
                    s = math.sin(ph) + 0.22 * math.sin(2 * ph) + 0.08 * math.sin(3 * ph)
                    idx = (start + j) % n
                    buf[idx] += s * base_amp * weight * env[j]

    # Редкие нежные колокольчики на пентатонике
    bell_notes = [
        (0.8, 440.00), (3.5, 523.25), (6.2, 659.25), (9.1, 587.33),
        (11.4, 440.00), (13.6, 659.25), (15.5, 523.25),
    ]
    bell_len = int(2.6 * SR)
    for start_sec, freq in bell_notes:
        start_idx = int(start_sec * SR)
        step = math.tau * freq / SR
        for j in range(bell_len):
            t = j / SR
            attack = min(1.0, t / 0.04)
            tone = (math.sin(j * step) + 0.25 * math.sin(2 * j * step) * math.exp(-t * 2.5)) * attack * math.exp(-t * 1.6)
            buf[(start_idx + j) % n] += tone * 0.045

    # Круговое эхо — затяжки переносятся в начало, поэтому цикл бесшовный
    dry = buf[:]
    for delay_s, gain in ((0.43, 0.30), (0.79, 0.22), (1.37, 0.14), (2.11, 0.09)):
        d = int(delay_s * SR)
        for i in range(n):
            buf[i] += gain * dry[(i - d) % n]

    # Лёгкое сглаживание (простой сглаживающий фильтр от жёстких пиков)
    smooth = [0.0] * n
    for i in range(n):
        smooth[i] = 0.55 * buf[i] + 0.3 * buf[(i - 1) % n] + 0.15 * buf[(i - 2) % n]
    return smooth


def _synth_shoot(duration: float = 0.2) -> list[float]:
    """Приглушённый тяжёлый бластер: глубокая FM-волна без резких высоких обертонов."""
    rng = random.Random(7)
    n = int(duration * SR)
    out = []
    carrier_phase = 0.0
    mod_phase = 0.0
    noise_lp = 0.0
    for i in range(n):
        t = i / SR
        # Частота плавно уходит вниз от среднего баса, без пронзительного писка
        freq = 115.0 + 360.0 * math.exp(-t * 22.0)
        mod_freq = freq * 0.5
        # FM с быстро затухающим индексом модуляции — тёплый «гулкий» бластер
        mod_index = 2.2 * math.exp(-t * 18.0)
        mod_phase += math.tau * mod_freq / SR
        carrier_phase += math.tau * freq / SR
        body = math.sin(carrier_phase + mod_index * math.sin(mod_phase))

        # Плотный басовый подтон снизу для ощущения массы выстрела
        sub = 0.55 * math.sin(math.tau * (52.0 + 60.0 * math.exp(-t * 15.0)) * t)

        # Сглаженный низкочастотный шум (только тёплая «пыль» выстрела)
        alpha = 0.14 * math.exp(-t * 12.0) + 0.02
        noise_lp += alpha * (rng.uniform(-1.0, 1.0) - noise_lp)

        attack = min(1.0, t / 0.007)          # мягкая атака 7 мс вместо резкого щелчка
        env = attack * math.exp(-t * 13.0)
        tail_fade = min(1.0, (duration - t) / 0.025)
        out.append((body * 0.85 + sub * 0.6 + noise_lp * 0.35) * env * tail_fade)
    return out


def _synth_explosion(duration: float = 0.85) -> list[float]:
    """Качественный многослойный взрыв: суб-удар, мощное низкое гудение и плотный средний удар."""
    rng = random.Random(42)
    n = int(duration * SR)
    out = []
    brown = 0.0
    lp1 = lp2 = 0.0
    mid_lp = mid_hp = 0.0
    prev_noise = 0.0
    sub_phase = 0.0

    for i in range(n):
        t = i / SR
        white = rng.uniform(-1.0, 1.0)

        # 1. Суб-басовый удар с плавным падением частоты 95 -> 28 Гц
        freq = 28.0 + 68.0 * math.exp(-t * 9.0)
        sub_phase += math.tau * freq / SR
        sub = math.sin(sub_phase) * math.exp(-t * 3.4)

        # 2. Глубокий грохот: коричневый шум через 2-полюсный ФНЧ с падающей частотой среза
        brown = 0.985 * brown + white * 0.055
        cutoff = 0.32 * math.exp(-t * 2.6) + 0.025
        lp1 += cutoff * (brown - lp1)
        lp2 += cutoff * (lp1 - lp2)

        # 3. Плотный среднечастотный удар обломков (полосовой фильтр без белого шипения)
        lp_alpha = 0.22 * math.exp(-t * 4.0) + 0.04
        hp_alpha = 0.92
        mid_lp += lp_alpha * (white - mid_lp)
        mid_hp = hp_alpha * (mid_hp + mid_lp - prev_noise)
        prev_noise = mid_lp
        mid_body = (mid_lp - mid_hp * 0.55) * math.exp(-t * 11.0)

        attack = min(1.0, t / 0.005)
        tail_fade = min(1.0, (duration - t) / 0.08) ** 2  # плавное затухание до нуля без щелчка
        sample = sub * 1.15 + lp2 * 2.4 * math.exp(-t * 2.2) + mid_body * 0.55
        out.append(sample * attack * tail_fade)
    return out


def _synth_ui_click(duration: float = 0.13) -> list[float]:
    """Приятный мягкий звук меню: тёплая короткая «маримба»-нота с лёгким переливом вверх."""
    n = int(duration * SR)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SR
        freq = 587.33 + 146.83 * min(1.0, t / 0.03)  # мягкий подъём 587 -> 734 Гц
        phase += math.tau * freq / SR
        # Деревянно-стеклянный тембр без резких высоких обертонов
        tone = math.sin(phase) * 0.85 + math.sin(2 * phase) * 0.18 * math.exp(-t * 25.0)
        attack = min(1.0, t / 0.008)
        env = attack * math.exp(-t * 24.0)
        tail_fade = min(1.0, (duration - t) / 0.015)
        out.append(tone * env * tail_fade)
    return out


def _synth_buff(duration: float = 0.55) -> list[float]:
    """Звук подбора баффа: светлое восходящее мажорное арпеджио с перезвоном."""
    notes = [(0.0, 523.25), (0.055, 659.25), (0.11, 783.99), (0.165, 1046.50)]
    n = int(duration * SR)
    out = [0.0] * n
    for start_s, freq in notes:
        start = int(start_s * SR)
        step = math.tau * freq / SR
        length = min(n - start, int(0.36 * SR))
        for j in range(length):
            t = j / SR
            attack = min(1.0, t / 0.004)
            tone = math.sin(j * step) + 0.32 * math.sin(2 * j * step) + 0.12 * math.sin(3 * j * step)
            out[start + j] += tone * attack * math.exp(-t * 7.5) * 0.4

    dry = out[:]
    for delay_s, gain in ((0.065, 0.3), (0.13, 0.2), (0.21, 0.12)):
        d = int(delay_s * SR)
        for i in range(n):
            out[i] += gain * dry[(i - d) % n]
    return out


_ASSET_VERSION = "2"


def ensure_audio_assets() -> Path:
    """Создаёт или обновляет WAV-файлы в assets/audio при смене версии синтеза."""
    audio_dir = _project_audio_dir()
    version_file = audio_dir / ".version"
    need_regen = not version_file.exists() or version_file.read_text(encoding="utf-8") != _ASSET_VERSION

    files = {
        "ambient_menu.wav": (lambda: _synth_ambient(), 0.34),
        "shoot.wav": (lambda: _synth_shoot(), 0.42),
        "explosion.wav": (lambda: _synth_explosion(), 0.78),
        "buff.wav": (lambda: _synth_buff(), 0.62),
        "ui_click.wav": (lambda: _synth_ui_click(), 0.38),
    }
    for name, (synth, peak) in files.items():
        target = audio_dir / name
        if need_regen or not target.exists():
            _write_wav(target, synth(), peak)
    version_file.write_text(_ASSET_VERSION, encoding="utf-8")
    return audio_dir


class SoundManager:
    """Управляет музыкой меню и звуковыми эффектами с раздельной громкостью."""

    def __init__(self) -> None:
        self.available = False
        self.sfx_volume = 0.7
        self.music_volume = 0.5
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._music_loaded = False

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, 2, 512)
            pygame.mixer.set_num_channels(24)
            audio_dir = ensure_audio_assets()
            for key, filename in (
                ("shoot", "shoot.wav"),
                ("explosion", "explosion.wav"),
                ("buff", "buff.wav"),
                ("ui_click", "ui_click.wav"),
            ):
                self._sounds[key] = pygame.mixer.Sound(str(audio_dir / filename))
            self._music_path = str(audio_dir / "ambient_menu.wav")
            self.available = True
        except (pygame.error, OSError):
            self.available = False

        self.set_sfx_volume(self.sfx_volume)
        self.set_music_volume(self.music_volume)

    def set_sfx_volume(self, volume: float) -> None:
        self.sfx_volume = max(0.0, min(1.0, volume))
        factors = {"shoot": 0.55, "explosion": 0.85, "buff": 0.85, "ui_click": 0.75}
        for key, snd in self._sounds.items():
            snd.set_volume(self.sfx_volume * factors.get(key, 1.0))

    def set_music_volume(self, volume: float) -> None:
        self.music_volume = max(0.0, min(1.0, volume))
        if self.available:
            try:
                pygame.mixer.music.set_volume(self.music_volume)
            except pygame.error:
                pass

    def play_shoot(self) -> None:
        if self.available and self.sfx_volume > 0:
            self._sounds["shoot"].play()

    def play_explosion(self) -> None:
        if self.available and self.sfx_volume > 0:
            self._sounds["explosion"].play()

    def play_buff(self) -> None:
        if self.available and self.sfx_volume > 0:
            self._sounds["buff"].play()

    def play_ui_click(self) -> None:
        """Мягкий приятный звук нажатия на пункты меню."""
        if self.available and self.sfx_volume > 0:
            self._sounds["ui_click"].play()

    def start_menu_music(self) -> None:
        """Запускает мягкий ambient в меню (не перезапускает, если уже играет)."""
        if not self.available:
            return
        try:
            if not self._music_loaded:
                pygame.mixer.music.load(self._music_path)
                pygame.mixer.music.set_volume(self.music_volume)
                self._music_loaded = True
            if not pygame.mixer.music.get_busy():
                pygame.mixer.music.play(loops=-1)
            else:
                pygame.mixer.music.unpause()
        except pygame.error:
            pass

    def pause_music(self) -> None:
        if self.available and self._music_loaded:
            try:
                pygame.mixer.music.pause()
            except pygame.error:
                pass
