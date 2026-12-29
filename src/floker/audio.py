"""Процедурные звуки и музыка: синтез WAV и управление громкостью."""

import math
import random
import tempfile
import wave
from array import array
from pathlib import Path

import pygame

SR = 44100  # студийная частота дискретизации для чистого качества звука


class _BiquadLP:
    """Двухполюсный резонансный фильтр нижних частот (RBJ biquad)."""

    def __init__(self, f0: float, q: float, sr: int) -> None:
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0
        self.set_params(f0, q, sr)

    def set_params(self, f0: float, q: float, sr: int) -> None:
        f0 = min(f0, sr * 0.45)
        w0 = math.tau * f0 / sr
        alpha = math.sin(w0) / (2 * q)
        cw = math.cos(w0)
        a0 = 1 + alpha
        self.b0 = ((1 - cw) / 2) / a0
        self.b1 = (1 - cw) / a0
        self.b2 = self.b0
        self.a1 = (-2 * cw) / a0
        self.a2 = (1 - alpha) / a0

    def process(self, x: float) -> float:
        y = (
            self.b0 * x + self.b1 * self.x1 + self.b2 * self.x2
            - self.a1 * self.y1 - self.a2 * self.y2
        )
        self.x2, self.x1 = self.x1, x
        self.y2, self.y1 = self.y1, y
        return y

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


def _synth_shoot(duration: float = 0.27) -> list[float]:
    """Кинематографичный ионный бластер: полосно-ограниченные гармоники, резонансный свип и суб-удар.

    Гармоники считаются аддитивно (без алиасинга), поэтому звук не похож на 8-битную пищалку.
    """
    rng = random.Random(11)
    n = int(duration * SR)
    out = []
    phase = 0.0
    sub_phase = 0.0
    filt = _BiquadLP(3000.0, 2.6, SR)
    # Веса гармоник с акцентом на низкие и средние (тёплое аналоговое ядро ионного заряда)
    weights = [(k, 1.0 / (k ** 1.45) * (1.35 if k in (2, 3) else 1.0)) for k in range(1, 9)]

    for i in range(n):
        t = i / SR
        # Двухстадийное падение тона ионного разряда
        freq = 95.0 + 1150.0 * math.exp(-t * 32.0) + 180.0 * math.exp(-t * 7.5)
        phase += math.tau * freq / SR

        harmonic_core = sum(w * math.sin(k * phase) for k, w in weights)
        # Металлический ионный призвук на самом старте
        ion_edge = math.sin(phase * 1.5) * math.sin(phase * 2.03) * math.exp(-t * 22.0) * 0.45

        # Резонансный свип фильтра по шуму — «воздух» и хлопок энергетического импульса
        f_cut = 300.0 + 3800.0 * math.exp(-t * 26.0)
        if i % 32 == 0:
            filt.set_params(f_cut, 2.8, SR)
        whoosh = filt.process(rng.uniform(-1.0, 1.0)) * math.exp(-t * 14.0) * 1.6

        # Плотный суб-удар
        sub_f = 46.0 + 105.0 * math.exp(-t * 42.0)
        sub_phase += math.tau * sub_f / SR
        sub = math.sin(sub_phase) * math.exp(-t * 13.0) * 1.15

        attack = min(1.0, t / 0.0025)
        env = attack * math.exp(-t * 10.5)
        tail_fade = min(1.0, (duration - t) / 0.03)
        # Мягкая ламповая теплота без цифрового перегруза
        sample = (harmonic_core * 0.55 + ion_edge + whoosh * 0.8 + sub) * env * tail_fade
        out.append(math.tanh(sample * 1.25))
    return out


