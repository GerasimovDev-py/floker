"""Процедурная генерация качественных спрайтов с суперсемплингом и свечением."""

import math
import random

import pygame

from .paths import resource_dir
from .textures import get_texture

# Кэши спрайтов, чтобы не перерисовывать их каждый кадр
_ship_sprite: pygame.Surface | None = None
_engine_glow: pygame.Surface | None = None
_bolt_base: pygame.Surface | None = None
_bolt_rot_cache: dict[int, pygame.Surface] = {}
_enemy_ship_sprite: pygame.Surface | None = None
_enemy_bolt_base: pygame.Surface | None = None
_enemy_bolt_rot_cache: dict[int, pygame.Surface] = {}
_frigate_ship_sprite: pygame.Surface | None = None
_frigate_turret_sprite: pygame.Surface | None = None
_soldier_sprites: dict[bool, pygame.Surface] = {}
_buff_sprite: pygame.Surface | None = None
_buff_glow: pygame.Surface | None = None
_heal_buff_sprite: pygame.Surface | None = None
_heal_buff_glow: pygame.Surface | None = None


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


def make_soft_glow_alpha(
    radius: int,
    color: tuple[int, int, int],
    max_alpha: int = 90,
    power: float = 2.2,
    steps: int = 56,
) -> pygame.Surface:
    """Мягкий радиальный ореол с настоящим RGBA-прозрачным градиентом (для атмосфер планет и свечений).

    Рисуется от внешнего круга к внутреннему: внешние области получают малую альфу и плавно сходят к 0,
    поэтому нет ни аддитивного «исчезновения» на прозрачном фоне, ни резкой внешней границы.
    """
    size = radius * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    for i in range(steps, 0, -1):
        ratio = i / steps
        alpha = round(max_alpha * ((1.0 - ratio) ** power))
        if alpha <= 0:
            continue
        pygame.draw.circle(surf, (*color, alpha), (radius, radius), max(1, round(radius * ratio)))
    return surf


def _scaled(pts, ss: int):
    return [(round(x * ss), round(y * ss)) for x, y in pts]


def _mirror(pts, center_x: float):
    return [(2 * center_x - x, y) for x, y in pts]


def get_ship_sprite() -> pygame.Surface:
    """Реалистичный истребитель с металлом, кабиной и детализацией (нос вверх, 80x80)."""
    global _ship_sprite
    if _ship_sprite is not None:
        return _ship_sprite
    tex = get_texture("ships/player.png")
    if tex is not None:
        _ship_sprite = tex
        return tex
    if _player_ship_hd_sprite is None:
        _ship_sprite = pygame.transform.smoothscale(build_player_ship_hd_sprite(320), (80, 80))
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


_ship_dash_ghost_sprite: pygame.Surface | None = None


def get_ship_dash_ghost_sprite() -> pygame.Surface:
    """Голубой силуэт корабля для эффекта «призрачного» шлейфа во время рывка."""
    global _ship_dash_ghost_sprite
    if _ship_dash_ghost_sprite is None:
        ghost = get_ship_sprite().copy()
        ghost.fill((95, 220, 255, 255), special_flags=pygame.BLEND_RGB_MULT)
        _ship_dash_ghost_sprite = ghost
    return _ship_dash_ghost_sprite


