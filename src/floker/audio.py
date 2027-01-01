"""Процедурные звуки и музыка: синтез WAV и управление громкостью."""

import math
import random
import tempfile
import wave
from array import array
from pathlib import Path

import pygame

from .constants import BOSS_MISSILE_LOCK_MS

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
    from .paths import audio_cache_dir, is_frozen, resource_dir

    if is_frozen():
        # Установленная в Program Files игра не должна писать в папку программы — кэшируем звуки в профиле пользователя
        try:
            return audio_cache_dir()
        except OSError:
            pass
    root_dir = resource_dir() / "assets" / "audio"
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


def _synth_dash_boost(duration: float = 0.36) -> list[float]:
    """Свуп-рывок двигателя: резкий отклик форсажа с воздушным свистом и глубоким импульсом."""
    rng = random.Random(47)
    n = int(duration * SR)
    out = []
    filt = _BiquadLP(600.0, 2.8, SR)
    phase_sweep = 0.0
    phase_sub = 0.0
    for i in range(n):
        t = i / SR
        # Частота среза резко подскакивает в начале и плавно стекает вниз (эффект свиста мимо воздуха)
        f_cut = 480.0 + 3200.0 * math.exp(-t * 14.0) * min(1.0, t / 0.012)
        if i % 32 == 0:
            filt.set_params(f_cut, 3.0, SR)
        whoosh = filt.process(rng.uniform(-1.0, 1.0))

        # Тональный свист форсажа с падающим питчем
        sw_f = 160.0 + 720.0 * math.exp(-t * 16.0)
        phase_sweep += math.tau * sw_f / SR
        whistle = (math.sin(phase_sweep) + 0.25 * math.sin(2.0 * phase_sweep)) * math.exp(-t * 11.0) * 0.35

        # Глубокий удар тяги
        sub_f = 52.0 + 95.0 * math.exp(-t * 26.0)
        phase_sub += math.tau * sub_f / SR
        thump = math.sin(phase_sub) * math.exp(-t * 16.0) * 0.7

        attack = min(1.0, t / 0.008)
        tail = min(1.0, max(0.0, (duration - t) / 0.05)) ** 2
        env = attack * tail * math.exp(-t * 5.2)
        out.append(math.tanh((whoosh * 3.2 * env + whistle * env + thump * tail)))
    return out


def _synth_cannon_shot(duration: float = 0.28, seed: int = 7, pitch_mult: float = 1.0) -> list[float]:
    """Тяжёлая пушка: плотный низкий удар, тёплый энергетический разряд и короткий фильтрованный хлопок.

    Длительность задаётся напрямую в синтезаторе, поэтому огибающая никогда не обрезается
    на середине (раньше темп-варианты просто вырезали первые миллисекунды — отсюда треск).
    """
    rng = random.Random(seed)
    n = max(64, int(duration * SR))
    out = []
    phase_sub = 0.0
    phase_core = 0.0
    blast_lp = _BiquadLP(3000.0, 1.1, SR)
    click_lp = _BiquadLP(3600.0, 0.85, SR)

    for i in range(n):
        t = i / SR
        attack = min(1.0, t / 0.0022)
        tail = min(1.0, max(0.0, (duration - t) / min(0.035, duration * 0.3))) ** 2
        env = attack * tail

        # Суб-удар корпуса пушки: глубокий и округлый, без сверхнизкого гула
        sub_f = (46.0 + 128.0 * math.exp(-t * 38.0)) * pitch_mult
        phase_sub += math.tau * sub_f / SR
        punch = math.sin(phase_sub) * math.exp(-t * 13.5) * 0.95
        punch += math.sin(2.0 * phase_sub) * math.exp(-t * 27.0) * 0.2

        # Среднечастотное ядро разряда (плавный свип 640 -> 115 Гц, мягкие нечётные/чётные гармоники)
        core_f = (112.0 + 535.0 * math.exp(-t * 23.0)) * pitch_mult
        phase_core += math.tau * core_f / SR
        core = (math.sin(phase_core) + 0.28 * math.sin(2.0 * phase_core) + 0.1 * math.sin(3.0 * phase_core))
        core *= math.exp(-t * 15.5) * 0.38

        # Воздушный хлопок: шум с падающей частотой среза (не свистит и не шипит на ВЧ)
        if i % 32 == 0:
            blast_lp.set_params(250.0 + 2900.0 * math.exp(-t * 28.0), 1.05, SR)
        blast = blast_lp.process(rng.uniform(-1.0, 1.0)) * math.exp(-t * 21.0) * 1.35

        # Короткая механическая лязг-атака затвора в первые миллисекунды
        click = click_lp.process(rng.uniform(-1.0, 1.0)) * math.exp(-t * 210.0) * 0.5

        out.append(math.tanh((punch + core + blast + click) * env * 1.05))
    return out