def _synth_explosion(duration: float = 0.85) -> list[float]:
    """Многослойный взрыв с частотно-независимыми фильтрами (работает на любой частоте SR)."""
    rng = random.Random(42)
    n = int(duration * SR)
    out = []
    brown = 0.0
    lp1 = lp2 = 0.0
    mid_lp = mid_hp = 0.0
    prev_mid = 0.0
    sub_phase = 0.0

    for i in range(n):
        t = i / SR
        white = rng.uniform(-1.0, 1.0)

        freq = 28.0 + 68.0 * math.exp(-t * 9.0)
        sub_phase += math.tau * freq / SR
        sub = math.sin(sub_phase) * math.exp(-t * 3.4)

        brown = 0.985 * brown + white * 0.055
        fc_lp = 55.0 + 950.0 * math.exp(-t * 3.2)
        alpha_lp = 1.0 - math.exp(-math.tau * fc_lp / SR)
        lp1 += alpha_lp * (brown - lp1)
        lp2 += alpha_lp * (lp1 - lp2)

        fc_mid = 320.0 + 1400.0 * math.exp(-t * 6.0)
        a_mid = 1.0 - math.exp(-math.tau * fc_mid / SR)
        mid_lp += a_mid * (white - mid_lp)
        # Разностный фильтр для верхней границы полосы
        fc_high = 90.0
        a_hp = math.exp(-math.tau * fc_high / SR)
        mid_hp = a_hp * (mid_hp + mid_lp - prev_mid)
        prev_mid = mid_lp
        mid_body = (mid_lp - mid_hp * 0.5) * math.exp(-t * 10.5)

        attack = min(1.0, t / 0.005)
        tail_fade = min(1.0, (duration - t) / 0.08) ** 2
        sample = sub * 1.15 + lp2 * 2.4 * math.exp(-t * 2.2) + mid_body * 0.5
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


def _synth_rocket_launch(duration: float = 0.55) -> list[float]:
    """Запуск ракеты: плотный низкий удар зажигания и глубокая ревущая струя (фильтрованный шум)."""
    rng = random.Random(31)
    n = int(duration * SR)
    out = []
    filt = _BiquadLP(400.0, 2.2, SR)
    sub_phase = 0.0
    for i in range(n):
        t = i / SR
        # Струя реактивной тяги: частота среза сначала растёт, потом оседает
        f_cut = 350.0 + 1300.0 * math.exp(-t * 5.0) * min(1.0, t / 0.06)
        if i % 32 == 0:
            filt.set_params(f_cut, 2.4, SR)
        jet = filt.process(rng.uniform(-1.0, 1.0))

        env = min(1.0, t / 0.018) * math.exp(-t * 4.2)
        tail_fade = min(1.0, (duration - t) / 0.08) ** 2

        # Плотный удар старта двигателя
        sub_f = 45.0 + 70.0 * math.exp(-t * 30.0)
        sub_phase += math.tau * sub_f / SR
        thump = math.sin(sub_phase) * math.exp(-t * 18.0) * 0.9

        out.append((jet * 2.8 * env + thump) * tail_fade)
    return out


def _build_mg_base_from_cannon(cannon_wav: Path) -> list[float]:
    """Из реального выстрела пушки делает сухой короткий треск пулемёта (убираем длинный суб-бум)."""
    mono = _read_wav_mono(cannon_wav)
    sr = SR
    out = []
    prev_in = 0.0
    prev_out = 0.0
    # ВЧ-полосовая очистка от низкого саб-бума пушки, оставляем резкий хлопок ствола
    rc_alpha = math.exp(-math.tau * 240.0 / sr)
    take_len = int(len(mono) * 0.42)
    for i in range(take_len):
        idx = i * 1.22
        pos = int(idx)
        if pos + 1 >= len(mono):
            break
        x = mono[pos] * (1 - (idx - pos)) + mono[pos + 1] * (idx - pos)
        hp = rc_alpha * (prev_out + x - prev_in)
        prev_in, prev_out = x, hp
        t = i / sr
        env = math.exp(-t * 34.0)
        out.append(hp * env)
    dur = len(out) / sr
    tail_n = int(0.02 * sr)
    for j in range(min(tail_n, len(out))):
        out[-1 - j] *= 0.5 - 0.5 * math.cos(math.pi * j / tail_n)
    return out


_ASSET_VERSION = "5"


def ensure_audio_assets() -> Path:
    """Обновляет синтезированные WAV при смене версии (реальные сэмплы лазеров не трогает)."""
    audio_dir = _project_audio_dir()
    version_file = audio_dir / ".version"
    need_regen = not version_file.exists() or version_file.read_text(encoding="utf-8") != _ASSET_VERSION

    files = {
        "ambient_menu.wav": (lambda: _synth_ambient(), 0.34),
        "explosion.wav": (lambda: _synth_explosion(), 0.78),
        "buff.wav": (lambda: _synth_buff(), 0.62),
        "ui_click.wav": (lambda: _synth_ui_click(), 0.38),
        "rocket_launch.wav": (lambda: _synth_rocket_launch(), 0.7),
    }
    for name, (synth, peak) in files.items():
        target = audio_dir / name
        if need_regen or not target.exists():
            _write_wav(target, synth(), peak)

    mg_path = audio_dir / "machinegun_base.wav"
    cannon0 = audio_dir / "shoot_cannon_0.wav"
    if (need_regen or not mg_path.exists()) and cannon0.exists():
        _write_wav(mg_path, _build_mg_base_from_cannon(cannon0), 0.85)

    version_file.write_text(_ASSET_VERSION, encoding="utf-8")
    return audio_dir


