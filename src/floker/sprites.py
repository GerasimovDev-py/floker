"""Процедурная генерация качественных спрайтов с суперсемплингом и свечением."""

import math
import random

import pygame

# Кэши спрайтов, чтобы не перерисовывать их каждый кадр
_ship_sprite: pygame.Surface | None = None
_engine_glow: pygame.Surface | None = None
_bolt_base: pygame.Surface | None = None
_bolt_rot_cache: dict[int, pygame.Surface] = {}
_buff_sprite: pygame.Surface | None = None
_buff_glow: pygame.Surface | None = None


def make_glow_texture(radius: int, color: tuple[int, int, int]) -> pygame.Surface:
    """Мягкий радиальный ореол на чёрном фоне для аддитивного наложения (BLEND_RGB_ADD)."""
    size = radius * 2
    surf = pygame.Surface((size, size))
    surf.fill((0, 0, 0))
    steps = 36
    for i in range(steps, 0, -1):
        ratio = i / steps
        brightness = (1 - ratio) ** 2.2
        c = tuple(min(255, round(ch * brightness)) for ch in color)
        pygame.draw.circle(surf, c, (radius, radius), max(1, round(radius * ratio)))
    return pygame.transform.smoothscale(surf, (size, size))


def _scaled(pts, ss: int):
    return [(round(x * ss), round(y * ss)) for x, y in pts]


def _mirror(pts, center_x: float):
    return [(2 * center_x - x, y) for x, y in pts]


def get_ship_sprite() -> pygame.Surface:
    """Реалистичный истребитель с металлом, кабиной и детализацией (нос вверх, 80x80)."""
    global _ship_sprite
    if _ship_sprite is not None:
        return _ship_sprite

    ss = 3
    box = 80
    surf = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)

    wing_l = [(34, 33), (9, 55), (8, 63), (33, 57)]
    wing_r = _mirror(wing_l, 40)
    stab_l = [(33, 49), (23, 64), (34, 61)]
    stab_r = _mirror(stab_l, 40)
    hull = [(40, 10), (47, 27), (49, 47), (45, 62), (35, 62), (31, 47), (33, 27)]
    canopy = [(40, 20), (44.5, 29), (43, 38), (40, 40.5), (37, 38), (35.5, 29)]

    # Крылья и стабилизаторы
    for wing in (wing_l, wing_r, stab_l, stab_r):
        pygame.draw.polygon(surf, (58, 68, 84), _scaled(wing, ss))
        pygame.draw.polygon(surf, (36, 43, 56), _scaled(wing, ss), width=ss)
    for panel in ([(33, 37), (15, 55), (30, 53)], [(47, 37), (65, 55), (50, 53)]):
        pygame.draw.polygon(surf, (84, 98, 120), _scaled(panel, ss))

    # Красные опознавательные полосы на крыльях
    for stripe in ([(16, 55), (21, 50), (24, 52.5), (19, 57.5)], [(64, 55), (59, 50), (56, 52.5), (61, 57.5)]):
        pygame.draw.polygon(surf, (196, 48, 44), _scaled(stripe, ss))

    # Панельные швы и светлая кромка крыльев
    for line in (
        [(34, 33), (9, 55)],
        [(46, 33), (71, 55)],
        [(29, 44), (17, 56)],
        [(51, 44), (63, 56)],
    ):
        pygame.draw.line(surf, (155, 175, 198), _scaled([line[0]], ss)[0], _scaled([line[1]], ss)[0], max(1, ss))

    # Пушки на крыльях
    for gx in (13, 67):
        pygame.draw.line(
            surf, (42, 48, 60),
            (gx * ss, 48 * ss), (gx * ss, 66 * ss), 2 * ss
        )
        pygame.draw.line(
            surf, (145, 160, 180),
            (gx * ss, 48 * ss), (gx * ss, 64 * ss), max(1, ss)
        )

    # Металлический фюзеляж с цилиндрическим градиентом
    hull_layer = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    for x in range(28 * ss, 52 * ss):
        lx = x / ss
        # Яркий блик слева от центра и мягкий отблеск справа — объём металла
        h1 = math.exp(-((lx - 36.5) ** 2) / 14)
        h2 = math.exp(-((lx - 43.5) ** 2) / 10)
        shade = 0.55 + 0.42 * h1 + 0.2 * h2
        color = (
            min(255, round(195 * shade)),
            min(255, round(208 * shade)),
            min(255, round(225 * shade)),
            255,
        )
        pygame.draw.line(hull_layer, color, (x, 8 * ss), (x, 64 * ss))

    mask = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), _scaled(hull, ss))
    hull_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(hull_layer, (0, 0))
    pygame.draw.polygon(surf, (42, 50, 64), _scaled(hull, ss), width=ss)

    # Спинка и панельные линии на корпусе
    pygame.draw.line(surf, (225, 235, 245), (40 * ss, 13 * ss), (40 * ss, 44 * ss), ss)
    for y in (43, 49):
        pygame.draw.line(surf, (70, 80, 96), (32 * ss, y * ss), (48 * ss, y * ss), ss)

    # Кабина с градиентом стекла и бликом
    pygame.draw.polygon(surf, (18, 38, 58), _scaled(canopy, ss))
    glass_inner = [(40, 22), (42.5, 29), (41.5, 35), (38, 35), (37.5, 29)]
    pygame.draw.polygon(surf, (32, 88, 122), _scaled(glass_inner, ss))
    pygame.draw.line(surf, (185, 245, 255), (38.2 * ss, 26 * ss), (38.2 * ss, 33 * ss), round(1.2 * ss))
    pygame.draw.polygon(surf, (20, 28, 40), _scaled(canopy, ss), width=ss)

    # Сопла двух двигателей
    for nx in (33, 43):
        pygame.draw.rect(surf, (52, 58, 68), (nx * ss, 59 * ss, 4 * ss, 6 * ss))
        pygame.draw.rect(surf, (135, 150, 170), (nx * ss, 59 * ss, 4 * ss, 2 * ss))
        pygame.draw.circle(surf, (110, 210, 255), ((nx + 2) * ss, 64 * ss), 1.4 * ss)

    # Бортовые огни (красный слева, зелёный справа)
    pygame.draw.circle(surf, (255, 70, 70), (9 * ss, 61 * ss), 1.3 * ss)
    pygame.draw.circle(surf, (80, 255, 120), (71 * ss, 61 * ss), 1.3 * ss)

    _ship_sprite = pygame.transform.smoothscale(surf, (box, box))
    return _ship_sprite