def _synth_machinegun_shot(duration: float = 0.062, seed: int = 23, pitch_mult: float = 1.0) -> list[float]:
    """Пулемётный выстрел: плотный короткий удар ствола + мягкая механика затвора без резкого шипения."""
    rng = random.Random(seed)
    n = max(48, int(duration * SR))
    out = []
    phase = 0.0
    body_lp = _BiquadLP(1600.0, 1.25, SR)
    crack_lp = _BiquadLP(3900.0, 0.8, SR)
    tail_fade_s = min(0.016, duration * 0.25)

    for i in range(n):
        t = i / SR
        attack = min(1.0, t / 0.0009)
        tail = min(1.0, max(0.0, (duration - t) / tail_fade_s))
        env = attack * tail

        # Плотный средне-низкий «ток» вместо тонкого писка
        f_thump = (82.0 + 125.0 * math.exp(-t * 95.0)) * pitch_mult
        phase += math.tau * f_thump / SR
        thump = (math.sin(phase) + 0.24 * math.sin(2.0 * phase)) * math.exp(-t * 52.0) * 0.95

        # Корпус порохового/газового удара в тёплой полосе 300–1800 Гц
        if i % 24 == 0:
            body_lp.set_params(420.0 + 1500.0 * math.exp(-t * 75.0), 1.3, SR)
        body = body_lp.process(rng.uniform(-1.0, 1.0)) * math.exp(-t * 50.0) * 1.5

        # Короткий контролируемый щелчок выстрела, приглушённый фильтром (не режет уши)
        crack = crack_lp.process(rng.uniform(-1.0, 1.0)) * math.exp(-t * 240.0) * 0.42

        # Едва слышный металлический отклик затвора для механической характерности
        clack = (
            math.sin(math.tau * 1320.0 * pitch_mult * t) * math.exp(-t * 250.0) * 0.08
            + math.sin(math.tau * 2060.0 * pitch_mult * t) * math.exp(-t * 320.0) * 0.05
        )

        out.append(math.tanh((thump + body + crack + clack) * env * 1.1))
    return out


def _synth_enemy_shot(duration: float = 0.12, seed: int = 51) -> list[float]:
    """Чужеродный энергетический разряд вражеского истребителя: короткий резкий FM-импульс без высокого писка."""
    rng = random.Random(seed)
    n = int(duration * SR)
    lp = _BiquadLP(2600.0, 1.0, SR)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SR
        freq = 230.0 + 980.0 * math.exp(-t * 24.0)
        phase += math.tau * freq / SR
        carrier = math.sin(phase + 1.8 * math.sin(phase * 1.62)) + 0.25 * math.sin(2.0 * phase)
        snap = lp.process(rng.uniform(-1.0, 1.0)) * math.exp(-t * 95.0) * 0.55
        env = min(1.0, t / 0.0018) * math.exp(-t * 24.0)
        tail = min(1.0, max(0.0, (duration - t) / 0.018))
        out.append(math.tanh((carrier * 0.7 + snap) * env * tail * 1.1))
    return out


