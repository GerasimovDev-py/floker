"""Процедурный спрайт Космической станции для галактической карты и экрана ангара."""

from __future__ import annotations

import math

import pygame

_SS = 3
_W, _H = 240, 176


def _scale_pts(seq, factor: float) -> list[tuple[int, int]]:
    return [(round(x * factor), round(y * factor)) for x, y in seq]


def extract_station_from_reference(ref_path) -> pygame.Surface:
    """Извлекает реалистичный спрайт станции из референса `example/station.png`.

    Полигональная маска точно обходит мачту, командный модуль, левый кронштейн, верхний причальный
    луч и нижнее кольцо — исключая свечение планеты снизу слева, истребитель справа, мелкие корабли
    и тёмный фон внутри пролётов кольца. Края сглаживаются 2x суперсемплингом.
    """
    from pathlib import Path

    raw = pygame.image.load(str(Path(ref_path))).convert_alpha()
    rw, rh = raw.get_size()
    ss = 2
    W, H = rw * ss, rh * ss

    mask = pygame.Surface((W, H), pygame.SRCALPHA)

    # Мачта от горловины до нижних сопел (границы сняты сканированием по строкам референса)
    mast_poly = [
        (96, 116), (88, 146), (90, 180), (86, 198), (83, 210), (87, 226), (104, 232),
        (144, 300), (160, 330), (166, 360), (172, 390), (178, 420), (183, 450), (188, 480),
        (196, 510), (192, 530), (169, 537), (167, 551), (187, 559), (222, 560), (239, 555),
        (245, 540), (238, 512), (227, 468), (215, 415), (207, 365), (198, 326), (191, 285),
        (187, 240), (187, 198), (184, 170), (180, 116),
    ]
    # Командный модуль сверху с антенной
    top_poly = [
        (122, 45), (128, 58), (146, 57), (232, 52), (250, 55), (255, 66), (243, 76),
        (214, 84), (212, 95), (200, 111), (193, 125), (104, 125), (95, 111), (108, 90), (114, 72), (120, 60),
    ]
    # Левый причальный кронштейн
    left_arm_poly = [
        (105, 118), (80, 123), (43, 135), (36, 140), (38, 154), (64, 152), (89, 147), (100, 142),
    ]
    # Верхний горизонтальный причальный луч (уходит вправо к краю кадра — закрываем торцевой заглушкой)
    right_arm_poly = [
        (182, 116), (rw - 1, 85), (rw - 1, 154), (176, 172), (169, 144),
    ]
    # Нижнее причальное кольцо (внешний контур)
    ring_poly = [
        (171, 235), (204, 219), (252, 210), (299, 211), (336, 219), (356, 228),
        (363, 241), (359, 268), (341, 283), (297, 293), (242, 300), (196, 299), (175, 286),
    ]

    for poly in (mast_poly, top_poly, left_arm_poly, right_arm_poly, ring_poly):
        pygame.draw.polygon(mask, (255, 255, 255, 255), _scale_pts(poly, ss))

    # Вырезаем открытый пролёт неба между верхним лучом и нижним кольцом
    sky_gap = [
        (183, 174), (rw, 155), (rw, 206), (354, 215), (322, 210), (278, 209),
        (238, 214), (200, 222), (183, 222),
    ]
    pygame.draw.polygon(mask, (0, 0, 0, 0), _scale_pts(sky_gap, ss))
    # Вырезаем внутреннее отверстие кольца (сквозное пространство)
    ring_hole = [
        (201, 246), (232, 236), (276, 233), (304, 236), (311, 243), (298, 252),
        (254, 258), (214, 258), (198, 253),
    ]
    pygame.draw.polygon(mask, (0, 0, 0, 0), _scale_pts(ring_hole, ss))

    # Накладываем маску на исходник, уменьшая до 1x с суперсемплингом (мягкий контур)
    colored = pygame.transform.smoothscale(raw, (W, H))
    colored.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    # Убираем остатки почти чёрного космического неба по краям полигона (альфа-фильтр по яркости)
    # и мягко затухающая кромка без жёстких остатков тёмного ореола
    out1 = pygame.transform.smoothscale(colored, (rw, rh))
    out = pygame.Surface((rw, rh), pygame.SRCALPHA)
    out.blit(out1, (0, 0))

    px = pygame.PixelArray(out)
    for y in range(rh):
        for x in range(rw):
            if px[x, y] >> 24 == 0:
                continue
            c = out.get_at((x, y))
            rgb_sum = c.r + c.g + c.b
            # Чистое космическое небо имеет сумму ~12–45; тёмная броня мачты — от ~85
            if rgb_sum < 58:
                px[x, y] = (c.r, c.g, c.b, 0)
            elif rgb_sum < 96:
                # Плавный переход от неба к тёмной кромке корпуса (без лесенки и тёмной окантовки)
                t = (rgb_sum - 58) / 38.0
                px[x, y] = (c.r, c.g, c.b, round(c.a * t))
    del px

    # Мягкое затухание альфы на последних пикселях верхнего луча у правого края референса —
    # убирает жёсткий срез рамки кадра без искусственной серой планки
    taper = 12
    px2 = pygame.PixelArray(out)
    for dx in range(taper):
        x = rw - 1 - dx
        k = dx / taper
        for y in range(80, 162):
            c = out.get_at((x, y))
            if c.a > 0:
                px2[x, y] = (c.r, c.g, c.b, round(c.a * k))
    del px2

    # Обрезаем прозрачные поля по габариту видимых пикселей + небольшой отступ
    m = pygame.mask.from_surface(out)
    rects = m.get_bounding_rects()
    br = rects[0].unionall(rects) if rects else pygame.Rect(0, 0, rw, rh)
    pad = 6
    left = max(0, br.left - pad)
    top = max(0, br.top - pad)
    right = min(rw, br.right + pad)
    bottom = min(rh, br.bottom + pad)
    return out.subsurface(pygame.Rect(left, top, right - left, bottom - top)).copy()