# Пресеты темпа: (минимальная задержка выстрела мс, скорость/тон, длительность с)
# Длительность каждого пресета чуть меньше интервала между выстрелами -> звук ложится ровно в темп
_SHOOT_TEMPO_TIERS = [
    (330, 0.88, 0.33),
    (230, 1.00, 0.24),
    (145, 1.18, 0.15),
    (90, 1.40, 0.095),
    (52, 1.65, 0.06),
    (0, 1.92, 0.036),
]


def _resample_segment(samples: list[float], out_count: int) -> list[float]:
    """Линейная интерполяция: меняет и высоту тона, и длительность звука."""
    src_n = len(samples)
    if src_n < 2 or out_count <= 0:
        return [0.0] * max(0, out_count)
    ratio = (src_n - 1) / max(1, out_count - 1)
    out = []
    for i in range(out_count):
        pos = i * ratio
        j = int(pos)
        if j + 1 >= src_n:
            out.append(samples[-1])
        else:
            f = pos - j
            out.append(samples[j] * (1 - f) + samples[j + 1] * f)
    return out


def _read_wav_mono(path: Path) -> list[float]:
    with wave.open(str(path), "rb") as wf:
        n_ch = wf.getnchannels()
        pcm = array("h", wf.readframes(wf.getnframes()))
    if n_ch == 1:
        return [v / 32768.0 for v in pcm]
    frames = len(pcm) // n_ch
    return [sum(pcm[i * n_ch : (i + 1) * n_ch]) / (32768.0 * n_ch) for i in range(frames)]


_MG_TEMPO_TIERS = [
    (65, 1.0, 0.072),
    (45, 1.1, 0.048),
    (30, 1.2, 0.032),
    (0, 1.35, 0.022),
]


def _build_tempo_variants(
    bases: list[list[float]], tiers: list[tuple[int, float, float]] | None = None
) -> list[list[pygame.mixer.Sound]]:
    """Для каждого исходного сэмпла строит скоростные версии под разный темп стрельбы.

    Длительность каждого варианта подобрана чуть меньше соответствующего интервала
    между выстрелами, поэтому при стаках скорострельности выстрелы не превращаются в кашу.
    """
    init = pygame.mixer.get_init()
    channels = init[2] if init else 2
    tiers_out: list[list[pygame.mixer.Sound]] = []
    tiers = tiers or _SHOOT_TEMPO_TIERS

    for _, rate, dur_s in tiers:
        tier_sounds: list[pygame.mixer.Sound] = []
        for base in bases:
            natural_n = int(len(base) / rate)
            stretched = _resample_segment(base, natural_n)
            out_n = max(16, int(dur_s * SR))
            clip = list(stretched[:out_n])
            if len(clip) < out_n:
                clip.extend([0.0] * (out_n - len(clip)))

            # Плавный косинусный спад в последних 20% — без щелчков
            fade_n = max(8, int(out_n * 0.2))
            for j in range(fade_n):
                t = j / fade_n
                clip[out_n - 1 - j] *= 0.5 + 0.5 * math.cos(math.pi * t)
            # Мягкая микроатака 1.5 мс
            attack_n = max(2, int(0.0015 * SR))
            for j in range(min(attack_n, out_n)):
                clip[j] *= j / attack_n

            peak = max((abs(v) for v in clip), default=1.0) or 1.0
            pcm = array(
                "h", (int(max(-32767, min(32767, round(v / peak * 0.85 * 32767)))) for v in clip)
            )
            raw = pcm.tobytes()
            if channels == 2:
                st = array("h", [0] * (len(pcm) * 2))
                st[0::2] = pcm
                st[1::2] = pcm
                raw = st.tobytes()
            tier_sounds.append(pygame.mixer.Sound(buffer=raw))
        tiers_out.append(tier_sounds)
    return tiers_out