def _synth_gunshot(duration: float = 0.11, seed: int = 71, brightness: float = 1.0) -> list[float]:
    """Звук боевого огнестрельного выстрела: сухой резкий хлопок, пороховой удар и короткий гул корпуса (без писка бластера)."""
    rng = random.Random(seed)
    n = int(duration * SR)
    blast_lp = _BiquadLP(2200.0 * brightness, 1.15, SR)
    crack_lp = _BiquadLP(5600.0 * brightness, 0.8, SR)
    hp_prev_in = hp_prev_out = 0.0
    hp_alpha = math.exp(-math.tau * 520.0 / SR)
    out = []
    phase_sub = 0.0

    for i in range(n):
        t = i / SR
        attack = min(1.0, t / 0.00045)  # мгновенная, но без щелчка атака 0.45 мс
        tail = min(1.0, max(0.0, (duration - t) / 0.012)) ** 1.5
        env = attack * tail

        # Резкий выстрел «бах»: шумовой фронт с быстрым спадом и отсечением гула ниже 500 Гц
        raw_crack = crack_lp.process(rng.uniform(-1.0, 1.0))
        hp = hp_alpha * (hp_prev_out + raw_crack - hp_prev_in)
        hp_prev_in, hp_prev_out = raw_crack, hp
        crack = hp * math.exp(-t * 230.0) * 2.2

        # Пороховая волна/корпус выстрела: полоса падает 2400 -> 280 Гц за первые миллисекунды
        if i % 32 == 0:
            blast_lp.set_params(280.0 + 2100.0 * math.exp(-t * 65.0), 1.2, SR)
        blast = blast_lp.process(rng.uniform(-1.0, 1.0)) * math.exp(-t * 42.0) * 2.4

        # Низкий удар стрелкового ствола (очень короткий, не свип бластера)
        f = 62.0 + 95.0 * math.exp(-t * 85.0)
        phase_sub += math.tau * f / SR
        thump = math.sin(phase_sub) * math.exp(-t * 58.0) * 0.75

        out.append(math.tanh((crack + blast + thump) * env * 1.15))
    return out


def _synth_missile_lock(duration: float = 2.3) -> list[float]:
    """Звук наведения ракет на цель: ускоряющиеся радарные писки захвата, переходящие в сплошной тон захваченной цели."""
    n = int(duration * SR)
    beep_end = duration * 0.62

    # Расписание коротких импульсов захвата (интервал между ними ускоряется — как у радара РЛС)
    beeps: list[tuple[float, float, float]] = []
    t_b = 0.0
    interval = 0.28
    freq = 940.0
    while t_b < beep_end - 0.06:
        b_dur = min(interval * 0.52, beep_end - t_b)
        beeps.append((t_b, t_b + b_dur, freq))
        t_b += interval
        interval = max(0.068, interval * 0.83)
        freq = min(1380.0, freq * 1.05)

    out = []
    phase = 0.0
    for i in range(n):
        t = i / SR
        cur_freq = 0.0
        env = 0.0
        in_beep = False
        for s0, s1, f in beeps:
            if s0 <= t < s1:
                local = t - s0
                dur = s1 - s0
                cur_freq = f
                env = min(1.0, local / 0.004) * min(1.0, (dur - local) / 0.014)
                in_beep = True
                break
        if not in_beep and beep_end <= t < duration - 0.05:
            local = t - beep_end
            span = duration - beep_end - 0.05
            cur_freq = 1560.0 + 45.0 * math.sin(math.tau * 22.0 * t)
            env = min(1.0, local / 0.012) * min(1.0, (span - local) / 0.035)

        tail = min(1.0, max(0.0, (duration - t) / 0.05))
        phase += math.tau * cur_freq / SR
        sample = (math.sin(phase) + 0.22 * math.sin(2.0 * phase)) * env * tail
        out.append(math.tanh(sample * 0.9))
    return out


_ASSET_VERSION = "6"


def ensure_audio_assets() -> Path:
    """Обновляет синтезированные WAV при смене версии (в сборке копирует готовые WAV из пакета мгновенно)."""
    import shutil

    from .paths import resource_dir

    audio_dir = _project_audio_dir()
    bundled_dir = resource_dir() / "assets" / "audio"
    version_file = audio_dir / ".version"
    try:
        need_regen = not version_file.exists() or version_file.read_text(encoding="utf-8") != _ASSET_VERSION
    except OSError:
        need_regen = True
    bundled_version_ok = False
    try:
        bundled_version_ok = (bundled_dir / ".version").read_text(encoding="utf-8") == _ASSET_VERSION
    except OSError:
        bundled_version_ok = False

    files = {
        "ambient_menu.wav": (lambda: _synth_ambient(), 0.34),
        "explosion.wav": (lambda: _synth_explosion(), 0.78),
        "buff.wav": (lambda: _synth_buff(), 0.62),
        "ui_click.wav": (lambda: _synth_ui_click(), 0.38),
        "rocket_launch.wav": (lambda: _synth_rocket_launch(), 0.7),
        "dash_boost.wav": (lambda: _synth_dash_boost(), 0.8),
        "shoot_cannon_0.wav": (lambda: _synth_cannon_shot(0.28, seed=7, pitch_mult=1.0), 0.86),
        "shoot_cannon_1.wav": (lambda: _synth_cannon_shot(0.28, seed=19, pitch_mult=0.97), 0.86),
        "shoot_cannon_2.wav": (lambda: _synth_cannon_shot(0.28, seed=31, pitch_mult=1.03), 0.86),
        "machinegun_base.wav": (lambda: _synth_machinegun_shot(0.062, seed=23, pitch_mult=1.0), 0.85),
    }
    for name, (synth, peak) in files.items():
        target = audio_dir / name
        if not need_regen and target.exists():
            continue
        bundled_wav = bundled_dir / name
        copied = False
        if bundled_version_ok and bundled_wav.exists() and bundled_wav.resolve() != target.resolve():
            try:
                shutil.copy2(bundled_wav, target)
                copied = True
            except OSError:
                copied = False
        if not copied:
            _write_wav(target, synth(), peak)

    try:
        version_file.write_text(_ASSET_VERSION, encoding="utf-8")
    except OSError:
        pass
    return audio_dir