def get_engine_glow() -> pygame.Surface:
    global _engine_glow
    if _engine_glow is None:
        _engine_glow = make_glow_texture(18, (110, 190, 255))
    return _engine_glow


def get_bolt_sprite(angle_deg: float) -> pygame.Surface:
    """Энергетический лазерный болт с ореолом (аддитивный блендинг)."""
    global _bolt_base
    if _bolt_base is None:
        ss = 3
        w, h = 28, 44
        base = pygame.Surface((w * ss, h * ss))
        base.fill((0, 0, 0))
        layers = [
            (24, 40, (26, 4, 1)),
            (19, 34, (58, 9, 2)),
            (14, 28, (125, 22, 6)),
            (10, 23, (220, 55, 15)),
            (7, 19, (255, 130, 50)),
            (4, 14, (255, 240, 210)),
        ]
        for bw, bh, color in layers:
            rect = pygame.Rect(0, 0, round(bw * ss), round(bh * ss))
            rect.center = (w * ss // 2, 20 * ss)
            pygame.draw.ellipse(base, color, rect)
        _bolt_base = pygame.transform.smoothscale(base, (w, h))

    key = round(angle_deg / 4) * 4
    if key not in _bolt_rot_cache:
        # Болт нарисован с остриём вверх (-90°): переводим математический угол в поворот pygame
        _bolt_rot_cache[key] = pygame.transform.rotozoom(_bolt_base, -key - 90, 1.0)
    return _bolt_rot_cache[key]


def get_buff_sprite() -> pygame.Surface:
    """Иконка скорострельности: шестигранный бейдж с тремя летящими вверх пулями."""
    global _buff_sprite
    if _buff_sprite is not None:
        return _buff_sprite

    ss = 3
    box = 56
    cx = cy = box / 2
    surf = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)

    def hex_pts(r):
        return [
            (cx + math.cos(math.radians(60 * i - 30)) * r, cy + math.sin(math.radians(60 * i - 30)) * r)
            for i in range(6)
        ]

    # Корпус бейджа: золотая рамка и тёмная панель
    pygame.draw.polygon(surf, (255, 205, 60), _scaled(hex_pts(21), ss))
    pygame.draw.polygon(surf, (140, 95, 18), _scaled(hex_pts(21), ss), width=ss)
    pygame.draw.polygon(surf, (26, 30, 44), _scaled(hex_pts(17.5), ss))
    pygame.draw.polygon(surf, (110, 85, 35), _scaled(hex_pts(17.5), ss), width=ss)
    # Блик на верхних гранях бейджа
    inner_hex = hex_pts(17.5)
    for a, b in ((inner_hex[4], inner_hex[5]), (inner_hex[5], inner_hex[0])):
        pygame.draw.line(surf, (255, 240, 175), _scaled([a], ss)[0], _scaled([b], ss)[0], ss)

    # Три энергетические пули с огненным следом (центральная выше — разгон темпа)
    bullets = [(cx - 8.5, 17, 31), (cx, 12, 32), (cx + 8.5, 17, 31)]
    for bx, tip_y, bottom_y in bullets:
        # Поток скорости под пулей
        for sx in (-2, 2):
            pygame.draw.line(
                surf, (255, 140, 25),
                _scaled([(bx + sx, bottom_y + 1)], ss)[0],
                _scaled([(bx + sx, bottom_y + 5)], ss)[0],
                max(1, ss),
            )
        body_h = bottom_y - (tip_y + 4)
        # Корпус пули
        pygame.draw.rect(
            surf, (255, 196, 40),
            pygame.Rect(round((bx - 3) * ss), round((tip_y + 4) * ss), round(6 * ss), round(body_h * ss)),
        )
        # Остриё
        nose = [(bx, tip_y), (bx - 3, tip_y + 4.5), (bx + 3, tip_y + 4.5)]
        pygame.draw.polygon(surf, (255, 238, 150), _scaled(nose, ss))
        # Блик на корпусе
        pygame.draw.line(
            surf, (255, 245, 200),
            _scaled([(bx - 1.5, tip_y + 5)], ss)[0],
            _scaled([(bx - 1.5, bottom_y - 1)], ss)[0],
            max(1, ss),
        )

    _buff_sprite = pygame.transform.smoothscale(surf, (box, box))
    return _buff_sprite