_ref_sprite_cache: pygame.Surface | None = None


def build_space_station_sprite(width: int = _W) -> pygame.Surface:
    """Спрайт станции по референсу `example/station.png` (при наличии референса — из него)."""
    global _ref_sprite_cache
    from pathlib import Path

    from ..paths import resource_dir
    ref_path = resource_dir() / "example" / "station.png"
    if ref_path.exists():
        if _ref_sprite_cache is None:
            _ref_sprite_cache = extract_station_from_reference(ref_path)
        base = _ref_sprite_cache
        out_w = width
        out_h = max(1, round(base.get_height() * width / base.get_width()))
        return pygame.transform.smoothscale(base, (out_w, out_h))

    w, h = _W * _SS, _H * _SS
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = 120 * _SS, 88 * _SS

    def p(x: float, y: float) -> tuple[int, int]:
        return (round(x * _SS), round(y * _SS))

    outline = (14, 20, 32)

    # Мягкое голубое свечение вокруг станции (RGBA-альфа, без резких краёв)
    halo = pygame.Surface((w, h), pygame.SRCALPHA)
    for r_step in range(26, 0, -1):
        ratio = r_step / 26.0
        a = round(34 * (1.0 - ratio) ** 2)
        if a > 0:
            pygame.draw.ellipse(halo, (70, 175, 255, a), (
                round(cx - 118 * ratio * _SS), round(cy - 62 * ratio * _SS),
                round(236 * ratio * _SS), round(124 * ratio * _SS),
            ))
    s.blit(halo, (0, 0))

    # 1. Солнечные батареи слева и справа (2 крыла по 2 панели)
    for side in (-1, 1):
        # Несущая ферма от корпуса к крылу
        x0 = 120 + side * 40
        x1 = 120 + side * 108
        pygame.draw.line(s, outline, p(x0, cy), p(x1, cy), 10 * _SS // 3)
        pygame.draw.line(s, (130, 146, 170), p(x0, cy - 2), p(x1, cy - 2), 2 * _SS)

        ranges = [(166, 192), (196, 226)] if side > 0 else [(48, 74), (14, 44)]
        for px_a, px_b in ranges:
            rect = pygame.Rect(round(px_a * _SS), round(62 * _SS), round((px_b - px_a) * _SS), round(52 * _SS))
            pygame.draw.rect(s, (22, 48, 96), rect, border_radius=2 * _SS)
            # Ячейки солнечных батарей с бликами
            cells = 5
            cw = rect.width / cells
            for ci in range(cells):
                for cj in range(4):
                    sub = pygame.Rect(
                        round(rect.left + ci * cw + _SS), round(rect.top + cj * (rect.height / 4) + _SS),
                        max(1, round(cw - 2 * _SS)), max(1, round(rect.height / 4 - 2 * _SS)),
                    )
                    pygame.draw.rect(s, (38, 88, 168), sub)
                    pygame.draw.line(s, (92, 165, 255), (sub.left, sub.top), (sub.right, sub.top), max(1, _SS // 2))
            pygame.draw.rect(s, outline, rect, width=_SS, border_radius=2 * _SS)
            pygame.draw.rect(s, (165, 184, 210), rect, width=max(1, _SS // 2), border_radius=2 * _SS)

    # 2. Большое жилое кольцо (тор) вокруг ядра — эллиптическое сегментированное
    rx_ring, ry_ring = 62 * _SS, 40 * _SS
    ring_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(ring_surf, (54, 64, 82), (cx - rx_ring, cy - ry_ring, rx_ring * 2, ry_ring * 2))
    pygame.draw.ellipse(ring_surf, (150, 164, 186), (cx - rx_ring, cy - ry_ring, rx_ring * 2, ry_ring * 2), width=2 * _SS)
    # Тёмная внутренняя часть тора (дырка кольца — прозрачная, чтобы вырезать центр)
    inner_rx, inner_ry = 42 * _SS, 24 * _SS
    pygame.draw.ellipse(ring_surf, (26, 32, 46), (cx - inner_rx, cy - inner_ry, inner_rx * 2, inner_ry * 2))
    # Металлический верхний блик кольца
    pygame.draw.arc(ring_surf, (205, 220, 238), (cx - rx_ring + 2 * _SS, cy - ry_ring + 2 * _SS,
                                                 (rx_ring - 2 * _SS) * 2, (ry_ring - 2 * _SS) * 2), 0.25, math.pi - 0.25, 2 * _SS)
    # Сегментные швы кольца
    for k in range(16):
        a = math.tau * k / 16
        p_in = (cx + math.cos(a) * inner_rx, cy + math.sin(a) * inner_ry)
        p_out = (cx + math.cos(a) * rx_ring, cy + math.sin(a) * ry_ring)
        pygame.draw.line(ring_surf, (34, 42, 56), (round(p_in[0]), round(p_in[1])), (round(p_out[0]), round(p_out[1])), _SS)
        # Светящиеся иллюминаторы жилого модуля
        mx = cx + math.cos(a) * ((inner_rx + rx_ring) / 2)
        my = cy + math.sin(a) * ((inner_ry + ry_ring) / 2)
        pygame.draw.circle(ring_surf, (110, 235, 255), (round(mx), round(my)), max(1, round(1.8 * _SS)))

    # Вырезаем настоящую дыру в центре кольца (там потом нарисуем центральный хаб)
    hole_mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(hole_mask, (255, 255, 255, 255), (cx - inner_rx, cy - inner_ry, inner_rx * 2, inner_ry * 2))
    ring_surf.blit(hole_mask, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    s.blit(ring_surf, (0, 0))

    # 3. Стыковочные узлы (верх и низ) с голубыми огнями
    top_pod = pygame.Rect(round(104 * _SS), round(22 * _SS), round(32 * _SS), round(30 * _SS))
    bot_pod = pygame.Rect(round(106 * _SS), round(124 * _SS), round(28 * _SS), round(28 * _SS))
    for pod in (top_pod, bot_pod):
        pygame.draw.rect(s, (72, 84, 104), pod, border_radius=4 * _SS)
        pygame.draw.rect(s, (155, 172, 196), pod, width=_SS, border_radius=4 * _SS)
        pygame.draw.rect(s, outline, pod, width=_SS, border_radius=4 * _SS)
    pygame.draw.rect(s, (95, 225, 255), (round(110 * _SS), round(26 * _SS), round(20 * _SS), round(4 * _SS)), border_radius=_SS)
    pygame.draw.rect(s, (95, 225, 255), (round(111 * _SS), round(144 * _SS), round(18 * _SS), round(4 * _SS)), border_radius=_SS)

    # Антенна-шпиль сверху с красным маяком
    pygame.draw.line(s, (165, 180, 202), p(120, 22), p(120, 7), max(2, _SS))
    pygame.draw.circle(s, (255, 80, 85), p(120, 6), round(2.8 * _SS))
    pygame.draw.circle(s, (255, 175, 175), p(119, 5), max(1, _SS // 2))

    # 4. Центральный командный хаб (объёмный металлический корпус поверх середины кольца)
    hub_rx, hub_ry = 32 * _SS, 23 * _SS
    pygame.draw.ellipse(s, (38, 47, 64), (cx - hub_rx, cy - hub_ry, hub_rx * 2, hub_ry * 2))
    pygame.draw.ellipse(s, (122, 138, 162), (cx - hub_rx, cy - hub_ry, hub_rx * 2, hub_ry * 2), width=2 * _SS)
    # Внутренняя купольная крыша хаба
    dome_rx, dome_ry = 20 * _SS, 14 * _SS
    pygame.draw.ellipse(s, (92, 108, 132), (cx - dome_rx, cy - dome_ry - 2 * _SS, dome_rx * 2, dome_ry * 2))
    pygame.draw.arc(s, (210, 230, 250), (cx - dome_rx + _SS, cy - dome_ry - _SS, (dome_rx - _SS) * 2, (dome_ry - _SS) * 2), 0.2, math.pi - 0.2, _SS)
    # Командный мостик с голубыми окнами
    bridge = pygame.Rect(round(cx - 11 * _SS), round(cy - 6 * _SS), round(22 * _SS), round(10 * _SS))
    pygame.draw.rect(s, (26, 56, 88), bridge, border_radius=3 * _SS)
    for wx in (-7, -2, 3):
        pygame.draw.rect(s, (125, 238, 255), (round(cx + wx * _SS), round(cy - 4 * _SS), round(3 * _SS), round(5 * _SS)))

    # 5. Светящиеся навигационные огни на краях колец
    for ang, col in ((0.0, (90, 255, 140)), (math.pi, (255, 90, 95)), (math.pi * 0.5, (255, 210, 80))):
        lx = cx + math.cos(ang) * (rx_ring + 3 * _SS)
        ly = cy + math.sin(ang) * (ry_ring + 2 * _SS)
        pygame.draw.circle(s, col, (round(lx), round(ly)), round(2.5 * _SS))

    out = pygame.transform.smoothscale(s, (_W, _H))
    if width != _W:
        out = pygame.transform.smoothscale(out, (width, max(1, round(_H * width / _W))))
    return out