# Пресеты темпа тяжёлой пушки: (минимальная задержка выстрела мс, длительность звука с).
# Звук синтезируется сразу нужной длины с полной огибающей и без повышения тона в «писк».
_SHOOT_TEMPO_TIERS = [
    (330, 0.29),
    (230, 0.235),
    (145, 0.18),
    (90, 0.135),
    (52, 0.105),
    (0, 0.082),
]


_MG_TEMPO_TIERS = [
    (65, 0.060),
    (45, 0.046),
    (30, 0.034),
    (0, 0.025),
]


def _samples_to_sound(samples: list[float], peak: float = 0.85) -> pygame.mixer.Sound:
    """Конвертирует список float-сэмплов в моно/стерео Sound текущего микшера."""
    init = pygame.mixer.get_init()
    channels = init[2] if init else 2
    max_val = max((abs(v) for v in samples), default=1.0) or 1.0
    pcm = array(
        "h", (int(max(-32767, min(32767, round(v / max_val * peak * 32767)))) for v in samples)
    )
    raw = pcm.tobytes()
    if channels == 2:
        st = array("h", [0] * (len(pcm) * 2))
        st[0::2] = pcm
        st[1::2] = pcm
        raw = st.tobytes()
    return pygame.mixer.Sound(buffer=raw)


def _build_cannon_tiers() -> list[list[pygame.mixer.Sound]]:
    tiers_out: list[list[pygame.mixer.Sound]] = []
    for ti, (_, dur_s) in enumerate(_SHOOT_TEMPO_TIERS):
        variants = [
            _samples_to_sound(_synth_cannon_shot(dur_s, seed=100 + ti * 13 + vi * 29, pitch_mult=0.97 + vi * 0.03), 0.86)
            for vi in range(3)
        ]
        tiers_out.append(variants)
    return tiers_out


