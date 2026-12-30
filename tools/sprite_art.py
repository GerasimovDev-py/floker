"""Художественная генерация спрайтов и кадров спрайтовых анимаций (используется генератором PNG)."""

from __future__ import annotations

import math
import random

import pygame


def radial_glow_alpha(
    radius: int,
    color: tuple[int, int, int],
    max_alpha: int = 90,
    power: float = 2.0,
    steps: int = 36,
) -> pygame.Surface:
    """RGBA-ореол с настоящей прозрачностью: кольца рисуются от внешнего к внутреннему."""
    size = radius * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    for i in range(steps, 0, -1):
        ratio = i / steps
        # Яркость падает к краям: в центре максимальна
        alpha = round(max_alpha * ((1 - ratio) ** power))
        if alpha <= 0:
            continue
        pygame.draw.circle(surf, (*color, alpha), (radius, radius), max(1, round(radius * ratio)))
    # Центральная мягкая точка с полной max_alpha
    if max_alpha > 0:
        pygame.draw.circle(surf, (*color, max_alpha), (radius, radius), max(1, round(radius / steps)))
    return surf


def make_sheet(frames: list[pygame.Surface]) -> pygame.Surface:
    """Склеивает кадры в горизонтальный спрайт-лист (RGBA или RGB в зависимости от кадров)."""
    w = sum(f.get_width() for f in frames)
    h = max(f.get_height() for f in frames)
    has_alpha = bool(frames[0].get_flags() & pygame.SRCALPHA)
    sheet = pygame.Surface((w, h), pygame.SRCALPHA if has_alpha else 0)
    if not has_alpha:
        sheet.fill((0, 0, 0))
    x = 0
    for f in frames:
        sheet.blit(f, (x, 0))
        x += f.get_width()
    return sheet


def _teardrop(
    surf: pygame.Surface,
    color: tuple[int, ...],
    cx: float,
    top_y: float,
    width: float,
    length: float,
    bend: float,
    ss: int,
) -> None:
    """Гибкое язычковое пламя, направленное вниз от сопла (top_y)."""
    left_pts = []
    right_pts = []
    steps = 10
    for i in range(steps + 1):
        t = i / steps
        w = (width / 2.0) * ((1 - t ** 1.35) ** 0.8)
        x = cx + bend * (t ** 1.9)
        y = top_y + length * t
        left_pts.append((round((x - w) * ss), round(y * ss)))
        right_pts.append((round((x + w) * ss), round(y * ss)))
    pygame.draw.polygon(surf, color, left_pts + right_pts[::-1])
    # Скруглённое основание пламени у сопла
    pygame.draw.circle(
        surf, color,
        (round(cx * ss), round((top_y + width * 0.25) * ss)),
        max(1, round(width * 0.46 * ss)),
    )