def get_buff_glow() -> pygame.Surface:
    global _buff_glow
    if _buff_glow is None:
        _buff_glow = make_glow_texture(34, (255, 175, 35))
    return _buff_glow


def build_asteroid_sprite(size: int, rng: random.Random) -> tuple[pygame.Surface, list[tuple[float, float]]]:
    """Объёмный каменистый астероид с гранями, кратерами, бликами и направленным светом."""
    ss = 2
    box = int(size * 2.5)
    half = box / 2
    surf = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)

    count = rng.randint(11, 14)
    offsets = []
    for i in range(count):
        angle = (2 * math.pi / count) * i + rng.uniform(-0.18, 0.18)
        r = (size / 2) * rng.uniform(0.72, 1.04)
        offsets.append((math.cos(angle) * r, math.sin(angle) * r))
    poly = [(half + ox, half + oy) for ox, oy in offsets]

    # Базовая порода
    pygame.draw.polygon(surf, (110, 104, 98), _scaled(poly, ss))

    # Каменные грани разной плоскостной яркости
    shades = [(88, 83, 78), (124, 117, 109), (98, 93, 87), (134, 127, 118), (78, 74, 70)]
    for _ in range(9):
        a, b, c = rng.sample(poly, 3)
        if math.hypot((a[0] + b[0]) / 2 - half, (a[1] + b[1]) / 2 - half) < size * 0.55:
            tri = [(half + (p[0] - half) * 0.85, half + (p[1] - half) * 0.85) for p in (a, b, c)]
            pygame.draw.polygon(surf, rng.choice(shades), _scaled(tri, ss))

    # Кратеры с объёмной тенью и освещённым ободком (свет слева сверху)
    for _ in range(rng.randint(4, 6)):
        cx = half + rng.uniform(-size * 0.26, size * 0.26)
        cy = half + rng.uniform(-size * 0.26, size * 0.26)
        cr = rng.uniform(size * 0.1, size * 0.19)
        pygame.draw.circle(surf, (152, 145, 136), (round((cx - 1) * ss), round((cy - 1) * ss)), round(cr * ss))
        pygame.draw.circle(surf, (68, 64, 60), (round((cx + 1) * ss), round((cy + 1) * ss)), round(cr * 0.86 * ss))
        pygame.draw.circle(surf, (88, 83, 77), (round((cx + 0.5) * ss), round((cy + 0.5) * ss)), round(cr * 0.5 * ss))

    # Мелкая каменная крошка и вкрапления
    for _ in range(90):
        px = half + rng.uniform(-size * 0.45, size * 0.45)
        py = half + rng.uniform(-size * 0.45, size * 0.45)
        col = rng.choice([(70, 66, 62), (155, 148, 138), (120, 114, 106)])
        pygame.draw.circle(surf, col, (round(px * ss), round(py * ss)), max(1, round(ss * 0.8)))

    # Направленное освещение: сверху светлее, снизу тень
    shade = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    for y in range(box * ss):
        t = y / (box * ss)
        alpha = round(105 * (t ** 1.6))
        if alpha > 0:
            pygame.draw.line(shade, (8, 8, 14, alpha), (0, y), (box * ss, y))
    surf.blit(shade, (0, 0))

    # Внутренняя тёмная кромка скалы (обрежется маской силуэта снаружи)
    pygame.draw.polygon(surf, (42, 39, 36), _scaled(poly, ss), width=3 * ss)

    # Обрезка всего рисунка строго по силуэту астероида
    mask = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), _scaled(poly, ss))
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    return pygame.transform.smoothscale(surf, (box, box)), offsets
