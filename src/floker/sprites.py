"""Процедурная генерация качественных спрайтов с суперсемплингом и свечением."""

import math
import random

import pygame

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

    from pathlib import Path

    img = None
    asset_path = Path(__file__).resolve().parents[2] / "assets" / "sprites" / "soldier_trooper.png"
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
    from pathlib import Path

    img = None
    asset_path = Path(__file__).resolve().parents[2] / "assets" / "sprites" / "soldier_rifle.png"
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