class SoundManager:
    """Управляет музыкой меню и звуковыми эффектами с раздельной громкостью."""

    def __init__(self) -> None:
        self.available = False
        self.sfx_volume = 0.7
        self.music_volume = 0.5
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._shoot_tiers: list[list[pygame.mixer.Sound]] = []
        self._shoot_rot: list[int] = [0] * len(_SHOOT_TEMPO_TIERS)
        self._mg_tiers: list[list[pygame.mixer.Sound]] = []
        self._mg_rot: list[int] = [0] * len(_MG_TEMPO_TIERS)
        self._music_loaded = False

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, 2, 512)
            pygame.mixer.set_num_channels(24)
            audio_dir = ensure_audio_assets()
            for key, filename in (
                ("explosion", "explosion.wav"),
                ("buff", "buff.wav"),
                ("ui_click", "ui_click.wav"),
                ("rocket", "rocket_launch.wav"),
            ):
                self._sounds[key] = pygame.mixer.Sound(str(audio_dir / filename))

            mg_base_path = audio_dir / "machinegun_base.wav"
            if mg_base_path.exists():
                self._mg_tiers = _build_tempo_variants([_read_wav_mono(mg_base_path)], _MG_TEMPO_TIERS)

            # Базовые выстрелы тяжёлой пушки: реальная запись с пониженным тоном + низкий суб-удар
            bases: list[list[float]] = []
            for i in range(3):
                p = audio_dir / f"shoot_cannon_{i}.wav"
                if p.exists():
                    bases.append(_read_wav_mono(p))
            if not bases:
                bases = [_synth_shoot()]
            self._shoot_tiers = _build_tempo_variants(bases)

            self._music_path = str(audio_dir / "ambient_menu.wav")
            self.available = True
        except (pygame.error, OSError):
            self.available = False

        self.set_sfx_volume(self.sfx_volume)
        self.set_music_volume(self.music_volume)

    def set_sfx_volume(self, volume: float) -> None:
        self.sfx_volume = max(0.0, min(1.0, volume))
        factors = {"explosion": 0.85, "buff": 0.85, "ui_click": 0.75, "rocket": 0.72}
        for key, snd in self._sounds.items():
            snd.set_volume(self.sfx_volume * factors.get(key, 1.0))
        for tier in self._shoot_tiers:
            for snd in tier:
                snd.set_volume(self.sfx_volume * 0.85)
        for tier in self._mg_tiers:
            for snd in tier:
                snd.set_volume(self.sfx_volume * 0.8)

    def set_music_volume(self, volume: float) -> None:
        self.music_volume = max(0.0, min(1.0, volume))
        if self.available:
            try:
                pygame.mixer.music.set_volume(self.music_volume)
            except pygame.error:
                pass

    def play_shoot(self, shoot_delay: int = 400) -> None:
        """Звук выстрела тяжёлой пушки, подстроенный под текущий темп стрельбы."""
        if not (self.available and self.sfx_volume > 0) or not self._shoot_tiers:
            return
        tier_idx = len(self._shoot_tiers) - 1
        for i, (min_delay, _, _) in enumerate(_SHOOT_TEMPO_TIERS):
            if shoot_delay >= min_delay:
                tier_idx = i
                break
        tier = self._shoot_tiers[tier_idx]
        rot = self._shoot_rot[tier_idx]
        self._shoot_rot[tier_idx] = (rot + 1) % len(tier)
        tier[rot].play()

    def play_machinegun(self, shoot_delay: int = 85) -> None:
        """Сухой скоростной треск пулемёта под его текущий темп."""
        if not (self.available and self.sfx_volume > 0) or not self._mg_tiers:
            return
        tier_idx = len(self._mg_tiers) - 1
        for i, (min_delay, _, _) in enumerate(_MG_TEMPO_TIERS):
            if shoot_delay >= min_delay:
                tier_idx = i
                break
        tier = self._mg_tiers[tier_idx]
        rot = self._mg_rot[tier_idx]
        self._mg_rot[tier_idx] = (rot + 1) % len(tier)
        tier[rot].play()

    def play_rocket(self) -> None:
        if self.available and self.sfx_volume > 0:
            self._sounds["rocket"].play()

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