def make_flame_sheet(
    frame_w: int,
    frame_h: int,
    pivot: tuple[int, int],
    count: int,
    nozzle_w: float,
    base_len: float,
    palette: tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]],
    glow_color: tuple[int, int, int],
    seed: int = 7,
) -> pygame.Surface:
    """Спрайт-лист пламени двигателя: сопло в pivot, языки пламени направлены вниз."""
    rng = random.Random(seed)
    ss = 3
    flickers = [rng.uniform(0.82, 1.12) for _ in range(count)]
    # Делаем петлю бесшовной
    flickers[-1] = flickers[0] * 0.94 + flickers[1] * 0.06
    frames = []
    for i in range(count):
        big = pygame.Surface((frame_w * ss, frame_h * ss), pygame.SRCALPHA)
        f = flickers[i]
        bend = math.sin(i * math.tau / count * 2.0) * nozzle_w * 0.35
        px, py = pivot

        # Мягкое свечение вокруг сопла
        glow_r = max(4, round(nozzle_w * 1.15))
        glow = radial_glow_alpha(glow_r, glow_color, max_alpha=70, power=1.8)
        big.blit(glow, (round(px * ss) - glow.get_width() // 2, round(py * ss) - glow.get_height() // 2))

        length = base_len * f
        outer, mid, core = palette
        _teardrop(big, (*outer, 215), px, py - 1, nozzle_w, length, bend, ss)
        _teardrop(big, (*mid, 240), px, py - 0.5, nozzle_w * 0.68, length * 0.78, bend * 0.7, ss)
        _teardrop(big, (*core, 255), px, py, nozzle_w * 0.36, length * 0.48, bend * 0.4, ss)

        frames.append(pygame.transform.smoothscale(big, (frame_w, frame_h)))
    return make_sheet(frames)


def _interp_col(c1, c2, t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))


def _ramp_color(stops: list[tuple[int, int, int]], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    seg = min(len(stops) - 2, int(t * (len(stops) - 1)))
    local_t = t * (len(stops) - 1) - seg
    return _interp_col(stops[seg], stops[seg + 1], local_t)


def make_explosion_sheet(
    kind: str,
    count: int = 16,
    size: int = 128,
    seed: int = 42,
) -> pygame.Surface:
    """Многослойный кадровый взрыв: вспышка, расширяющиеся клубы огня, дым, искры/обломки."""
    rng = random.Random(seed)
    ss = 2
    big_size = size * ss
    center = big_size / 2.0
    max_r = size * 0.40 * ss

    lobes = []
    for i in range(14):
        a = math.tau * i / 14 + rng.uniform(-0.2, 0.2)
        dist_f = rng.uniform(0.45, 0.92)
        r_f = rng.uniform(0.42, 0.68)
        lobes.append((a, dist_f, r_f, rng.uniform(0, 6.28)))
    for _ in range(7):
        lobes.append((rng.uniform(0, math.tau), rng.uniform(0.0, 0.32), rng.uniform(0.55, 0.85), rng.uniform(0, 6.28)))

    sparks = []
    for _ in range(22):
        sparks.append((rng.uniform(0, math.tau), rng.uniform(0.7, 1.25), rng.uniform(1.1, 2.4), rng.uniform(0.0, 0.35)))

    smoke_lobes = []
    for _ in range(12):
        smoke_lobes.append((rng.uniform(0, math.tau), rng.uniform(0.35, 1.05), rng.uniform(0.45, 0.78)))

    if kind == "purple":
        stops = [(255, 238, 255), (228, 130, 255), (165, 50, 245), (95, 22, 165)]
        glow_rgb = (150, 45, 240)
        smoke_base = (62, 35, 92)
    elif kind == "asteroid":
        stops = [(255, 250, 215), (255, 205, 80), (240, 110, 30), (115, 65, 40)]
        glow_rgb = (255, 150, 45)
        smoke_base = (108, 100, 92)
    else:
        stops = [(255, 252, 220), (255, 198, 60), (250, 95, 25), (120, 36, 20)]
        glow_rgb = (255, 125, 35)
        smoke_base = (62, 56, 56)

    frames = []
    for i in range(count):
        t = i / (count - 1)
        s = pygame.Surface((big_size, big_size), pygame.SRCALPHA)

        # Общее свечение взрыва (плотное в начале, затухает)
        glow_r = max(8, round(max_r * (0.65 + 0.5 * (1 - (1 - t) ** 2))))
        glow_a = round(120 * max(0.0, 1.0 - t * 1.35))
        if glow_a > 2:
            g = radial_glow_alpha(glow_r // ss + 4, glow_rgb, max_alpha=glow_a, power=1.7)
            s.blit(g, (round(center - g.get_width() / 2), round(center - g.get_height() / 2)))

        # Дымовые клубы рисуются на отдельном слое и накладываются с настоящим alpha-блендингом
        smoke_vis = max(0.0, (t - 0.18) / 0.82)
        if smoke_vis > 0:
            s_alpha = round(195 * smoke_vis * (1 - max(0.0, (t - 0.62) / 0.38)))
            s_alpha = max(0, min(255, s_alpha))
            if s_alpha > 0:
                smoke_layer = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
                exp_s = 1 - (1 - t) ** 2.0
                for a, df, rf in smoke_lobes:
                    dist = max_r * exp_s * df * 1.05
                    lx, ly = center + math.cos(a) * dist, center + math.sin(a) * dist
                    lr = max(2, round(max_r * rf * (0.35 + 0.95 * exp_s)))
                    c = _interp_col(smoke_base, (38, 36, 40), t)
                    hi = _interp_col(c, (175, 160, 145), 0.28 * (1 - t))
                    pygame.draw.circle(smoke_layer, (*c, 255), (round(lx), round(ly)), lr)
                    pygame.draw.circle(smoke_layer, (*hi, 255), (round(lx - lr * 0.22), round(ly - lr * 0.22)), max(1, round(lr * 0.6)))
                smoke_layer.set_alpha(s_alpha)
                s.blit(smoke_layer, (0, 0))

        # Объёмные огненные шары на своём слое (концентрические градиенты + затухание всего слоя)
        exp = 1 - (1 - min(1.0, t * 1.5)) ** 2.2
        fire_fade = max(0.0, 1.0 - max(0.0, (t - 0.36) / 0.52))
        if fire_fade > 0:
            fire_alpha = min(255, round(255 * min(1.0, fire_fade * 1.6)))
            fire_layer = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
            col_shift = min(1.0, t * 1.35)
            for a, df, rf, ph in lobes:
                dist = max_r * exp * df
                lx = center + math.cos(a + math.sin(t * 3 + ph) * 0.05) * dist
                ly = center + math.sin(a + math.cos(t * 3 + ph) * 0.05) * dist
                pulse = 0.92 + 0.12 * math.sin(t * 12 + ph)
                lr = max(3, round(max_r * rf * (0.24 + 0.85 * exp) * pulse * (1 - 0.32 * t)))
                outer_c = _ramp_color(stops, col_shift + 0.14 + rf * 0.1)
                mid_c = _ramp_color(stops, col_shift + rf * 0.08)
                inner_c = _interp_col(mid_c, stops[0], 0.55 * (1 - t))
                pygame.draw.circle(fire_layer, (*outer_c, 255), (round(lx), round(ly)), lr)
                pygame.draw.circle(fire_layer, (*mid_c, 255), (round(lx - lr * 0.06), round(ly - lr * 0.08)), max(1, round(lr * 0.74)))
                pygame.draw.circle(fire_layer, (*inner_c, 255), (round(lx - lr * 0.1), round(ly - lr * 0.12)), max(1, round(lr * 0.44)))
            fire_layer.set_alpha(fire_alpha)
            s.blit(fire_layer, (0, 0))

        # Яркая центральная вспышка первых кадров (отдельным слоем поверх огня)
        if t < 0.34:
            fl = 1.0 - t / 0.34
            flash_layer = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
            cr = max(2, round(max_r * (0.28 + 0.42 * fl)))
            pygame.draw.circle(flash_layer, (255, 228, 150, 255), (round(center), round(center)), cr)
            pygame.draw.circle(flash_layer, (255, 252, 235, 255), (round(center), round(center)), max(1, round(cr * 0.6)))
            flash_layer.set_alpha(round(240 * fl))
            s.blit(flash_layer, (0, 0))

        # Вылетающие искры / осколки камня
        for a, spd, sr, delay in sparks:
            st = max(0.0, t - delay) / max(0.05, 1.0 - delay)
            if st <= 0 or st >= 1:
                continue
            sd = max_r * spd * (1 - (1 - st) ** 2.5)
            sx, sy = center + math.cos(a) * sd, center + math.sin(a) * sd
            sa = round(255 * (1 - st))
            if kind == "asteroid" and int(spd * 100) % 2 == 0:
                # Кусочек породы
                rr = sr * ss * 1.6
                pts = [
                    (round(sx + math.cos(a + k * 2.1) * rr), round(sy + math.sin(a + k * 2.1) * rr))
                    for k in range(4)
                ]
                pygame.draw.polygon(s, (110, 104, 98, sa), pts)
            else:
                tail_x = sx - math.cos(a) * sr * ss * 3.2
                tail_y = sy - math.sin(a) * sr * ss * 3.2
                scol = (255, 220, 140) if kind != "purple" else (235, 170, 255)
                pygame.draw.line(s, (*scol, sa), (round(tail_x), round(tail_y)), (round(sx), round(sy)), max(1, round(ss)))
                pygame.draw.circle(s, (255, 250, 225, sa), (round(sx), round(sy)), max(1, round(sr * ss * 0.7)))

        frames.append(pygame.transform.smoothscale(s, (size, size)))
    return make_sheet(frames)


def make_shockwave_sheet(
    color: tuple[int, int, int],
    count: int = 16,
    size: int = 192,
    max_r: int = 80,
) -> pygame.Surface:
    """Ударная волна-кольцо: расширение по квадратичному закону, тонкая кромка и мягкое свечение."""
    frames = []
    for i in range(count):
        t = i / (count - 1)
        r = 6 + (max_r - 6) * (1 - (1 - t) ** 2)
        fade = max(0.0, 1.0 - t) ** 1.15
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        # Концентрические мягкие границы кольца (от широкого тусклого к узкому яркому)
        ring_w = max(1.0, 6.0 * fade)
        layers = [
            (ring_w + 10, round(35 * fade)),
            (ring_w + 6, round(75 * fade)),
            (ring_w + 3, round(145 * fade)),
            (ring_w, round(220 * fade)),
            (max(1.0, ring_w * 0.5), round(255 * fade)),
        ]
        for lw, la in layers:
            pygame.draw.circle(s, (*color, la), (c, c), max(2, round(r)), width=max(1, round(lw)))
        frames.append(s)
    return make_sheet(frames)


def make_hit_spark_sheet(count: int = 8, size: int = 64) -> pygame.Surface:
    """Вспышка попадания с расходящимися лучами искр."""
    frames = []
    for i in range(count):
        t = i / (count - 1)
        fade = max(0.0, 1.0 - t)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size / 2.0
        g = radial_glow_alpha(22, (255, 150, 40), max_alpha=round(180 * fade), power=1.8)
        s.blit(g, (round(c - g.get_width() / 2), round(c - g.get_height() / 2)))
        rays = 9
        for k in range(rays):
            a = k * math.tau / rays + i * 0.12
            r0 = 3 + 10 * t
            r1 = 8 + 24 * (1 - (1 - t) ** 2)
            p0 = (round(c + math.cos(a) * r0), round(c + math.sin(a) * r0))
            p1 = (round(c + math.cos(a) * r1), round(c + math.sin(a) * r1))
            pygame.draw.line(s, (255, 175, 55, round(220 * fade)), p0, p1, max(1, round(3 * fade)))
            pygame.draw.line(s, (255, 240, 175, round(250 * fade)), p0, p1, max(1, round(1.4 * fade)))
        cr = max(1, round(11 * fade))
        pygame.draw.circle(s, (255, 150, 40, round(230 * fade)), (round(c), round(c)), cr)
        pygame.draw.circle(s, (255, 245, 210, round(255 * fade)), (round(c), round(c)), max(1, round(cr * 0.5)))
        frames.append(s)
    return make_sheet(frames)


def make_muzzle_sheet(
    kind: str,
    count: int,
    size: int,
    pivot: tuple[int, int],
    flash_len: float,
    palette: tuple[tuple[int, int, int], tuple[int, int, int]],
) -> pygame.Surface:
    """Звездообразная дульная вспышка, направленная вверх от точки среза ствола `pivot`."""
    ss = 3
    px, py = pivot
    outer_col, core_col = palette
    glow_rgb = palette[0]
    lengths = [1.0, 0.78, 1.12, 0.86, 0.95, 0.72, 1.06, 0.82][:count]
    frames = []

    for i in range(count):
        big = pygame.Surface((size * ss, size * ss), pygame.SRCALPHA)
        f = lengths[i % len(lengths)]
        # Мягкий ореол
        gr = round(flash_len * 1.15)
        glow = radial_glow_alpha(max(4, gr), glow_rgb, max_alpha=95, power=1.8)
        big.blit(glow, (round(px * ss) - glow.get_width() // 2, round(py * ss) - glow.get_height() // 2 - 4 * ss))

        def star(scale_f: float, color: tuple[int, ...], angle_off: float) -> None:
            pts = []
            # 7 лучей: центральный вверх и симметричные боковые
            angles = [-90, -62, -122, -38, -142, 15, -195]
            for idx, ang in enumerate(angles):
                a = math.radians(ang + angle_off + (i % 3 - 1) * 2.0)
                rel = 1.0 if idx == 0 else (0.66 if idx in (1, 2) else (0.42 if idx in (3, 4) else 0.22))
                r = flash_len * scale_f * f * rel
                pts.append((round((px + math.cos(a) * r) * ss), round((py + math.sin(a) * r) * ss)))
                # Переходная впадина до следующего луча
                next_ang = angles[(idx + 1) % len(angles)]
                mid_a = math.radians((ang + next_ang) / 2.0 + angle_off)
                valley_r = max(2.2, flash_len * 0.12 * scale_f)
                pts.append((round((px + math.cos(mid_a) * valley_r) * ss), round((py + math.sin(mid_a) * valley_r) * ss)))
            pygame.draw.polygon(big, color, pts)

        star(1.0, (*outer_col, 235), 0.0)
        star(0.58, (*core_col, 250), 0.0)
        # Горячее ядро у среза дула и блик
        pygame.draw.circle(big, (255, 250, 220, 255), (round(px * ss), round(py * ss)), max(2, round(3.6 * ss * f)))
        pygame.draw.line(
            big, (255, 255, 235, 240),
            (round(px * ss), round(py * ss)),
            (round(px * ss), round((py - flash_len * 0.7 * f) * ss)),
            max(ss, round(1.4 * ss)),
        )
        frames.append(pygame.transform.smoothscale(big, (size, size)))
    return make_sheet(frames)


def make_charge_sheet(count: int = 8, size: int = 64) -> pygame.Surface:
    """RGB-кадры накопления заряда орудий на чёрном фоне (аддитивный блендинг)."""
    frames = []
    for i in range(count):
        r_ratio = (i + 1) / count
        s = pygame.Surface((size, size))
        s.fill((0, 0, 0))
        c = size // 2
        rad = round(8 + 20 * r_ratio)
        steps = 24
        bright = 0.35 + 0.65 * r_ratio
        for k in range(steps, 0, -1):
            ratio = k / steps
            b = (1 - ratio) ** 2.0 * bright
            col = (min(255, round(255 * b)), min(255, round(45 * b)), min(255, round(95 * b)))
            pygame.draw.circle(s, col, (c, c), max(1, round(rad * ratio)))
        core_r = max(2, round(2.5 + 4.5 * r_ratio))
        pygame.draw.circle(s, (255, round(95 + 110 * r_ratio), round(120 + 100 * r_ratio)), (c, c), core_r)
        pygame.draw.circle(s, (255, 235, 240), (c, c), max(1, round(core_r * 0.45)))
        frames.append(s)
    return make_sheet(frames)


def make_puff_sheet(
    count: int,
    size: int,
    color: tuple[int, int, int],
    ring: bool = False,
) -> pygame.Surface:
    """Анимация вспышки маневрового двигателя / огонька: центр кадра."""
    frames = []
    for i in range(count):
        t = i / max(1, count - 1)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size / 2
        fade = 1.0 - t
        g = radial_glow_alpha(size // 2 - 1, color, max_alpha=round(140 * fade), power=1.6)
        s.blit(g, (0, 0))
        r = max(1, round((2.5 + 4.0 * t) * fade + 1.5))
        if ring:
            pygame.draw.circle(s, (*color, round(240 * fade)), (round(c), round(c)), r, width=2)
        else:
            pygame.draw.circle(s, (*color, round(230 * fade)), (round(c), round(c)), r)
            pygame.draw.circle(s, (230, 250, 255, round(240 * fade)), (round(c), round(c)), max(1, round(r * 0.5)))
        frames.append(s)
    return make_sheet(frames)


def make_damage_fire_sheet(count: int = 8, size: int = 32) -> pygame.Surface:
    """Небольшой огонёк на повреждённой броне фрегата (направлен вверх от pivot)."""
    ss = 3
    frames = []
    for i in range(count):
        big = pygame.Surface((size * ss, size * ss), pygame.SRCALPHA)
        f = 0.82 + 0.22 * math.sin(i * 2.3) + 0.08 * math.cos(i * 4.1)
        bend = math.sin(i * 1.7) * 2.0
        g = radial_glow_alpha(14, (255, 120, 30), max_alpha=85, power=1.8)
        big.blit(g, (round(16 * ss) - g.get_width() // 2, round(24 * ss) - g.get_height() // 2))
        _teardrop_up(big, (255, 115, 25, 230), 16, 25, 11, 16 * f, bend, ss)
        _teardrop_up(big, (255, 225, 120, 250), 16, 25, 6.5, 10 * f, bend * 0.6, ss)
        frames.append(pygame.transform.smoothscale(big, (size, size)))
    return make_sheet(frames)


def _teardrop_up(surf, color, cx, base_y, width, length, bend, ss) -> None:
    left_pts, right_pts = [], []
    steps = 8
    for i in range(steps + 1):
        t = i / steps
        w = (width / 2.0) * ((1 - t ** 1.3) ** 0.85)
        x = cx + bend * (t ** 1.6)
        y = base_y - length * t
        left_pts.append((round((x - w) * ss), round(y * ss)))
        right_pts.append((round((x + w) * ss), round(y * ss)))
    pygame.draw.polygon(surf, color, left_pts + right_pts[::-1])


def make_smoke_sheet(count: int = 8, size: int = 48) -> pygame.Surface:
    """Поднимающийся и рассеивающийся клуб дыма."""
    frames = []
    for i in range(count):
        t = i / (count - 1)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        rise = 10 * t
        cx = size / 2 + math.sin(i * 1.4) * 2.0
        cy = size / 2 + 4 - rise
        alpha = round(170 * (1 - t) ** 1.1)
        if alpha > 0:
            r = round(6 + 9 * t)
            pygame.draw.circle(s, (48, 44, 48, max(0, round(alpha * 0.65))), (round(cx), round(cy)), r + 3)
            pygame.draw.circle(s, (72, 66, 70, alpha), (round(cx), round(cy)), r)
            pygame.draw.circle(s, (98, 92, 96, round(alpha * 0.8)), (round(cx - r * 0.25), round(cy - r * 0.25)), max(1, round(r * 0.55)))
        frames.append(s)
    return make_sheet(frames)


def make_shield_spin_sheet(
    rx: int = 80, ry: int = 88, count: int = 16, pad: int = 16
) -> tuple[pygame.Surface, tuple[int, int]]:
    """Щит фрегата с вращающимися дугами эмиттеров — кадры поворачивают дуги на полный оборот."""
    fw, fh = rx * 2 + pad * 2, ry * 2 + pad * 2
    ss = 2
    lcx, lcy = fw * ss / 2, fh * ss / 2
    frames = []
    for i in range(count):
        t = i / count
        pulse = math.sin(t * math.tau * 2)  # пульс яркости зашит в кадры (два цикла за оборот)
        s = pygame.Surface((fw * ss, fh * ss), pygame.SRCALPHA)
        base_a = round(24 + 14 * pulse)
        rect = pygame.Rect(round(lcx - rx * ss), round(lcy - ry * ss), round(rx * 2 * ss), round(ry * 2 * ss))
        pygame.draw.ellipse(s, (55, 175, 255, base_a), rect)
        pygame.draw.ellipse(s, (55, 175, 255, 24), rect, width=5 * ss)
        pygame.draw.ellipse(s, (95, 220, 255, 115), rect, width=2 * ss)

        rot = t * math.tau
        for k in range(8):
            a0 = rot + k * math.tau / 8.0
            span = 0.27 + 0.06 * math.sin(k * 2.3)
            pts = []
            for j in range(9):
                a = a0 + j * (span / 8.0)
                pts.append((round(lcx + math.cos(a) * rx * ss), round(lcy + math.sin(a) * ry * ss)))
            pygame.draw.lines(s, (130, 230, 255, 95), False, pts, ss)
            for ex, ey in (pts[0], pts[-1]):
                pygame.draw.circle(s, (185, 248, 255, 170), (ex, ey), max(1, round(1.8 * ss)))

        frames.append(pygame.transform.smoothscale(s, (fw, fh)))
    return make_sheet(frames), (fw // 2, fh // 2)


def make_shield_hit_sheet(
    rx: int = 80, ry: int = 88, count: int = 8
) -> tuple[pygame.Surface, tuple[int, int]]:
    """Вспышка удара по энергощиту: рисуется у верхней точки эллипса и поворачивается к месту удара."""
    fw, fh = 240, 240
    ss = 2
    lcx, lcy = fw * ss / 2, fh * ss / 2
    frames = []
    for i in range(count):
        p = 1.0 - (i + 0.5) / count  # остаточная жизнь эффекта от 1 к 0
        s = pygame.Surface((fw * ss, fh * ss), pygame.SRCALPHA)

        # Дуга вспышки по верхнему краю эллипса (угол -pi/2)
        arc_pts = []
        for j in range(33):
            a = -math.pi / 2 - 0.5 + (j / 32.0) * 1.0
            arc_pts.append((round(lcx + math.cos(a) * rx * ss), round(lcy + math.sin(a) * ry * ss)))
        pygame.draw.lines(s, (110, 225, 255, round(110 * p)), False, arc_pts, round(8 * ss))
        pygame.draw.lines(s, (210, 252, 255, round(250 * p)), False, arc_pts, round(3 * ss))

        # Расходящиеся кольца в точке удара (верхняя точка эллипса)
        hx, hy = lcx, lcy - ry * ss
        for mult in (1.0, 0.55):
            rr = round(((1.0 - p) * 42.0 * mult + 5.0) * ss)
            pygame.draw.circle(s, (185, 248, 255, round(220 * p * mult)), (round(hx), round(hy)), max(3, rr), width=2 * ss)

        frames.append(pygame.transform.smoothscale(s, (fw, fh)))
    return make_sheet(frames), (fw // 2, fh // 2)


def make_shield_break_sheet(
    rx: int = 80, ry: int = 88, count: int = 12
) -> tuple[pygame.Surface, tuple[int, int]]:
    """Кадровое разрушение щита: расходящиеся трещины/осколки дуг с затуханием."""
    fw, fh = 300, 330
    ss = 2
    lcx, lcy = fw * ss / 2, fh * ss / 2
    rng = random.Random(99)
    shard_jit = [rng.uniform(-0.03, 0.03) for _ in range(20)]
    frames = []
    for i in range(count):
        p = i / (count - 1)
        spread = 1.0 + p * 0.55
        erx, ery = rx * spread, ry * spread
        alpha = round(235 * (1.0 - p) ** 1.1)
        s = pygame.Surface((fw * ss, fh * ss), pygame.SRCALPHA)
        for k in range(10):
            a0 = k * math.tau / 10.0 + p * 0.35
            pts = []
            for j in range(6):
                a = a0 + j * (0.30 / 5.0) + shard_jit[k] * p
                pts.append((round(lcx + math.cos(a) * erx * ss), round(lcy + math.sin(a) * ery * ss)))
            pygame.draw.lines(s, (135, 230, 255, alpha), False, pts, max(1, round(4 * (1 - p)) * ss))
            # Мелкие искры-осколки со свободного конца дуги
            for ox, oy in (pts[0], pts[-1]):
                pygame.draw.circle(s, (220, 252, 255, alpha), (ox, oy), max(1, round(2.0 * (1 - p) * ss)))
        frames.append(pygame.transform.smoothscale(s, (fw, fh)))
    return make_sheet(frames), (fw // 2, fh // 2)


def make_boss_field_sheet(count: int = 12, w: int = 280, h: int = 340) -> pygame.Surface:
    """Спрайт-анимация непробиваемого защитного поля линкора: сотовая сетка + пульсирующий ободок."""
    ss = 2
    bw, bh = w * ss, h * ss
    lcx, lcy = bw / 2, bh / 2
    rx, ry = (w // 2 - 14), (h // 2 - 14)
    frames = []
    for i in range(count):
        t = i / count
        pulse = 0.5 + 0.5 * math.sin(t * math.tau)
        s = pygame.Surface((bw, bh), pygame.SRCALPHA)
        rect = pygame.Rect(round(lcx - rx * ss), round(lcy - ry * ss), round(rx * 2 * ss), round(ry * 2 * ss))
        # Основа поля (светло-фиолетовый полупрозрачный щит)
        pygame.draw.ellipse(s, (165, 85, 255, round(20 + 12 * pulse)), rect)

        # Сотовая (hex) сетка правильной геометрии (pointy-top гексагоны без наложений), обрезанная по эллипсу
        hex_layer = pygame.Surface((bw, bh), pygame.SRCALPHA)
        r_hex = 16 * ss
        x_step = int(round(math.sqrt(3) * r_hex))
        y_step = int(round(1.5 * r_hex))
        row_idx = 0
        for yy in range(round(lcy - ry * ss) - y_step, round(lcy + ry * ss) + y_step, max(1, y_step)):
            x_off = (x_step // 2) if (row_idx % 2) else 0
            for xx in range(round(lcx - rx * ss) - x_step + x_off, round(lcx + rx * ss) + x_step, max(1, x_step)):
                pts = []
                for k in range(6):
                    a = math.radians(30 + 60 * k)
                    pts.append((round(xx + math.cos(a) * r_hex * 0.94), round(yy + math.sin(a) * r_hex * 0.94)))
                pygame.draw.polygon(hex_layer, (190, 115, 255, 16), pts)
                pygame.draw.polygon(hex_layer, (212, 152, 255, round(68 + 22 * pulse)), pts, width=2 * ss)
            row_idx += 1
        mask = pygame.Surface((bw, bh), pygame.SRCALPHA)
        pygame.draw.ellipse(mask, (255, 255, 255, 255), rect)
        hex_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        s.blit(hex_layer, (0, 0))

        # Яркий многослойный контур щита и бегущие вспышки эмиттеров
        pygame.draw.ellipse(s, (185, 115, 255, 135), rect, width=3 * ss)
        pygame.draw.ellipse(s, (240, 210, 255, round(150 + 60 * pulse)), rect, width=ss)
        rot = t * math.tau
        for k in range(6):
            a0 = rot + k * math.tau / 6.0
            pts = []
            for j in range(7):
                a = a0 + j * (0.26 / 6.0)
                pts.append((round(lcx + math.cos(a) * rx * ss), round(lcy + math.sin(a) * ry * ss)))
            pygame.draw.lines(s, (255, 225, 255, 235), False, pts, 3 * ss)

        frames.append(pygame.transform.smoothscale(s, (w, h)))
    return make_sheet(frames)


def make_player_shield_sheet(count: int = 8, size: int = 80) -> pygame.Surface:
    """Анимированный энергощит неуязвимости игрока."""
    ss = 2
    frames = []
    for i in range(count):
        phase = i / count
        big = pygame.Surface((size * ss, size * ss), pygame.SRCALPHA)
        c = size * ss / 2
        r = (32 + round(2 * math.sin(phase * math.tau))) * ss
        pygame.draw.circle(big, (55, 175, 255, 22), (round(c), round(c)), r)
        pygame.draw.circle(big, (90, 215, 255, 230), (round(c), round(c)), r, width=2 * ss)
        pygame.draw.circle(big, (45, 110, 180, 175), (round(c), round(c)), r - 4 * ss, width=ss)
        # 6 вращающихся энергетических сегментов внутри щита
        rot = phase * math.tau
        for k in range(6):
            a0 = rot + k * math.tau / 6.0
            pts = []
            for j in range(5):
                a = a0 + j * (0.36 / 4.0)
                pts.append((round(c + math.cos(a) * (r - 2 * ss)), round(c + math.sin(a) * (r - 2 * ss))))
            pygame.draw.lines(big, (160, 240, 255, 120), False, pts, max(1, round(1.2 * ss)))
        frames.append(pygame.transform.smoothscale(big, (size, size)))
    return make_sheet(frames)


def make_buff_pulse_sheet(count: int = 8, size: int = 96) -> pygame.Surface:
    """Пульсирующий золотой ореол баффа (RGB на чёрном фоне для BLEND_RGB_ADD)."""
    from floker.sprites import make_glow_texture

    base_glow = make_glow_texture(34, (255, 175, 35))
    frames = []
    for i in range(count):
        pulse = 1.0 + 0.14 * math.sin((i / count) * math.tau)
        glow_size = round(72 * pulse)
        g = pygame.transform.smoothscale(base_glow, (glow_size, glow_size))
        s = pygame.Surface((size, size))
        s.fill((0, 0, 0))
        s.blit(g, ((size - glow_size) // 2, (size - glow_size) // 2))
        frames.append(s)
    return make_sheet(frames)


def make_missile_marker_sheet(count: int = 8, size: int = 40) -> pygame.Surface:
    """Мигающий маркер точки удара ракеты по базе."""
    frames = []
    for i in range(count):
        blink = 0.55 + 0.45 * math.sin((i / count) * math.tau)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        pygame.draw.circle(s, (round(120 + 95 * blink), 35, 48, 245), (c, c), 15, width=2)
        pygame.draw.circle(s, (round(90 + 80 * blink), 28, 40, 245), (c, c), 5)
        for a in (0, math.pi / 2, math.pi, 3 * math.pi / 2):
            p0 = (round(c + math.cos(a) * 11), round(c + math.sin(a) * 11))
            p1 = (round(c + math.cos(a) * 19), round(c + math.sin(a) * 19))
            pygame.draw.line(s, (255, 75, 85, round(180 * blink)), p0, p1, 1)
        frames.append(s)
    return make_sheet(frames)


def make_missile_brackets_sheet(count: int = 8, size: int = 64) -> pygame.Surface:
    """Красные угловые скобки тревоги вокруг ракеты (пульс зашит в кадры)."""
    frames = []
    for i in range(count):
        pulse = 19 + round(2 * math.sin((i / count) * math.tau))
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        for sx in (-1, 1):
            for sy in (-1, 1):
                px, py = c + sx * pulse, c + sy * pulse
                pygame.draw.line(s, (255, 70, 80), (px - sx * 6, py), (px, py), 2)
                pygame.draw.line(s, (255, 70, 80), (px, py - sy * 6), (px, py), 2)
        frames.append(s)
    return make_sheet(frames)


def make_missile_bay_sheet(count: int = 6, size: int = 24) -> pygame.Surface:
    """Светящаяся ракетная шахта фрегата (поворачивается вместе с корпусом)."""
    frames = []
    for i in range(count):
        pulse = 0.7 + 0.3 * math.sin((i / count) * math.tau)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        g = radial_glow_alpha(11, (255, 150, 40), max_alpha=round(150 * pulse), power=1.7)
        s.blit(g, (0, 0))
        pygame.draw.rect(s, (round(235 * pulse), round(165 * pulse), 45, 250),
                         pygame.Rect(size // 2 - 5, size // 2 - 3, 10, 6), border_radius=2)
        if pulse > 0.85:
            pygame.draw.circle(s, (255, 225, 140, 235), (size // 2, size // 2), 2)
        frames.append(s)
    return make_sheet(frames)


def make_maneuver_puff_sheet(count: int = 4, size: int = 16) -> pygame.Surface:
    """Холодный голубой выхлоп бокового маневрового двигателя."""
    frames = []
    for i in range(count):
        t = i / (count - 1)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        fade = 1.0 - 0.75 * t
        g = radial_glow_alpha(size // 2, (90, 205, 255), max_alpha=round(180 * fade), power=1.6)
        s.blit(g, (0, 0))
        pygame.draw.circle(s, (120, 220, 255, round(255 * fade)), (size // 2, size // 2), max(1, round(2.5 - 1.2 * t)))
        frames.append(s)
    return make_sheet(frames)


def make_player_rocket_sprite() -> pygame.Surface:
    """Спрайт фиолетовой ракеты игрока носом вверх (24x38 на холсте 32x42)."""
    ss = 3
    w, h = 32, 42
    surf = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)

    def pts(seq):
        return [(round(x * ss), round(y * ss)) for x, y in seq]

    # Мягкое фиолетовое свечение вокруг корпуса
    glow = radial_glow_alpha(15, (185, 70, 255), max_alpha=55, power=1.8)
    surf.blit(glow, (16 * ss - glow.get_width() // 2, 21 * ss - glow.get_height() // 2))

    # Хвостовые стабилизаторы
    for fin in ([(11, 25), (5, 32), (11, 30)], [(21, 25), (27, 32), (21, 30)]):
        pygame.draw.polygon(surf, (152, 70, 225), pts(fin))
        pygame.draw.polygon(surf, (48, 22, 78), pts(fin), width=ss)

    # Корпус с бликом
    pygame.draw.rect(surf, (205, 190, 240), pygame.Rect(10 * ss, 11 * ss, 12 * ss, 20 * ss), border_radius=2 * ss)
    pygame.draw.rect(surf, (244, 238, 255), pygame.Rect(12 * ss, 12 * ss, 4 * ss, 18 * ss))
    pygame.draw.rect(surf, (70, 40, 105), pygame.Rect(10 * ss, 11 * ss, 12 * ss, 20 * ss), width=ss, border_radius=2 * ss)

    # Фиолетовая боевая часть
    pygame.draw.polygon(surf, (190, 82, 255), pts([(16, 4), (22, 13), (10, 13)]))
    pygame.draw.polygon(surf, (235, 180, 255), pts([(16, 5), (19, 11), (13.5, 11)]))
    pygame.draw.polygon(surf, (52, 24, 80), pts([(16, 4), (22, 13), (10, 13)]), width=ss)

    # Поясок и сопло
    pygame.draw.rect(surf, (135, 50, 215), (10 * ss, 24 * ss, 12 * ss, 3 * ss))
    pygame.draw.rect(surf, (45, 38, 60), (12 * ss, 31 * ss, 8 * ss, 3 * ss))

    return pygame.transform.smoothscale(surf, (w, h))


def make_particle_sprites() -> dict[str, pygame.Surface]:
    """Маленькие спрайты частиц вместо рисования кругов каждый кадр."""
    out: dict[str, pygame.Surface] = {}

    # Мягкий огненный шар (RGB-подобный, но с alpha для плавного затухания)
    fire = pygame.Surface((32, 32), pygame.SRCALPHA)
    g = radial_glow_alpha(15, (255, 120, 25), max_alpha=210, power=1.5)
    fire.blit(g, (1, 1))
    pygame.draw.circle(fire, (255, 185, 70, 230), (16, 16), 8)
    pygame.draw.circle(fire, (255, 240, 175, 245), (16, 16), 4)
    out["particle_fire.png"] = fire

    # Фиолетовая частица сплеша
    purple = pygame.Surface((32, 32), pygame.SRCALPHA)
    g = radial_glow_alpha(15, (140, 35, 220), max_alpha=200, power=1.5)
    purple.blit(g, (1, 1))
    pygame.draw.circle(purple, (205, 95, 255, 230), (16, 16), 7)
    pygame.draw.circle(purple, (245, 210, 255, 240), (16, 16), 3)
    out["particle_purple.png"] = purple

    # Искра
    spark = pygame.Surface((16, 16), pygame.SRCALPHA)
    g = radial_glow_alpha(7, (255, 160, 45), max_alpha=160, power=1.4)
    spark.blit(g, (1, 1))
    pygame.draw.circle(spark, (255, 235, 170, 250), (8, 8), 3)
    out["particle_spark.png"] = spark

    # Голубая энергетическая искра рывка
    cyan_spark = pygame.Surface((16, 16), pygame.SRCALPHA)
    g = radial_glow_alpha(7, (60, 200, 255), max_alpha=180, power=1.4)
    cyan_spark.blit(g, (1, 1))
    pygame.draw.circle(cyan_spark, (215, 250, 255, 250), (8, 8), 3)
    out["particle_spark_cyan.png"] = cyan_spark

    # Каменная крошка
    rock = pygame.Surface((16, 16), pygame.SRCALPHA)
    pygame.draw.polygon(rock, (145, 136, 128, 255), [(3, 5), (8, 2), (13, 6), (12, 12), (5, 14), (2, 10)])
    pygame.draw.polygon(rock, (95, 90, 86, 255), [(8, 2), (13, 6), (12, 12), (8, 9)])
    out["particle_rock.png"] = rock

    # Металлический обломок
    debris = pygame.Surface((16, 16), pygame.SRCALPHA)
    pygame.draw.polygon(debris, (125, 138, 160, 255), [(2, 4), (13, 3), (14, 7), (6, 13), (3, 11)])
    pygame.draw.line(debris, (195, 208, 225, 255), (4, 5), (11, 4), 1)
    out["particle_debris.png"] = debris

    # Клуб дыма для шлейфа ракеты фрегата
    smoke = pygame.Surface((32, 32), pygame.SRCALPHA)
    g = radial_glow_alpha(15, (105, 100, 105), max_alpha=185, power=1.3)
    smoke.blit(g, (1, 1))
    out["particle_smoke.png"] = smoke

    # Фиолетовый след ракеты игрока: внешний тёмный ореол и яркая сердцевина (как старые 2 круга)
    trail = pygame.Surface((24, 24), pygame.SRCALPHA)
    pygame.draw.circle(trail, (70, 15, 105, 235), (12, 12), 11)
    pygame.draw.circle(trail, (120, 40, 190, 245), (12, 12), 8)
    pygame.draw.circle(trail, (155, 55, 235, 255), (12, 12), 5)
    out["rocket_trail_puff.png"] = trail

    return out