def build_player_ship_hd_sprite(size: int = 320) -> pygame.Surface:
    """Высокодетализированный спрайт истребителя игрока («Страж Mk.II») носом вверх.

    Рисуется с суперсемплингом 3x относительно холста size (при size=320 внутренний холст 960×960).
    Геометрия задана в логических координатах 80×80: сопла расположены в (33.5, 62) и (46.5, 62),
    что совпадает с точками выхлопа пламени двигателей в Player.draw.
    """
    ss = 12  # 960×960 при логических 80 — даунсэмплинг до 320 даёт максимальную гладкость
    box = 80
    surf = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    c0 = 40.0

    def P(x: float, y: float) -> tuple[int, int]:
        return (round(x * ss), round(y * ss))

    def sp(pts, cx: float = c0):
        return [(round(x * ss), round(y * ss)) for x, y in pts]

    def mirror(pts):
        return [(2 * c0 - x, y) for x, y in pts]

    outline = (24, 31, 44)
    rim_light = (222, 234, 248)

    def poly(pts, fill, border=outline, width: float = 0.7, target=None):
        s = target if target is not None else surf
        pygame.draw.polygon(s, fill, sp(pts))
        if border is not None and width > 0:
            pygame.draw.polygon(s, border, sp(pts), width=max(1, round(width * ss)))

    def soft_shadow(pts, dx=0.0, dy=0.8, alpha=95):
        sh = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
        pygame.draw.polygon(sh, (8, 12, 22, alpha), sp([(x + dx, y + dy) for x, y in pts]))
        surf.blit(sh, (0, 0))

    # --- Мягкий силуэт-подложка всего корабля (объединённый контур, чтобы наружу не торчали тёмные швы) ---
    # 1. Хвостовые стабилизаторы и передние стреловидные канарды
    stab_l = [(33, 46), (22, 59), (24.5, 63.5), (33.5, 61)]
    canard_l = [(32.5, 20.5), (23.5, 27.5), (25, 31), (32.5, 28.5)]
    for pts in (stab_l, mirror(stab_l), canard_l, mirror(canard_l)):
        soft_shadow(pts, 0, 0.6, 90)
        poly(pts, (86, 100, 122), outline, 0.8)
        # Светлая фаска по передней кромке
        pygame.draw.line(surf, rim_light, P(pts[0][0], pts[0][1]), P(pts[1][0], pts[1][1]), max(1, round(0.45 * ss)))

    # 2. Главные крылья — с наслоением плит, кромками, швами, клёпками и красными опознавательными полосами
    wing_l = [(32.5, 29), (11.5, 50), (7.5, 61), (10, 65.5), (32.5, 60)]
    wing_r = mirror(wing_l)
    for wing in (wing_l, wing_r):
        soft_shadow(wing, 0, 1.0, 110)
        poly(wing, (92, 106, 128), outline, 1.0)

    # Панели крыльев: верхняя светлая фаска и нижняя тёмная плита
    wing_top_l = [(31.5, 31.5), (14, 50.5), (11, 57.5), (30.5, 52.5)]
    wing_trail_l = [(11, 57.5), (30.5, 52.5), (31.5, 59), (10.5, 63.5)]
    for seq in (wing_top_l, mirror(wing_top_l)):
        poly(seq, (152, 168, 192), None, 0)
    for seq in (wing_trail_l, mirror(wing_trail_l)):
        poly(seq, (88, 102, 124), None, 0)

    # Красные ударные полосы и белый пинстрайп на внешнем плече крыла (не перекрываются гондолами)
    stripe_a = [(13.5, 51.5), (17.5, 48.5), (20, 50.5), (16, 53.5)]
    stripe_b = [(16.8, 55.5), (21, 52.5), (23, 54.5), (19, 57.5)]
    for stripe in (stripe_a, mirror(stripe_a)):
        poly(stripe, (208, 38, 46), None, 0)
    for stripe in (stripe_b, mirror(stripe_b)):
        poly(stripe, (188, 32, 40), None, 0)
    pin = [(15.4, 54.5), (19.2, 51.8), (19.9, 52.6), (16.1, 55.3)]
    for stripe in (pin, mirror(pin)):
        poly(stripe, (238, 244, 252), None, 0)

    # Швы панелей, блики кромок и микрозаклёпки на крыльях
    for side in (-1, 1):
        def mx(x):
            return 40 + side * (40 - x)

        pygame.draw.line(surf, outline, P(mx(30.5), 31.5), P(mx(30.5), 59), max(1, round(0.45 * ss)))
        pygame.draw.line(surf, (42, 52, 68), P(mx(24), 42), P(mx(15), 51.5), max(1, round(0.5 * ss)))
        pygame.draw.line(surf, rim_light, P(mx(32.5), 29), P(mx(11.5), 50), max(1, round(0.65 * ss)))
        # Маленький белый стенсил-шеврон на крыле
        chev = [(mx(27), 39), (mx(29.5), 41), (mx(27), 43), (mx(27.5), 41)]
        poly(chev, (222, 232, 245), None, 0)
        for rx, ry in ((27.5, 35), (23, 44), (18, 53), (27, 56.5)):
            pygame.draw.circle(surf, (58, 68, 84), P(mx(rx), ry), max(1, round(0.32 * ss)))
            pygame.draw.circle(surf, (210, 222, 238), P(mx(rx) - 0.1, ry - 0.1), max(1, round(0.18 * ss)))

    # 3. Боковые двигательные гондолы (вдоль фюзеляжа, с воздухозаборниками)
    for cx_n, side in ((28.6, -1), (51.4, 1)):
        pod = [(cx_n - 3.1, 34), (cx_n + 3.1, 34), (cx_n + 3.4, 58), (cx_n - 3.4, 58)]
        soft_shadow(pod, 0, 0.6, 95)
        poly(pod, (112, 126, 148), outline, 0.8)
        # Градиент гондолы по ширине
        for x in range(round((cx_n - 3) * ss), round((cx_n + 3) * ss)):
            t = (x / ss - (cx_n - 3)) / 6.0
            bright = 0.62 + 0.38 * math.sin(math.pi * t)
            col = (round(186 * bright), round(198 * bright), round(216 * bright))
            pygame.draw.line(surf, col, (x, round(34.5 * ss)), (x, round(57.5 * ss)))
        # Заборник с красной кромкой
        pygame.draw.rect(surf, (44, 50, 62), (round((cx_n - 2.6) * ss), round(33.5 * ss), round(5.2 * ss), round(3.2 * ss)), border_radius=ss)
        pygame.draw.rect(surf, (214, 46, 52), (round((cx_n - 2.6) * ss), round(33.5 * ss), round(5.2 * ss), round(1.2 * ss)))
        # Сопло гондолы сзади
        pygame.draw.ellipse(surf, (32, 38, 50), (round((cx_n - 2.8) * ss), round(55.5 * ss), round(5.6 * ss), round(5.5 * ss)))
        pygame.draw.ellipse(surf, (120, 220, 255), (round((cx_n - 1.8) * ss), round(57 * ss), round(3.6 * ss), round(3 * ss)))

    # 4. Центральный фюзеляж с цилиндрическим металлическим градиентом
    hull = [(40, 5), (45.2, 18), (47.5, 31), (48.5, 48), (46, 61), (34, 61), (31.5, 48), (32.5, 31), (34.8, 18)]
    hull_mask = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    pygame.draw.polygon(hull_mask, (255, 255, 255, 255), sp(hull))
    hull_layer = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)

    x_stops = [
        (31.0, (62, 74, 92)),
        (33.5, (138, 154, 178)),
        (36.2, (238, 246, 255)),   # яркая зеркальная полоса света слева от оси
        (39.2, (206, 218, 234)),
        (41.5, (168, 182, 204)),
        (44.5, (106, 120, 144)),
        (47.0, (132, 146, 168)),   # вторичный отражённый блик на правом борту
        (49.0, (54, 64, 82)),
    ]

    def grad_at(lx: float) -> tuple[int, int, int]:
        for i in range(len(x_stops) - 1):
            x0, c0_rgb = x_stops[i]
            x1, c1_rgb = x_stops[i + 1]
            if x0 <= lx <= x1:
                t = (lx - x0) / (x1 - x0)
                return tuple(round(c0_rgb[k] + (c1_rgb[k] - c0_rgb[k]) * t) for k in range(3))
        return x_stops[-1][1]

    for x in range(30 * ss, 50 * ss + 1):
        col = grad_at(x / ss)
        pygame.draw.line(hull_layer, (*col, 255), (x, 4 * ss), (x, 62 * ss))
    hull_layer.blit(hull_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(hull_layer, (0, 0))

    # 5. Центральная бронеспинка с фаской и тенью
    spine = [(40, 8), (42.6, 20), (43.2, 36), (42.2, 52), (37.8, 52), (36.8, 36), (37.4, 20)]
    soft_shadow(spine, 0, 0.5, 110)
    poly(spine, (150, 164, 186), (42, 52, 68), 0.7)
    poly([(40, 9), (41.6, 20), (41.8, 36), (37.8, 35), (38, 20)], (196, 210, 230), None, 0)
    pygame.draw.line(surf, (245, 250, 255), P(40, 9), P(40, 21), max(1, round(0.4 * ss)))

    # Швы и клёпки на фюзеляже
    for y in (23.5, 42.5, 48.5, 54):
        pygame.draw.line(surf, (48, 58, 76), P(33, y), P(47, y), max(1, round(0.4 * ss)))
        pygame.draw.line(surf, (236, 244, 255), P(33.5, y + 0.35), P(46.5, y + 0.35), max(1, round(0.25 * ss)))

    # Носовой шпиль и опознавательная красная стрелка у кабины
    poly([(40, 4.5), (41.6, 9), (38.4, 9)], (214, 226, 242), outline, 0.5)
    poly([(40, 13.5), (41.8, 16.8), (40, 16), (38.2, 16.8)], (214, 42, 48), None, 0)
    pygame.draw.circle(surf, (120, 235, 255), P(40, 7.2), max(1, round(0.45 * ss)))

    # Рёбра радиаторов на кормовой спинке (прорези с бликами)
    for vy in (43.5, 46, 48.5, 51):
        pygame.draw.rect(surf, (34, 44, 58), (round(38.4 * ss), round(vy * ss), round(3.2 * ss), round(1.1 * ss)), border_radius=max(1, ss // 3))
        pygame.draw.line(surf, (188, 202, 222), P(38.6, vy + 1.1), P(41.4, vy + 1.1), max(1, ss // 3))

    # Общий тонкий контур фюзеляжа поверх деталей
    pygame.draw.polygon(surf, outline, sp(hull), width=max(1, round(0.7 * ss)))

    # 6. Кабина: тёмная рамка, сине-бирюзовое стекло с градиентом и бликами
    canopy = [(40, 17.5), (44.3, 27), (43.4, 36.5), (40, 39.5), (36.6, 36.5), (35.7, 27)]
    poly(canopy, (18, 26, 40), outline, 0.8)
    glass = [(40, 19), (42.6, 27.5), (41.9, 35), (40, 37.4), (38.1, 35), (37.4, 27.5)]
    glass_mask = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    pygame.draw.polygon(glass_mask, (255, 255, 255, 255), sp(glass))
    glass_layer = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    for y in range(18 * ss, 39 * ss):
        t = max(0.0, min(1.0, (y / ss - 19) / 18.0))
        col = (
            round(16 + 30 * t),
            round(46 + 105 * (t ** 0.8)),
            round(92 + 118 * t),
        )
        pygame.draw.line(glass_layer, (*col, 255), (35 * ss, y), (45 * ss, y))
    glass_layer.blit(glass_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(glass_layer, (0, 0))

    # Бликовые линзы на стекле (мягкие бело-голубые полосы и точка света)
    glint = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)
    pygame.draw.polygon(glint, (205, 250, 255, 150), sp([(38.6, 22.5), (39.6, 23.2), (38.9, 32.5), (37.9, 31.8)]))
    pygame.draw.polygon(glint, (150, 230, 255, 75), sp([(41.2, 23), (42.2, 28.5), (41.4, 32), (40.8, 28)]))
    glint.blit(glass_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(glint, (0, 0))
    pygame.draw.circle(surf, (240, 255, 255), P(38.4, 24), max(1, round(0.55 * ss)))
    # Перемычка рамы фонаря
    pygame.draw.line(surf, (168, 186, 210), P(36.3, 30.8), P(43.7, 30.8), max(1, round(0.45 * ss)))

    # 7. Компактные крыльевые рельсотроны, прижатые к внешней кромке крыльев (без торчащих столбов)
    for gx in (10.2, 69.8):
        px_l = gx - 2.2
        poly([(px_l + 0.4, 47), (px_l + 4.4, 45.5), (px_l + 4.0, 56), (px_l, 57)], (82, 94, 114), outline, 0.6)
        # Конический заострённый ствол вдоль линии крыла
        barrel = [(gx - 1.15, 60.5), (gx + 1.15, 60.5), (gx + 0.55, 45.5), (gx, 43.8), (gx - 0.55, 45.5)]
        poly(barrel, (104, 118, 138), outline, 0.5)
        pygame.draw.line(surf, (222, 234, 248), P(gx - 0.35, 46), P(gx - 0.55, 58.5), max(1, round(0.4 * ss)))
        # Дульный срез
        pygame.draw.circle(surf, (20, 26, 36), P(gx, 44.6), max(1, round(0.38 * ss)))
        # Маленький энергетический индикатор у основания ствола
        pygame.draw.circle(surf, (95, 225, 255), P(gx, 58.8), max(1, round(0.45 * ss)))

    # Цельная кормовая силовая балка, объединяющая гондолы и сопла в единый хвост
    tail_deck = [(24.5, 56.5), (55.5, 56.5), (54.5, 62.5), (25.5, 62.5)]
    poly(tail_deck, (62, 72, 90), outline, 0.7)
    pygame.draw.line(surf, (156, 172, 196), P(25.5, 57), P(54.5, 57), max(1, round(0.5 * ss)))
    # Предупредительная жёлтая маркировка сервисных люков
    for hx in (28, 30, 50, 52):
        pygame.draw.line(surf, (228, 180, 60), P(hx, 57.6), P(hx - 1, 59), max(1, round(0.5 * ss)))

    # 8. Два главных сопла с горячим голубым свечением (совпадают с точками пламени игры)
    glow_tex = make_soft_glow_alpha(8, (70, 195, 255), max_alpha=85, power=1.8).copy()
    glow_tex = pygame.transform.smoothscale(glow_tex, (16 * ss, 16 * ss))
    for nx in (33.5, 46.5):
        surf.blit(glow_tex, glow_tex.get_rect(center=P(nx, 63)))
        # Корпус сопла
        pygame.draw.rect(surf, (46, 54, 68), (round((nx - 3.2) * ss), round(59 * ss), round(6.4 * ss), round(4.6 * ss)), border_radius=max(1, round(1.2 * ss)))
        pygame.draw.rect(surf, (160, 176, 198), (round((nx - 3.2) * ss), round(59 * ss), round(6.4 * ss), round(4.6 * ss)), width=max(1, round(0.6 * ss)), border_radius=max(1, round(1.2 * ss)))
        pygame.draw.ellipse(surf, (18, 42, 70), (round((nx - 2.5) * ss), round(60.2 * ss), round(5 * ss), round(3.6 * ss)))
        pygame.draw.ellipse(surf, (70, 200, 255), (round((nx - 2.0) * ss), round(60.8 * ss), round(4 * ss), round(2.6 * ss)))
        pygame.draw.ellipse(surf, (215, 252, 255), (round((nx - 1.2) * ss), round(61.3 * ss), round(2.4 * ss), round(1.6 * ss)))

    # 9. Навигационные огни (красный слева, зелёный справа) с мягким ореолом и маячки формирования
    for lx, col in ((9.2, (255, 70, 75)), (70.8, (80, 255, 130))):
        halo = make_soft_glow_alpha(3, col, max_alpha=110, power=1.8)
        halo = pygame.transform.smoothscale(halo, (6 * ss, 6 * ss))
        surf.blit(halo, halo.get_rect(center=P(lx, 60.5)))
        pygame.draw.circle(surf, col, P(lx, 60.5), max(1, round(0.95 * ss)))
        pygame.draw.circle(surf, (255, 255, 255), P(lx - 0.2, 60.3), max(1, round(0.38 * ss)))

    return pygame.transform.smoothscale(surf, (size, size))


_player_ship_hd_sprite: pygame.Surface | None = None


def get_player_ship_hd_sprite() -> pygame.Surface:
    """HD-спрайт корабля игрока (320×320) для превью на станции и сглаженного поворота в бою."""
    global _player_ship_hd_sprite
    if _player_ship_hd_sprite is not None:
        return _player_ship_hd_sprite
    tex = get_texture("ships/player_hd.png")
    if tex is not None:
        _player_ship_hd_sprite = tex
        return tex
    _player_ship_hd_sprite = build_player_ship_hd_sprite(320)
    return _player_ship_hd_sprite


def _point_in_poly(px: float, py: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def build_boss_dreadnought_sprite(canvas_w: int = 512, canvas_h: int = 544) -> pygame.Surface:
    """Реалистичный объёмный линкор-дредноут (мягкое освещение, приглушённый металл и бордо, сглаживание).

    Строится на сетке 256×272 с суперсемплингом 6x (1536×1632) и дополнительным смягчением деталей,
    сохраняется в разрешении 512×544. Никаких чёрных мультяшных контуров: объём создаётся мягкими
    альфа-градиентами света и тени, фасками панелей и текстурой потёртого металла.
    """
    ss = 6
    LW, LH = 256, 272
    w, h = LW * ss, LH * ss
    cx = 128.0

    def P(x: float, y: float) -> tuple[int, int]:
        return (round(x * ss), round(y * ss))

    def sp(pts):
        return [P(x, y) for x, y in pts]

    def mirror(pts):
        return [(2 * cx - x, y) for x, y in pts]

    def new_layer():
        return pygame.Surface((w, h), pygame.SRCALPHA)

    def fill_grad(target, pts, stops, x_min, x_max, alpha=255):
        """Плавный горизонтальный градиент, накладываемый с альфа-блендингом по силуэту панели."""
        layer = new_layer()
        x_a, x_b = round(x_min * ss), round(x_max * ss)
        for x in range(x_a, x_b + 1):
            lx = x / ss
            col = stops[-1][1]
            for i in range(len(stops) - 1):
                x0, c0 = stops[i]
                x1, c1 = stops[i + 1]
                if x0 <= lx <= x1:
                    t = (lx - x0) / max(1e-6, x1 - x0)
                    col = tuple(round(c0[k] + (c1[k] - c0[k]) * t) for k in range(3))
                    break
            pygame.draw.line(layer, (*col, alpha), (x, 0), (x, h))
        m = new_layer()
        pygame.draw.polygon(m, (255, 255, 255, alpha), sp(pts))
        layer.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        target.blit(layer, (0, 0))

    def plate(target, pts, stops, x_min, x_max, shadow_alpha=85, seam_alpha=80):
        """Бронеплита: мягкая падающая тень под ней, металлический градиент и приглушённый шов."""
        # Мягкая тень (размытая вниз по вертикали слоями с низкой альфой) — блендинг, не перезапись
        for dy, a in ((2.4, shadow_alpha // 4), (1.6, shadow_alpha // 3), (0.9, shadow_alpha // 2)):
            sh_l = new_layer()
            pygame.draw.polygon(sh_l, (6, 8, 14, a), sp([(x, y + dy) for x, y in pts]))
            target.blit(sh_l, (0, 0))
        fill_grad(target, pts, stops, x_min, x_max)
        # Мягкий верхний свет и приглушённый нижний шов с альфой (без чёрных линий)
        bevel = new_layer()
        pygame.draw.polygon(bevel, (220, 230, 245, 38), sp(pts), width=max(1, round(0.8 * ss)))
        target.blit(bevel, (0, 0))
        edge = new_layer()
        pygame.draw.lines(edge, (10, 14, 22, seam_alpha), True, sp(pts), max(1, round(0.7 * ss)))
        target.blit(edge, (0, 0))

    # Палитры реалистичного военного металла (приглушённые, без «кислотного» блеска)
    steel_stops = [(84, (38, 44, 56)), (104, (86, 96, 114)), (120, (164, 176, 194)),
                   (132, (130, 142, 160)), (146, (78, 86, 104)), (172, (32, 37, 48))]
    dark_steel = [(60, (30, 35, 46)), (128, (68, 76, 92)), (196, (28, 33, 44))]
    red_stops = [(92, (72, 20, 26)), (108, (132, 36, 42)), (118, (158, 52, 56)),
                 (132, (112, 28, 34)), (150, (62, 16, 22))]
    titanium_stops = [(106, (84, 92, 106)), (122, (192, 202, 214)), (132, (168, 178, 192)), (150, (80, 88, 104))]

    hull_surf = new_layer()

    # 1. Шесть мягко обтекаемых бортовых спонсонов под турели (сливаются с корпусом мягкими тенями)
    mount_offsets = [(-60, -48), (-66, 2), (-58, 52)]
    all_mounts = list(mount_offsets) + [(-lx, ly) for lx, ly in mount_offsets]
    for lx, ly in all_mounts:
        mx, my = cx + lx, 136 + ly
        arm = [(cx + lx * 0.42, my - 5), (mx + lx * 0.1, my - 6), (mx + lx * 0.1, my + 6), (cx + lx * 0.42, my + 5)]
        plate(hull_surf, arm, dark_steel, min(cx + lx * 0.42, mx), max(cx + lx * 0.42, mx), 60, 50)
        pod = [(mx - 11, my - 9), (mx + 11, my - 9), (mx + 12, my + 7), (mx - 12, my + 7)]
        plate(hull_surf, pod, titanium_stops, mx - 12, mx + 12, 90, 75)
        # Тонкая бордовая полоса на торце спонсона (полупрозрачная)
        st = new_layer()
        pygame.draw.rect(st, (138, 38, 44, 210), (round((mx - 8) * ss), round((my - 7) * ss), round(16 * ss), round(2.2 * ss)), border_radius=ss)
        hull_surf.blit(st, (0, 0))

    # 2. Боковые крыльевые плиты кормы с мягкой геометрией и приглушёнными шевронами
    sponson_l = [(90, 184), (58, 196), (46, 226), (58, 238), (98, 234)]
    for wing in (sponson_l, mirror(sponson_l)):
        plate(hull_surf, wing, dark_steel, 44, 212, 100, 80)
    wing_top = [(88, 188), (60, 199), (56, 214), (88, 215)]
    for wing in (wing_top, mirror(wing_top)):
        plate(hull_surf, wing, steel_stops, 54, 202, 50, 55)
    # Приглушённые бордово-серые шевроны вместо яркой «зебры»
    for side in (-1, 1):
        base_x = 60 if side < 0 else 196
        for k in range(3):
            x0 = base_x + side * (k * 6.5)
            st_pts = [(x0, 201 + k), (x0 + side * 4, 200 + k), (x0 + side * 5, 212), (x0 + side * 1.5, 213)]
            cs = new_layer()
            pygame.draw.polygon(cs, (168, 168, 164, 150) if k % 2 == 0 else (126, 32, 38, 190), sp(st_pts))
            hull_surf.blit(cs, (0, 0))

    # 3. Основной фюзеляж — мягкий цилиндрический металл
    hull = [(128, 12), (150, 32), (163, 62), (167, 132), (164, 216), (154, 240), (102, 240), (92, 216), (89, 132), (93, 62), (106, 32)]
    fill_grad(hull_surf, hull, steel_stops, 88, 168, 255)

    # Мягкая боковая виньетка (свет падает слева сверху — низ и правый край мягко затеняются)
    vig = new_layer()
    for y in range(h):
        t = y / max(1, h - 1)
        a = round(95 * (t ** 1.8))
        if a > 0:
            pygame.draw.line(vig, (8, 10, 18, a), (0, y), (w, y))
    for x in range(round(128 * ss), round(170 * ss)):
        t = (x / ss - 128) / 42.0
        a = round(70 * (t ** 1.5))
        if a > 0:
            pygame.draw.line(vig, (8, 10, 18, a), (x, 0), (x, h))
    m_hull = new_layer()
    pygame.draw.polygon(m_hull, (255, 255, 255, 255), sp(hull))
    vig.blit(m_hull, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    hull_surf.blit(vig, (0, 0))

    # 4. Бордовые броневые плиты бортов (приглушённые, с мягким объёмом и панельной нарезкой)
    red_l = [(106, 40), (115, 47), (116, 166), (104, 170), (96, 154), (95, 64)]
    for rp, x0, x1 in ((red_l, 94, 118), (mirror(red_l), 94, 118)):
        plate(hull_surf, rp, red_stops, x0, x1, 90, 90)
        # Продольные панельные швы внутри бордовой плиты (мягкие)
        seams = new_layer()
        for sy in (76, 108, 140):
            pygame.draw.line(seams, (30, 12, 18, 95), P(x0 + 4, sy), P(x1 - 4, sy), max(1, round(0.6 * ss)))
        hull_surf.blit(seams, (0, 0))

    # Носовой обтекатель из матового титана с мягким бликом
    nose = [(128, 12), (148, 31), (143, 46), (113, 46), (108, 31)]
    plate(hull_surf, nose, titanium_stops, 106, 150, 70, 70)
    # Мягкий световой ореол-блик на носовом обтекателе (низкая альфа)
    from .sprites import make_soft_glow_alpha
    hl_g = make_soft_glow_alpha(14, (235, 244, 255), max_alpha=52, power=1.8)
    hl_g = pygame.transform.smoothscale(hl_g, (28 * ss, 28 * ss))
    hl_tmp = new_layer()
    hl_tmp.blit(hl_g, hl_g.get_rect(center=P(123, 30)))
    hl_tmp.blit(m_hull, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    hull_surf.blit(hl_tmp, (0, 0))

    # 5. Центральная тёмная бронекабина-шпангоут с бордовым силовым каналом и окнами мостика
    spine = [(119, 48), (137, 48), (140, 166), (116, 166)]
    plate(hull_surf, spine, [(116, (28, 33, 44)), (128, (64, 72, 88)), (139, (26, 31, 42))], 116, 140, 95, 80)
    conduit = new_layer()
    pygame.draw.line(conduit, (186, 46, 54, 210), P(128, 56), P(128, 160), max(1, round(1.3 * ss)))
    pygame.draw.line(conduit, (245, 120, 125, 110), P(128, 56), P(128, 160), max(1, ss // 2))
    hull_surf.blit(conduit, (0, 0))
    win_l = new_layer()
    for wx in (117, 123, 129, 135, 141):
        pygame.draw.rect(win_l, (110, 205, 235, 220), (round((wx - 1.4) * ss), round(53 * ss), round(2.8 * ss), round(4.2 * ss)), border_radius=max(1, ss // 2))
    hull_surf.blit(win_l, (0, 0))

    # Мягкие швы и ряды мелких заклёпок на корпусе
    seams = new_layer()
    for y_s in (62, 96, 132, 158):
        pygame.draw.line(seams, (14, 18, 26, 80), P(96, y_s), P(160, y_s), max(1, round(0.5 * ss)))
        pygame.draw.line(seams, (215, 226, 240, 40), P(97, y_s + 0.5), P(159, y_s + 0.5), max(1, ss // 2))
    hull_surf.blit(seams, (0, 0))

    # 6. Ребристый блок кормы — приглушённые металлические пластины (не яркие серые полосы)
    rib_block = [(103, 166), (153, 166), (151, 210), (105, 210)]
    plate(hull_surf, rib_block, dark_steel, 103, 153, 90, 80)
    ribs_l = new_layer()
    for i in range(9):
        ry = 168 + i * 4.6
        c_rib = (166, 174, 186) if i % 2 == 0 else (98, 106, 120)
        pygame.draw.rect(ribs_l, (*c_rib, 215), (round(105 * ss), round(ry * ss), round(46 * ss), round(2.5 * ss)), border_radius=max(1, ss // 3))
    hull_surf.blit(ribs_l, (0, 0))
    stripe_l = new_layer()
    pygame.draw.rect(stripe_l, (128, 30, 38, 225), (round(123 * ss), round(166 * ss), round(10 * ss), round(44 * ss)))
    hull_surf.blit(stripe_l, (0, 0))

    # 7. Кормовой силовой блок и 4 утопленных сопла с тусклым реалистичным свечением
    tail_block = [(96, 210), (160, 210), (156, 246), (100, 246)]
    plate(hull_surf, tail_block, steel_stops, 95, 161, 110, 80)
    for nx in (102, 118, 138, 154):
        ny = 244.0
        # Тень раструба и металлическое кольцо
        nozzle = new_layer()
        pygame.draw.ellipse(nozzle, (32, 38, 50, 255), (round((nx - 6.4) * ss), round((ny - 5.2) * ss), round(12.8 * ss), round(11.4 * ss)))
        pygame.draw.ellipse(nozzle, (142, 152, 168, 235), (round((nx - 6.4) * ss), round((ny - 5.2) * ss), round(12.8 * ss), round(11.4 * ss)), width=max(2, ss // 2))
        pygame.draw.ellipse(nozzle, (14, 22, 34, 255), (round((nx - 4.8) * ss), round((ny - 3.6) * ss), round(9.6 * ss), round(8.2 * ss)))
        pygame.draw.ellipse(nozzle, (205, 120, 45, 220), (round((nx - 3.2) * ss), round((ny - 2.4) * ss), round(6.4 * ss), round(5.4 * ss)))
        pygame.draw.ellipse(nozzle, (245, 200, 130, 210), (round((nx - 1.7) * ss), round((ny - 1.2) * ss), round(3.4 * ss), round(2.8 * ss)))
        hull_surf.blit(nozzle, (0, 0))

    # 8. Потёртость металла и микропанели (разбивают «пластиковость» игрушки) — блендинг низких альф
    rng = random.Random(2027)
    weather = new_layer()
    for _ in range(950):
        wx = rng.uniform(46, 210)
        wy = rng.uniform(20, 242)
        wr = rng.uniform(0.4, 2.2)
        col = (210, 220, 235, rng.randint(8, 22)) if rng.random() < 0.45 else (12, 16, 24, rng.randint(10, 26))
        pygame.draw.circle(weather, col, P(wx, wy), max(1, round(wr * ss)))
    weather.blit(m_hull, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    hull_surf.blit(weather, (0, 0))

    # Мягкое сглаживание деталей корпуса: небольшой ресемпл вниз и обратно внутренней заливки для ухода «резкости»
    softened = pygame.transform.smoothscale(hull_surf, (w // 2, h // 2))
    hull_surf = pygame.transform.smoothscale(softened, (w, h))

    # Ходовые огни с мягким рассеянным ореолом (не резкие кружки)
    lights = new_layer()
    for lx, col in ((99.5, (220, 55, 60)), (156.5, (75, 215, 125))):
        g = make_soft_glow_alpha(4, col, max_alpha=90, power=1.8)
        g = pygame.transform.smoothscale(g, (8 * ss, 8 * ss))
        lights.blit(g, g.get_rect(center=P(lx, 34)))
        pygame.draw.circle(lights, (*col, 230), P(lx, 34), max(1, round(1.0 * ss)))
        pygame.draw.circle(lights, (250, 250, 245, 180), P(lx, 34), max(1, round(0.4 * ss)))
    hull_surf.blit(lights, (0, 0))

    # Мягкая тонкая теневая кромка по внешнему контуру (только снаружи, с малой альфой, без мультяшной рамки)
    return pygame.transform.smoothscale(hull_surf, (canvas_w, canvas_h))


def build_boss_drone_sheet(count: int = 8, frame_size: int = 56) -> pygame.Surface:
    """Спрайт-лист круглого дрона-генератора щита: вращающееся внешнее кольцо + фиолетово-голубое ядро."""
    from .sprites import make_soft_glow_alpha

    ss = 3
    sz = frame_size * ss
    frames = []
    for i in range(count):
        s = pygame.Surface((sz, sz), pygame.SRCALPHA)
        c = sz // 2
        # Мягкое фиолетовое гало дрона
        g = make_soft_glow_alpha(24, (175, 85, 255), max_alpha=75, power=1.8)
        g = pygame.transform.smoothscale(g, (48 * ss, 48 * ss))
        s.blit(g, (c - g.get_width() // 2, c - g.get_height() // 2))

        # Внешнее вращающееся кольцо с 6 узловыми сегментами
        ring_r = 21 * ss
        pygame.draw.circle(s, (46, 44, 68), (c, c), ring_r)
        pygame.draw.circle(s, (170, 150, 220), (c, c), ring_r, width=2 * ss)
        rot = (i / count) * math.tau
        for k in range(6):
            a = rot + k * math.tau / 6.0
            x0 = c + math.cos(a) * (ring_r - 1 * ss)
            y0 = c + math.sin(a) * (ring_r - 1 * ss)
            pygame.draw.circle(s, (120, 85, 190), (round(x0), round(y0)), 3 * ss)
            pygame.draw.circle(s, (225, 195, 255), (round(x0), round(y0)), max(1, round(1.4 * ss)))

        # Металлический корпус сферического дрона
        body_r = 13 * ss
        pygame.draw.circle(s, (34, 38, 56), (c, c), body_r)
        pygame.draw.circle(s, (105, 112, 136), (c - 1 * ss, c - 1 * ss), round(body_r * 0.86))
        pygame.draw.circle(s, (16, 20, 32), (c, c), body_r, width=2 * ss)
        # Ядро-генератор (светится ярче в центре цикла)
        pulse = 0.85 + 0.15 * math.sin((i / count) * math.tau)
        core_r = round(7.5 * ss * pulse)
        pygame.draw.circle(s, (165, 55, 255), (c, c), core_r)
        pygame.draw.circle(s, (235, 175, 255), (c, c), max(1, round(core_r * 0.55)))

        frames.append(pygame.transform.smoothscale(s, (frame_size, frame_size)))
    sheet = pygame.Surface((frame_size * count, frame_size), pygame.SRCALPHA)
    for i, fr in enumerate(frames):
        sheet.blit(fr, (i * frame_size, 0))
    return sheet


def get_engine_glow() -> pygame.Surface:
    global _engine_glow
    if _engine_glow is None:
        _engine_glow = get_texture("glows/engine_glow.png", alpha=False) or make_glow_texture(18, (110, 190, 255))
    return _engine_glow


def get_bolt_sprite(angle_deg: float) -> pygame.Surface:
    """Энергетический лазерный болт с ореолом (аддитивный блендинг)."""
    global _bolt_base
    if _bolt_base is None:
        _bolt_base = get_texture("projectiles/bolt_player.png", alpha=False)
    if _bolt_base is None:
        ss = 4
        w, h = 18, 30
        base = pygame.Surface((w * ss, h * ss))
        base.fill((0, 0, 0))
        # Компактный снаряд реального масштаба относительно истребителя: яркий стержень и тонкий ореол
        layers = [
            (13, 27, (28, 5, 1)),
            (10, 24, (72, 13, 3)),
            (7, 20, (165, 32, 8)),
            (4.6, 16, (245, 78, 20)),
            (2.8, 12, (255, 165, 65)),
            (1.8, 9, (255, 246, 215)),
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


def get_enemy_light_sprite() -> pygame.Surface:
    """Лёгкий вражеский истребитель по референсу `example/example_enemy_light.png`.

    Палитра и силуэт повторяют референс: узкий длинный серый корпус, красные силовые рельсы
    и задние крылья-стабилизаторы, квадратный стальной нос в цвет корпуса и тёмный хвостовой блок сопла. Прозрачный фон,
    нос направлен вверх (как у спрайта игрока), поворот выполняется при отрисовке.
    Размер холста: 64x96, центр вращения — (32, 48), сопло находится на y=82.
    """
    global _enemy_ship_sprite
    if _enemy_ship_sprite is not None:
        return _enemy_ship_sprite
    tex = get_texture("ships/enemy_light.png")
    if tex is not None:
        _enemy_ship_sprite = tex
        return tex

    ss = 3
    w, h = 64, 96
    surf = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)

    def sc(pts):
        return [(round(x * ss), round(y * ss)) for x, y in pts]

    def mirror(pts):
        return [(w - x, y) for x, y in pts]

    outline = (22, 20, 28)
    # Квадратный плоский нос без белого конуса — переходит в ширину корпуса
    hull_poly = [(28, 8), (36, 8), (38.5, 13), (39, 56), (36, 78), (28, 78), (25, 56), (25.5, 13)]

    # Дальние тёмные контуры крыльев и пушечных гондол
    fin_l = [(25, 62), (13, 69), (10, 53), (14, 42), (19, 55)]
    fin_r = mirror(fin_l)
    for fin in (fin_l, fin_r):
        pygame.draw.polygon(surf, (52, 18, 26), sc(fin))
        pygame.draw.polygon(surf, outline, sc(fin), width=ss)

    # Алая светлая панель на внешней грани крыла (стилистика красных рельсов референса)
    for side_s in (1, -1):
        pts = [(32 + side_s * (32 - x), y) for x, y in [(14, 62), (12, 53), (15, 46), (18, 58)]]
        pygame.draw.polygon(surf, (216, 38, 48), sc(pts))

    # Боковые стволы в коротких металлических гондолах на крыльях
    for bx in (15.5, 48.5):
        pygame.draw.rect(surf, (54, 60, 72), (round((bx - 2.5) * ss), 45 * ss, round(5 * ss), 23 * ss), border_radius=ss)
        pygame.draw.rect(surf, (126, 136, 150), (round((bx - 1.4) * ss), 45 * ss, max(ss, round(2.2 * ss)), 21 * ss))
        pygame.draw.rect(surf, (24, 27, 35), (round((bx - 2) * ss), 42 * ss, round(4 * ss), round(4.5 * ss)), border_radius=ss)

    # Поперечный тёмный силовой блок хвоста
    tail_block = [(20, 69), (44, 69), (42, 81), (22, 81)]
    pygame.draw.polygon(surf, (42, 47, 58), sc(tail_block))
    pygame.draw.polygon(surf, outline, sc(tail_block), width=ss)
    pygame.draw.line(surf, (128, 138, 152), (23 * ss, 71 * ss), (41 * ss, 71 * ss), ss)

    # Цилиндрический металлический фюзеляж с направленным освещением и маской силуэта
    hull_layer = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    for x in range(23 * ss, 41 * ss):
        lx = x / ss
        highlight = math.exp(-((lx - 29.5) ** 2) / 8.0)
        shade = 0.50 + 0.48 * highlight
        col = (round(205 * shade), round(212 * shade), round(222 * shade), 255)
        pygame.draw.line(hull_layer, col, (x, 8 * ss), (x, 80 * ss))
    mask = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), sc(hull_poly))
    hull_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(hull_layer, (0, 0))

    # Плоская стальная лицевая плита носа в тон корпусу — без белого конуса и без резкой отдельной границы
    nose_plate = [(27.5, 9), (36.5, 9), (37.4, 22), (26.6, 22)]
    pygame.draw.polygon(surf, (112, 122, 138), sc(nose_plate))
    pygame.draw.line(surf, (176, 186, 200), (28.5 * ss, 10.2 * ss), (35.5 * ss, 10.2 * ss), ss)

    # Тёмно-серые центральные бронеплиты перетекают прямо в носовую плиту (плоский верх)
    spine = [(28.5, 14.5), (35.5, 14.5), (35.5, 67), (32, 72), (28.5, 67)]
    pygame.draw.polygon(surf, (74, 80, 92), sc(spine))
    pygame.draw.polygon(surf, (38, 42, 52), sc(spine), width=ss)
    pygame.draw.line(surf, (158, 168, 182), (30.2 * ss, 15.5 * ss), (30.2 * ss, 65 * ss), ss)
    for py in (28, 38, 51, 63):
        pygame.draw.line(surf, (42, 46, 56), (28.5 * ss, py * ss), (35.5 * ss, py * ss), ss)

    # Красные бронированные рельсы доходят до квадратных углов носа и связывают его с корпусом
    rail_l = [(25.8, 11.5), (28.6, 12.5), (28.2, 67), (25.2, 61)]
    rail_r = mirror(rail_l)
    for rail in (rail_l, rail_r):
        pygame.draw.polygon(surf, (204, 32, 42), sc(rail))
        pygame.draw.polygon(surf, (104, 20, 28), sc(rail), width=max(1, round(ss * 0.8)))

    # Красный визор/сенсор на плоском носу
    visor = [(32, 18.5), (34.6, 22.5), (32, 24.5), (29.4, 22.5)]
    pygame.draw.polygon(surf, (255, 66, 72), sc(visor))
    pygame.draw.circle(surf, (255, 200, 190), (31 * ss, 26 * ss), max(1, ss // 2))

    # Обводка фюзеляжа и сопло с горячим внутренним контуром
    pygame.draw.polygon(surf, outline, sc(hull_poly), width=ss)
    pygame.draw.rect(surf, (32, 36, 45), (26 * ss, 78 * ss, 12 * ss, 6 * ss), border_radius=ss)
    pygame.draw.rect(surf, (140, 150, 164), (26 * ss, 78 * ss, 12 * ss, 2 * ss))
    pygame.draw.circle(surf, (255, 176, 48), (32 * ss, 83 * ss), round(3.5 * ss))

    _enemy_ship_sprite = pygame.transform.smoothscale(surf, (w, h))
    return _enemy_ship_sprite


def get_enemy_frigate_sprite() -> pygame.Surface:
    """Тяжёлый штурмовой фрегат по `example/example_enemy_fregat.png` (прозрачный фон, нос вверх).

    Холст 128x136, центр (64, 68). Широкие красно-чёрные крылья с белыми полосами,
    два серых дорсальных двигателя/шпора с красными огнями и тяжёлый центральный бронекорпус.
    """
    global _frigate_ship_sprite
    if _frigate_ship_sprite is not None:
        return _frigate_ship_sprite
    tex = get_texture("ships/enemy_frigate.png")
    if tex is not None:
        _frigate_ship_sprite = tex
        return tex

    ss = 3
    w, h = 128, 136
    surf = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    outline = (18, 20, 28)

    def sc(seq):
        return [(round(x * ss), round(y * ss)) for x, y in seq]

    def mirror(seq):
        return [(w - x, y) for x, y in seq]

    def poly(seq, fill, border=outline, bw: float = 1.8):
        pygame.draw.polygon(surf, fill, sc(seq))
        if border is not None and bw > 0:
            pygame.draw.polygon(surf, border, sc(seq), width=max(1, round(bw * ss)))

    # Широкие тяжёлые крылья (тёмная броневая основа + красные плиты)
    wing_l = [(58, 22), (32, 27), (12, 66), (4, 108), (26, 105), (54, 88)]
    wing_r = mirror(wing_l)
    for wing in (wing_l, wing_r):
        poly(wing, (48, 53, 62))

    red_wing_l = [(51, 31), (31, 36), (16, 74), (11, 101), (26, 99), (49, 84)]
    for wing in (red_wing_l, mirror(red_wing_l)):
        poly(wing, (198, 30, 42), (88, 16, 26), 1.2)

    # Белые опознавательные полосы на внешних красных крыльях (признак референса)
    for stripe in (
        [(19, 73), (23, 70), (19, 95), (15, 97)],
        [(26, 68), (29.5, 66), (25.5, 92), (22, 94)],
    ):
        for seq in (stripe, mirror(stripe)):
            poly(seq, (232, 236, 242), None, 0)

    # Чёрные броне-вставки ближе к корпусу и верхние аэродинамические рогульки
    for inner in (
        [(50, 28), (42, 34), (29, 76), (34, 86), (50, 78)],
        mirror([(50, 28), (42, 34), (29, 76), (34, 86), (50, 78)]),
    ):
        poly(inner, (38, 42, 50), (20, 23, 30), 1.0)

    # Два серых продольных двигателя-шпора с красной кромкой и сигнальными огнями
    for spine_l in (
        [(45, 12), (56, 12), (57, 74), (43, 74)],
        mirror([(45, 12), (56, 12), (57, 74), (43, 74)]),
    ):
        poly(spine_l, (72, 78, 90), outline, 1.8)
    # Светлые грани цилиндрических шпор
    poly([(47, 15), (51, 15), (51.5, 70), (46, 70)], (150, 158, 172), None, 0)
    poly(mirror([(47, 15), (51, 15), (51.5, 70), (46, 70)]), (138, 146, 160), None, 0)
    poly([(44.5, 15), (47, 15), (46, 71), (43.5, 71)], (210, 36, 46), None, 0)
    poly(mirror([(44.5, 15), (47, 15), (46, 71), (43.5, 71)]), (210, 36, 46), None, 0)
    for lx, ly in ((45, 18), (45, 25), (83, 18), (83, 25)):
        pygame.draw.circle(surf, (255, 70, 75), (round(lx * ss), round(ly * ss)), round(1.8 * ss))

    # Центральный тяжёлый корпус с металлическим объёмом
    hull = [(64, 14), (74, 25), (78, 88), (71, 113), (57, 113), (50, 88), (54, 25)]
    hull_layer = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    for x in range(48 * ss, 80 * ss):
        lx = x / ss
        hi = math.exp(-((lx - 61.0) ** 2) / 16.0)
        shade = 0.50 + 0.50 * hi
        pygame.draw.line(hull_layer, (round(208 * shade), round(214 * shade), round(224 * shade), 255),
                         (x, 12 * ss), (x, 115 * ss))
    mask = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), sc(hull))
    hull_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(hull_layer, (0, 0))
    pygame.draw.polygon(surf, outline, sc(hull), width=2 * ss)

    # Тёмная центральная бронеплита и красный рубец
    poly([(64, 28), (69, 35), (70, 86), (64, 96), (58, 86), (59, 35)], (52, 57, 68), (28, 31, 40), 1.2)
    poly([(62.4, 33), (65.6, 33), (65.6, 86), (62.4, 86)], (196, 34, 44), None, 0)
    for py in (44, 58, 72):
        pygame.draw.line(surf, (115, 124, 138), (59.5 * ss, py * ss), (68.5 * ss, py * ss), ss)

    # Красный визор в тёмной кабине
    poly([(58, 24), (64, 21), (70, 24), (68, 29), (60, 29)], (28, 30, 38), outline, 1.0)
    poly([(60.5, 24.5), (67.5, 24.5), (66, 27), (62, 27)], (245, 55, 65), None, 0)

    # Тяжёлый хвостовой силовой блок с тремя соплами
    poly([(47, 101), (81, 101), (79, 121), (49, 121)], (44, 49, 58), outline, 1.8)
    for nx, ny in ((54, 118), (64, 122), (74, 118)):
        pygame.draw.circle(surf, (22, 25, 32), (nx * ss, ny * ss), round(4.5 * ss))
        pygame.draw.circle(surf, (145, 155, 170), (nx * ss, ny * ss), round(4.5 * ss), width=ss)
        pygame.draw.circle(surf, (255, 175, 48), (nx * ss, ny * ss), round(2.6 * ss))

    # Тёмные дверцы ракетных шахт на нижних крыльях (подсветятся при фазе ракет)
    for bay in ((31, 82, 9, 12), (88, 82, 9, 12)):
        pygame.draw.rect(surf, (24, 26, 34), (bay[0] * ss, bay[1] * ss, bay[2] * ss, bay[3] * ss), border_radius=ss)

    _frigate_ship_sprite = pygame.transform.smoothscale(surf, (w, h))
    return _frigate_ship_sprite


def get_frigate_turret_sprite() -> pygame.Surface:
    """Бортовая турель фрегата: квадрат 40x40, центр поворота (20, 20), дула смотрят вверх."""
    global _frigate_turret_sprite
    if _frigate_turret_sprite is not None:
        return _frigate_turret_sprite
    tex = get_texture("ships/frigate_turret.png")
    if tex is not None:
        _frigate_turret_sprite = tex
        return tex
    ss = 3
    size = 40
    surf = pygame.Surface((size * ss, size * ss), pygame.SRCALPHA)
    c = 20 * ss
    for bx in (-3.4, 3.4):
        pygame.draw.rect(surf, (20, 24, 32), (round(c + (bx - 2.3) * ss), 1 * ss, round(4.6 * ss), 20 * ss), border_radius=ss)
        pygame.draw.rect(surf, (190, 200, 216), (round(c + (bx - 1.2) * ss), 2 * ss, round(2.4 * ss), 18 * ss))
        pygame.draw.rect(surf, (58, 65, 78), (round(c + (bx - 2.6) * ss), 1 * ss, round(5.2 * ss), 3 * ss))
    pygame.draw.circle(surf, (32, 37, 47), (c, c), 9 * ss)
    pygame.draw.circle(surf, (132, 142, 158), (c, c), 9 * ss, width=ss)
    pygame.draw.circle(surf, (92, 30, 36), (c, c), 5 * ss)
    pygame.draw.circle(surf, (240, 60, 65), (c, c), 2 * ss)
    _frigate_turret_sprite = pygame.transform.smoothscale(surf, (size, size))
    return _frigate_turret_sprite


def get_soldier_sprite(facing_left: bool = False) -> pygame.Surface:
    """Тело солдата без выступающего ствола (ствол рисуется отдельным спрайтом в его руках)."""
    if facing_left in _soldier_sprites:
        return _soldier_sprites[facing_left]
    tex = get_texture("units/soldier_left.png" if facing_left else "units/soldier_body.png")
    if tex is not None:
        _soldier_sprites[facing_left] = tex
        return tex



    img = None
    asset_path = resource_dir() / "assets" / "sprites" / "soldier_trooper.png"
    try:
        if asset_path.exists():
            raw = pygame.image.load(str(asset_path)).convert_alpha()
            bw = max(20, round(raw.get_width() * 49 / raw.get_height()))
            img = pygame.transform.smoothscale(raw, (bw, 49))
    except pygame.error:
        img = None

    if img is None:
        surf = pygame.Surface((30 * 3, 49 * 3), pygame.SRCALPHA)
        s = 3
        pygame.draw.circle(surf, (45, 50, 60), (14 * s, 10 * s), 7 * s)
        pygame.draw.rect(surf, (110, 195, 235), (8 * s, 6 * s, 12 * s, 3 * s))
        pygame.draw.polygon(surf, (55, 62, 74), [(7 * s, 17 * s), (21 * s, 17 * s), (23 * s, 33 * s), (5 * s, 33 * s)])
        pygame.draw.polygon(surf, (78, 130, 225), [(6 * s, 26 * s), (13 * s, 27 * s), (10 * s, 39 * s), (3 * s, 36 * s)])
        pygame.draw.line(surf, (24, 28, 36), (7 * s, 32 * s), (5 * s, 46 * s), 4 * s)
        pygame.draw.line(surf, (24, 28, 36), (20 * s, 32 * s), (22 * s, 46 * s), 4 * s)
        img = pygame.transform.smoothscale(surf, (30, 49))

    if facing_left:
        img = pygame.transform.flip(img, True, False)
    _soldier_sprites[facing_left] = img
    return img


_soldier_rifle_sprite: pygame.Surface | None = None


def get_soldier_rifle_sprite() -> pygame.Surface:
    """Винтовка солдата отдельным спрайтом (ствол смотрит вправо, крутится у точки хвата рукой)."""
    global _soldier_rifle_sprite
    if _soldier_rifle_sprite is not None:
        return _soldier_rifle_sprite
    tex = get_texture("units/soldier_rifle.png")
    if tex is not None:
        _soldier_rifle_sprite = tex
        return tex


    img = None
    asset_path = resource_dir() / "assets" / "sprites" / "soldier_rifle.png"
    try:
        if asset_path.exists():
            raw = pygame.image.load(str(asset_path)).convert_alpha()
            rh = max(6, round(24 * raw.get_height() / max(1, raw.get_width())))
            img = pygame.transform.smoothscale(raw, (24, rh))
    except pygame.error:
        img = None

    if img is None:
        surf = pygame.Surface((24 * 3, 7 * 3), pygame.SRCALPHA)
        pygame.draw.rect(surf, (38, 43, 52), (2 * 3, 2 * 3, 21 * 3, 3 * 3))
        pygame.draw.rect(surf, (115, 125, 140), (4 * 3, 2 * 3, 16 * 3, 1 * 3))
        img = pygame.transform.smoothscale(surf, (24, 7))

    _soldier_rifle_sprite = img
    return img


def get_enemy_bolt_sprite(angle_deg: float) -> pygame.Surface:
    """Красно-малиновый плазменный снаряд врага (визуально отличается от оранжевого огня игрока)."""
    global _enemy_bolt_base
    if _enemy_bolt_base is None:
        _enemy_bolt_base = get_texture("projectiles/bolt_enemy.png", alpha=False)
    if _enemy_bolt_base is None:
        ss = 3
        w, h = 22, 34
        base = pygame.Surface((w * ss, h * ss))
        base.fill((0, 0, 0))
        layers = [
            (20, 31, (34, 2, 12)),
            (16, 26, (85, 8, 34)),
            (12, 22, (175, 20, 72)),
            (8, 17, (255, 45, 95)),
            (5, 12, (255, 135, 160)),
            (3, 8, (255, 235, 240)),
        ]
        for bw, bh, color in layers:
            rect = pygame.Rect(0, 0, round(bw * ss), round(bh * ss))
            rect.center = (w * ss // 2, 15 * ss)
            pygame.draw.ellipse(base, color, rect)
        _enemy_bolt_base = pygame.transform.smoothscale(base, (w, h))

    key = round(angle_deg / 5) * 5
    if key not in _enemy_bolt_rot_cache:
        _enemy_bolt_rot_cache[key] = pygame.transform.rotozoom(_enemy_bolt_base, -key - 90, 1.0)
    return _enemy_bolt_rot_cache[key]


def get_buff_sprite() -> pygame.Surface:
    """Иконка скорострельности: шестигранный бейдж с тремя летящими вверх пулями."""
    global _buff_sprite
    if _buff_sprite is not None:
        return _buff_sprite
    tex = get_texture("buffs/buff_fire_rate.png")
    if tex is not None:
        _buff_sprite = tex
        return tex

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
        _buff_glow = get_texture("glows/buff_glow.png", alpha=False) or make_glow_texture(34, (255, 175, 35))
    return _buff_glow


def get_heal_buff_sprite() -> pygame.Surface:
    """Иконка баффа лечения (+15 HP): зелёный шестигранный бейдж с медицинским крестом."""
    global _heal_buff_sprite
    if _heal_buff_sprite is not None:
        return _heal_buff_sprite
    tex = get_texture("buffs/buff_heal.png")
    if tex is not None:
        _heal_buff_sprite = tex
        return tex

    ss = 3
    box = 56
    cx = cy = box / 2
    surf = pygame.Surface((box * ss, box * ss), pygame.SRCALPHA)

    def hex_pts(r):
        return [
            (cx + math.cos(math.radians(60 * i - 30)) * r, cy + math.sin(math.radians(60 * i - 30)) * r)
            for i in range(6)
        ]

    # Зелёная рамка и тёмно-зелёная панель
    pygame.draw.polygon(surf, (90, 245, 135), _scaled(hex_pts(21), ss))
    pygame.draw.polygon(surf, (22, 92, 48), _scaled(hex_pts(21), ss), width=ss)
    pygame.draw.polygon(surf, (18, 44, 32), _scaled(hex_pts(17.5), ss))
    pygame.draw.polygon(surf, (48, 145, 82), _scaled(hex_pts(17.5), ss), width=ss)
    inner_hex = hex_pts(17.5)
    for a, b in ((inner_hex[4], inner_hex[5]), (inner_hex[5], inner_hex[0])):
        pygame.draw.line(surf, (185, 255, 205), _scaled([a], ss)[0], _scaled([b], ss)[0], ss)

    # Медицинский крест с тёмной обводкой и светлым центром
    v_rect = pygame.Rect(round((cx - 4.8) * ss), round((cy - 12.5) * ss), round(9.6 * ss), round(25 * ss))
    h_rect = pygame.Rect(round((cx - 12.5) * ss), round((cy - 4.8) * ss), round(25 * ss), round(9.6 * ss))
    outline_pad = round(1.6 * ss)
    v_out = v_rect.inflate(outline_pad * 2, outline_pad * 2)
    h_out = h_rect.inflate(outline_pad * 2, outline_pad * 2)
    pygame.draw.rect(surf, (10, 32, 20), v_out, border_radius=round(2 * ss))
    pygame.draw.rect(surf, (10, 32, 20), h_out, border_radius=round(2 * ss))
    pygame.draw.rect(surf, (225, 255, 234), v_rect, border_radius=round(1.5 * ss))
    pygame.draw.rect(surf, (225, 255, 234), h_rect, border_radius=round(1.5 * ss))
    hl_v = pygame.Rect(v_rect.x + ss, v_rect.y + ss, max(ss, v_rect.width // 3), v_rect.height - 2 * ss)
    pygame.draw.rect(surf, (255, 255, 255), hl_v)

    _heal_buff_sprite = pygame.transform.smoothscale(surf, (box, box))
    return _heal_buff_sprite


def get_heal_buff_glow() -> pygame.Surface:
    global _heal_buff_glow
    if _heal_buff_glow is None:
        _heal_buff_glow = get_texture("glows/buff_heal_glow.png", alpha=False) or make_glow_texture(34, (45, 235, 110))
    return _heal_buff_glow


_player_rocket_sprite: pygame.Surface | None = None


def get_player_rocket_sprite() -> pygame.Surface:
    """Спрайт фиолетовой ракеты игрока носом вверх (32x42, центр (16, 21))."""
    global _player_rocket_sprite
    if _player_rocket_sprite is not None:
        return _player_rocket_sprite
    tex = get_texture("projectiles/rocket_player.png")
    if tex is not None:
        _player_rocket_sprite = tex
        return tex

    surf = pygame.Surface((32, 42), pygame.SRCALPHA)
    for fin in ([(11, 25), (5, 32), (11, 30)], [(21, 25), (27, 32), (21, 30)]):
        pygame.draw.polygon(surf, (152, 70, 225), fin)
    pygame.draw.rect(surf, (205, 190, 240), (10, 11, 12, 20), border_radius=2)
    pygame.draw.rect(surf, (244, 238, 255), (12, 12, 4, 18))
    pygame.draw.polygon(surf, (190, 82, 255), [(16, 4), (22, 13), (10, 13)])
    pygame.draw.rect(surf, (135, 50, 215), (10, 24, 12, 3))
    _player_rocket_sprite = surf
    return surf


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