def _build_machinegun_tiers() -> list[list[pygame.mixer.Sound]]:
    tiers_out: list[list[pygame.mixer.Sound]] = []
    for ti, (_, dur_s) in enumerate(_MG_TEMPO_TIERS):
        variants = [
            _samples_to_sound(
                _synth_machinegun_shot(dur_s, seed=300 + ti * 17 + vi * 41, pitch_mult=0.95 + vi * 0.033), 0.82
            )
            for vi in range(4)
        ]
        tiers_out.append(variants)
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
        self._enemy_shot_sounds: list[pygame.mixer.Sound] = []
        self._enemy_shot_rot = 0
        self._missile_launch_snd: pygame.mixer.Sound | None = None
        self._gunshot_sounds: list[pygame.mixer.Sound] = []
        self._gunshot_rot = 0
        self._missile_lock_snd: pygame.mixer.Sound | None = None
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
                ("dash", "dash_boost.wav"),
            ):
                self._sounds[key] = pygame.mixer.Sound(str(audio_dir / filename))

            # Новые пулемёт и базовая пушка — собственный синтез для каждого темпа и 3–4 варианта тембра
            self._mg_tiers = _build_machinegun_tiers()
            self._shoot_tiers = _build_cannon_tiers()
            self._enemy_shot_sounds = [
                _samples_to_sound(_synth_enemy_shot(0.12, seed=51 + vi * 17), 0.8) for vi in range(3)
            ]

            self._gunshot_sounds = [
                _samples_to_sound(
                    _synth_gunshot(0.105, seed=71 + vi * 23, brightness=0.92 + vi * 0.04), 0.84
                )
                for vi in range(5)
            ]
            self._missile_launch_snd = pygame.mixer.Sound(str(audio_dir / "rocket_launch.wav"))
            self._missile_lock_snd = _samples_to_sound(
                _synth_missile_lock(BOSS_MISSILE_LOCK_MS / 1000.0), 0.85
            )
            self._music_path = str(audio_dir / "ambient_menu.wav")
            self.available = True
        except (pygame.error, OSError):
            self.available = False

        self.set_sfx_volume(self.sfx_volume)
        self.set_music_volume(self.music_volume)

    def set_sfx_volume(self, volume: float) -> None:
        self.sfx_volume = max(0.0, min(1.0, volume))
        factors = {"explosion": 0.8, "buff": 0.8, "ui_click": 0.7, "rocket": 0.62, "dash": 0.72}
        for key, snd in self._sounds.items():
            snd.set_volume(self.sfx_volume * factors.get(key, 1.0))
        for tier in self._shoot_tiers:
            for snd in tier:
                snd.set_volume(self.sfx_volume * 0.62)
        for tier in self._mg_tiers:
            for snd in tier:
                snd.set_volume(self.sfx_volume * 0.46)
        for snd in self._enemy_shot_sounds:
            snd.set_volume(self.sfx_volume * 0.34)
        if self._missile_launch_snd is not None:
            self._missile_launch_snd.set_volume(self.sfx_volume * 0.42)
        if self._missile_lock_snd is not None:
            self._missile_lock_snd.set_volume(self.sfx_volume * 0.85)
        for snd in self._gunshot_sounds:
            snd.set_volume(self.sfx_volume * 0.30)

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
        for i, (min_delay, _) in enumerate(_SHOOT_TEMPO_TIERS):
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
        for i, (min_delay, _) in enumerate(_MG_TEMPO_TIERS):
            if shoot_delay >= min_delay:
                tier_idx = i
                break
        tier = self._mg_tiers[tier_idx]
        rot = self._mg_rot[tier_idx]
        self._mg_rot[tier_idx] = (rot + 1) % len(tier)
        tier[rot].play()

    def play_enemy_shoot(self) -> None:
        """Выстрел вражеского истребителя (тихий, отличный по тембру от оружия игрока)."""
        if self.available and self.sfx_volume > 0 and self._enemy_shot_sounds:
            snd = self._enemy_shot_sounds[self._enemy_shot_rot]
            self._enemy_shot_rot = (self._enemy_shot_rot + 1) % len(self._enemy_shot_sounds)
            snd.play()

    def play_soldier_shoot(self) -> None:
        """Очередь/выстрел автомата оперативной группы — огнестрельный хлопок, а не бластер."""
        if self.available and self.sfx_volume > 0 and self._gunshot_sounds:
            snd = self._gunshot_sounds[self._gunshot_rot]
            self._gunshot_rot = (self._gunshot_rot + 1) % len(self._gunshot_sounds)
            snd.play()

    def play_missile_launch(self) -> None:
        """Свист уходящей по базе ракеты фрегата (тише ракетницы игрока)."""
        if self.available and self.sfx_volume > 0 and self._missile_launch_snd is not None:
            self._missile_launch_snd.play()

    def play_missile_lock(self) -> None:
        """Сигнал захвата цели и наведения ракет самонаведения на игрока."""
        if self.available and self.sfx_volume > 0 and self._missile_lock_snd is not None:
            self._missile_lock_snd.play()

    def play_rocket(self) -> None:
        if self.available and self.sfx_volume > 0:
            self._sounds["rocket"].play()

    def play_dash(self) -> None:
        if self.available and self.sfx_volume > 0 and "dash" in self._sounds:
            self._sounds["dash"].play()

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

    def shutdown(self) -> None:
        """Останавливает музыку и все звуковые каналы перед выходом (полную выгрузку микшера делает pygame.quit())."""
        try:
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
                pygame.mixer.stop()
        except pygame.error:
            pass
        self._music_loaded = False

    def pause_music(self) -> None:
        """Выключает меню-музыку при входе в бой.

        Используем `stop()` вместо `pygame.mixer.music.pause()`: в SDL_mixer вызов `Mix_PauseMusic`
        имеет редкую гонку с Python GIL (главный поток ждёт замок микшера, аудиопоток — GIL),
        из-за чего игра могла случайно зависнуть на кадре. Музыка остаётся загруженной (`_music_loaded`),
        а `start_menu_music()` при возврате в меню запускает её заново.
        """
        if self.available and self._music_loaded:
            try:
                pygame.mixer.music.stop()
            except pygame.error:
                pass
