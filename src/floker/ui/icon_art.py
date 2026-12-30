"""Детализированные векторные иконки апгрейдов (урон, ремонт, ракета, отряд) в логической сетке 48×48."""

from __future__ import annotations

import math

import pygame

_SS = 4
_DARK = (16, 23, 36)


class IconCanvas:
    """Холст иконки с суперсемплингом и вспомогательными методами локальных координат."""

    def __init__(self) -> None:
        side = 48 * _SS
        self.surf = pygame.Surface((side, side), pygame.SRCALPHA)
        self.size = side

    def p(self, x: float, y: float) -> tuple[int, int]:
        return (round(x * _SS), round(y * _SS))

    def pts(self, seq) -> list[tuple[int, int]]:
        return [self.p(x, y) for x, y in seq]

    def poly(self, seq, fill, outline=_DARK, width: float = 1.8, target=None) -> None:
        s = target if target is not None else self.surf
        pygame.draw.polygon(s, fill, self.pts(seq))
        if outline is not None and width > 0:
            pygame.draw.polygon(s, outline, self.pts(seq), width=max(1, round(width * _SS)))

    def line(self, a, b, col, w: float) -> None:
        pygame.draw.line(self.surf, col, self.p(*a), self.p(*b), max(1, round(w * _SS)))

    def circ(self, cx: float, cy: float, r: float, col, width: float = 0) -> None:
        pygame.draw.circle(self.surf, col, self.p(cx, cy), max(1, round(r * _SS)), width=max(1, round(width * _SS)) if width else 0)

    def rbox(self, x: float, y: float, w: float, h: float, fill, outline=_DARK, width: float = 1.8, radius: float = 2.0, target=None) -> None:
        s = target if target is not None else self.surf
        rect = pygame.Rect(round(x * _SS), round(y * _SS), round(w * _SS), round(h * _SS))
        pygame.draw.rect(s, fill, rect, border_radius=max(1, round(radius * _SS)))
        if outline is not None and width > 0:
            pygame.draw.rect(s, outline, rect, width=max(1, round(width * _SS)), border_radius=max(1, round(radius * _SS)))




def _local_transform(ox: float, oy: float, angle_deg: float):
    a = math.radians(angle_deg)
    ex, ey = math.cos(a), math.sin(a)
    nx, ny = -math.sin(a), math.cos(a)

    def T(u: float, v: float) -> tuple[float, float]:
        return (ox + u * ex + v * nx, oy + u * ey + v * ny)

    return T


def _gradient_box(size: tuple[int, int], rect_xywh: tuple[int, int, int, int], stops: list[tuple[int, int, int]]) -> pygame.Surface:
    """Горизонтальные цветные полосы для цилиндрического металлического блика."""
    surf = pygame.Surface(size, pygame.SRCALPHA)
    x0, y0, w, h = rect_xywh
    n = max(1, len(stops) - 1)
    for i in range(w):
        t = i / max(1, w - 1)
        pos = t * n
        seg = min(n - 1, int(pos)) if n > 0 else 0
        lt = pos - seg if n > 0 else 0.0
        c1, c2 = stops[seg], stops[min(seg + 1, len(stops) - 1)]
        col = tuple(round(a + (b - a) * lt) for a, b in zip(c1, c2))
        pygame.draw.line(surf, (*col, 255), (x0 + i, y0), (x0 + i, y0 + h))
    return surf


def draw_station_skill_icon(key: str, size: int = 96) -> pygame.Surface:
    """Крупные смысловые иконки пяти навыков Космической станции (рисуются с 4x суперсемплингом)."""
    ic = IconCanvas()

    if key == "st_hp":
        # Щит с истребителем и зелёным крестом — «здоровье корабля»
        shield = [(24, 3), (41, 9), (38, 27), (24, 43), (10, 27), (7, 9)]
        ic.poly(shield, (28, 118, 76), (14, 25, 24), 2.4)
        ic.poly([(24, 7), (36.5, 11.5), (34, 25), (24, 38), (14, 25), (11.5, 11.5)], (60, 186, 116), (155, 255, 190), 1.0)
        # Маленький истребитель внутри щита
        ship = [(24, 10), (29, 20), (34, 27), (28, 26), (27, 31), (21, 31), (20, 26), (14, 27), (19, 20)]
        ic.poly(ship, (230, 242, 255), (20, 48, 36), 1.4)
        # Зелёно-белый крест в левом нижнем углу щита на медальоне
        ic.circ(35, 35, 8.5, (20, 90, 58))
        ic.circ(35, 35, 8.5, (14, 25, 24), 1.8)
        ic.rbox(32.8, 29.5, 4.4, 11, (235, 255, 240), None, 0, 1.0)
        ic.rbox(29.5, 32.8, 11, 4.4, (235, 255, 240), None, 0, 1.0)

    elif key == "st_speed":
        # Истребитель в потоке и два мощных шеврона скорости
        for y in (13, 24, 35):
            ic.line((3, y), (12, y), (110, 210, 255), 3.0)
        left = [(16, 10), (27, 24), (16, 38), (22, 24)]
        right = [(27, 10), (39, 24), (27, 38), (33, 24)]
        ic.poly(left, (56, 152, 235), (16, 23, 36), 2.2)
        ic.poly(right, (140, 236, 255), (16, 23, 36), 2.2)

    elif key == "st_bullet":
        # Три мощных снаряда с длинными яркими трассами скорости
        for idx, y in enumerate((12, 24, 36)):
            ln = 30 if idx == 1 else 25
            x0 = 42 - ln
            ic.line((3, y), (x0 - 2, y), (90, 190, 255), 2.8)
            body = [(x0, y - 4.2), (34, y - 4.2), (42, y), (34, y + 4.2), (x0, y + 4.2)]
            ic.poly(body, (255, 202, 70) if idx == 1 else (145, 228, 255), (16, 23, 36), 1.8)
            ic.line((x0 + 3, y - 1.5), (32, y - 1.5), (255, 250, 225), 1.4)

    elif key == "st_dash_cd":
        # Секундомер/таймер перезарядки с молнией — «быстрый КД дэша»
        ic.circ(23, 25, 17.5, (24, 62, 92))
        ic.circ(23, 25, 17.5, (95, 210, 255), 3.2)
        ic.circ(23, 25, 14.0, (32, 92, 134), 1.2)
        # Кнопка секундомера сверху
        ic.rbox(19, 2, 8, 5, (140, 225, 255), (16, 23, 36), 1.6, 1.2)
        ic.line((23, 4), (23, 8), (200, 245, 255), 2.5)
        # Стрелка таймера
        ic.line((23, 25), (23, 14), (230, 250, 255), 2.4)
        ic.line((23, 25), (30, 28), (160, 230, 255), 2.0)
        # Яркая молния в центре (быстрый дэш)
        bolt = [(25, 11), (15, 26), (22.5, 26), (20.5, 38), (32, 22), (24.5, 22)]
        ic.poly(bolt, (255, 214, 70), (16, 23, 36), 1.8)

    elif key == "st_dash_range":
        # Корабль, летящий по длинной траектории между двумя метками — «дальность рывка»
        # Линия дальности с засечками слева и справа
        ic.line((6, 35), (42, 35), (255, 205, 95), 3.0)
        ic.line((6, 30), (6, 40), (255, 205, 95), 3.0)
        ic.line((42, 30), (42, 40), (255, 205, 95), 3.0)
        # Наконечник стрелки дальности
        ic.poly([(34, 30), (44, 35), (34, 40)], (255, 205, 95), None, 0)
        # Дуга рывка и струи позади корабля
        for y in (18, 24, 30):
            ic.line((5, y), (15, y), (170, 140, 255), 2.6)
        ic.poly([(24, 22), (29, 14), (34, 22), (38, 24), (29, 25), (20, 24)], (120, 220, 255), (16, 23, 36), 1.6)
        # Призрачный след дэша
        ghost = [(13, 16), (17, 11), (21, 16), (13, 17)]
        ic.poly(ghost, (185, 155, 255), None, 0)
        ic.poly([(36, 17), (43, 9), (40, 18)], (255, 230, 140), (16, 23, 36), 1.0)

    return pygame.transform.smoothscale(ic.surf, (size, size))


def draw_damage_icon(ic: IconCanvas) -> pygame.Surface:
    """Крупный бронебойный снаряд на фоне яркого симметричного взрыва — сразу читается как «урон»."""
    s = ic.surf

    # Двухслойная взрывная звезда (12 лучей равномерно по 360° — полная симметрия вокруг снаряда)
    outer = []
    inner = []
    cx, cy = 24.0, 24.5
    for i in range(24):
        a = math.radians(-90 + i * (360.0 / 24))
        r1 = 22.4 if i % 2 == 0 else 14.6
        r2 = 16.2 if i % 2 == 0 else 10.8
        outer.append((cx + math.cos(a) * r1, cy + math.sin(a) * r1))
        inner.append((cx + math.cos(a) * r2, cy + math.sin(a) * r2))
    ic.poly(outer, (232, 68, 34), _DARK, 1.6)
    ic.poly(inner, (255, 176, 48), None, 0)

    # Корпус тяжёлого снаряда (латунная гильза + острый стальной оживальной наконечник)
    shell_poly = [(17.5, 38.5), (17.5, 21.0), (20.5, 13.5), (24, 6.5), (27.5, 13.5), (30.5, 21.0), (30.5, 38.5)]
    mask_surf = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    pygame.draw.polygon(mask_surf, (255, 255, 255, 255), ic.pts(shell_poly))

    grad = _gradient_box(
        (ic.size, ic.size),
        (round(16 * _SS), 0, round(16 * _SS), ic.size),
        [(92, 58, 22), (206, 152, 56), (255, 232, 140), (222, 168, 66), (120, 78, 28)],
    )
    grad.blit(mask_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    dark_a = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    dark_a.fill((*_DARK, 255))
    dark_a.blit(mask_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    ic.surf.blit(dark_a, (round(1.8 * _SS), 0))
    ic.surf.blit(dark_a, (round(-1.8 * _SS), 0))
    ic.surf.blit(dark_a, (0, round(1.8 * _SS)))
    ic.surf.blit(dark_a, (0, round(-1.8 * _SS)))
    for k in range(8):
        ang = math.tau * k / 8
        off = (round(math.cos(ang) * 1.8 * _SS), round(math.sin(ang) * 1.8 * _SS))
        ic.surf.blit(dark_a, off)
    ic.surf.blit(grad, (0, 0))

    # Медный/стальной оживальный наконечник поверх корпуса с чётким обтюратором
    tip_poly = [(17.9, 20.5), (20.7, 13.2), (24, 7.2), (27.3, 13.2), (30.1, 20.5)]
    ic.poly(tip_poly, (218, 86, 52), _DARK, 1.5)
    ic.poly([(19.2, 19.2), (21.4, 13.6), (23.4, 9.6), (22.6, 19.2)], (255, 172, 120), None, 0)
    # Бронебойный наконечник-заборник (тёмный острый колпачок)
    ic.poly([(24, 7.2), (26.2, 11.5), (21.8, 11.5)], (64, 70, 82), None, 0)

    # Поясок обтюрации и донный ободок гильзы
    ic.rbox(17.2, 19.8, 13.6, 2.6, (166, 114, 38), _DARK, 1.1, 0.6)
    ic.rbox(16.2, 36.6, 15.6, 4.2, (184, 130, 44), _DARK, 1.6, 1.0)
    ic.line((18, 38.2), (30, 38.2), (255, 222, 120), 1.1)
    return s


def draw_repair_icon(ic: IconCanvas) -> pygame.Surface:
    """Настоящий комбинированный гаечный ключ (открытый зев + кольцо) и зелёный крест ремонта."""
    s = ic.surf
    T = _local_transform(25.5, 26.0, -45.0)

    # 1. Единый силуэт ключа на маске: кольцо + рукоять + рожковая головка с параллельными губками
    jaw_body_local = [
        (-13.0, 2.6), (9.8, 2.6), (13.2, 6.3), (19.8, 5.7),
        (19.8, 3.1), (14.8, 3.1), (14.8, -3.1), (19.8, -3.1),
        (19.8, -5.7), (13.2, -6.3), (9.8, -2.6), (-13.0, -2.6),
    ]
    ring_c = T(-15.4, 0.0)
    jaw_body_world = [T(u, v) for u, v in jaw_body_local]

    mask = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), ic.p(*ring_c), round(5.7 * _SS))
    pygame.draw.polygon(mask, (255, 255, 255, 255), ic.pts(jaw_body_world))

    # Металлический продольный градиент ключа (светлая верхняя кромка, тень снизу)
    grad = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    for i in range(64):
        v = -6.8 + (13.6 * i / 63.0)
        # Яркость в зависимости от v: блик ближе к -2.4, тень к +5
        bright = math.exp(-((v + 2.3) ** 2) / 9.0)
        shade = 0.58 + 0.40 * bright
        col = (round(min(255, 208 * shade)), round(min(255, 222 * shade)), round(min(255, 240 * shade)))
        a = T(-25, v)
        b = T(25, v)
        a2 = T(-25, v + 0.24)
        b2 = T(25, v + 0.24)
        pygame.draw.polygon(grad, (*col, 255), ic.pts([a, b, b2, a2]))

    mask_for_fill = mask.copy()
    grad.blit(mask_for_fill, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    # Контур ключа через объединение сдвигов маски
    dark_alpha = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    dark_alpha.fill((*_DARK, 255))
    dark_alpha.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    border = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    rad = 1.8 * _SS
    for i in range(24):
        ang = math.tau * i / 24
        border.blit(dark_alpha, (round(math.cos(ang) * rad), round(math.sin(ang) * rad)))
    s.blit(border, (0, 0))
    s.blit(grad, (0, 0))

    # Сквозное шестигранное отверстие в накидном кольце: тёмный ободок и прозрачный центр
    hex_outer = []
    hex_inner = []
    for k in range(6):
        ang = math.radians(30 + k * 60 - 45)
        hex_outer.append((ring_c[0] + math.cos(ang) * 3.2, ring_c[1] + math.sin(ang) * 3.2))
        hex_inner.append((ring_c[0] + math.cos(ang) * 2.1, ring_c[1] + math.sin(ang) * 2.1))
    pygame.draw.polygon(s, _DARK, ic.pts(hex_outer))
    pygame.draw.polygon(s, (0, 0, 0, 0), ic.pts(hex_inner))

    # Тонкая светлая линия блика вдоль рукояти для объёма
    h0, h1 = T(-10.5, -1.2), T(9.0, -1.2)
    ic.line(h0, h1, (240, 248, 255), 1.1)

    # Зелёный круг с чётким крестом ремонта в левом верхнем свободном углу
    ic.circ(11.2, 11.2, 8.2, (22, 106, 70))
    ic.circ(11.2, 11.2, 8.2, _DARK, 1.8)
    ic.rbox(9.4, 6.3, 3.6, 9.8, (158, 255, 198), None, 0, 0.9)
    ic.rbox(6.3, 9.4, 9.8, 3.6, (158, 255, 198), None, 0, 0.9)
    return s


def draw_rocket_icon(ic: IconCanvas) -> pygame.Surface:
    """Реалистичная управляемая ракета: стальной цилиндрический корпус, тёмный сенсор ГСН, стабилизаторы, выхлоп."""
    s = ic.surf
    T = _local_transform(25.0, 24.5, -45.0)

    # 1. Реактивная струя двигателя (чёткие многослойные языки без мутного круга)
    plume_outer = [T(-17, -3.3), T(-21.5, -2.6), T(-28.2, 0), T(-21.5, 2.6), T(-17, 3.3)]
    plume_mid = [T(-17, -2.4), T(-23, -1.5), T(-26.2, 0), T(-23, 1.5), T(-17, 2.4)]
    plume_core = [T(-17, -1.5), T(-21.5, 0), T(-17, 1.5)]
    ic.poly(plume_outer, (232, 92, 26), None, 0)
    ic.poly(plume_mid, (255, 178, 52), None, 0)
    ic.poly(plume_core, (255, 246, 205), None, 0)

    # 2. Дальний стабилизатор (в тени, выступает с другой стороны корпуса)
    far_fin = [T(-6.0, -2.6), T(-15.8, -8.8), T(-17.6, -8.8), T(-17.4, -2.4)]
    ic.poly(far_fin, (74, 84, 98), _DARK, 1.5)

    # 4. Корпус ракеты с цилиндрическим градиентом и остроконечной головной частью
    body_local = [(-17.5, -4.0), (10.0, -4.0), (14.5, -2.4), (20.2, 0.0), (14.5, 2.4), (10.0, 4.0), (-17.5, 4.0)]
    body_world = [T(u, v) for u, v in body_local]

    body_mask = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    pygame.draw.polygon(body_mask, (255, 255, 255, 255), ic.pts(body_world))

    metal = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    # Цилиндрическое освещение поперёк оси v
    for i in range(72):
        v = -4.4 + 8.8 * (i / 71.0)
        bright = math.exp(-((v + 1.6) ** 2) / 5.5)
        shade = 0.46 + 0.56 * bright
        col = (round(min(255, 222 * shade)), round(min(255, 230 * shade)), round(min(255, 240 * shade)))
        pygame.draw.polygon(metal, (*col, 255), ic.pts([T(-19, v), T(22, v), T(22, v + 0.14), T(-19, v + 0.14)]))

    # Тёмная тепловая головка самонаведения (ГСН) на носу — ключевой реалистичный маркер
    seeker = [T(10.6, -4.4), T(14.8, -2.6), T(20.6, 0), T(14.8, 2.6), T(10.6, 4.4)]
    # Рисуем на отдельном слое, чтобы обрезать строго по контуру корпуса
    detail_layer = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    detail_layer.blit(metal, (0, 0))

    seeker_layer = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    pygame.draw.polygon(seeker_layer, (46, 52, 64, 255), ic.pts(seeker))
    # Блик на левом склоне ГСН
    pygame.draw.polygon(seeker_layer, (96, 108, 126, 255), ic.pts([T(11.0, -3.6), T(15.5, -1.7), T(18.2, 0), T(15.5, -0.6), T(11.0, -1.8)]))

    band_layer = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    pygame.draw.rect(band_layer, (0, 0, 0, 0), (0, 0, ic.size, ic.size))
    pygame.draw.polygon(band_layer, (206, 40, 46, 255), ic.pts([T(8.2, -4.4), T(10.6, -4.4), T(10.6, 4.4), T(8.2, 4.4)]))

    stripes = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    stripes.blit(seeker_layer, (0, 0))
    stripes.blit(band_layer, (0, 0))
    # Жёлтая маркировочная полоса у хвоста и тонкие кольцевые швы корпуса
    pygame.draw.polygon(stripes, (214, 172, 62, 255), ic.pts([T(-13.4, -4.2), T(-12.0, -4.2), T(-12.0, 4.2), T(-13.4, 4.2)]))
    for u_seam in (-8.2, 3.6):
        pygame.draw.line(stripes, (76, 86, 102, 220), ic.p(*T(u_seam, -4.2)), ic.p(*T(u_seam, 4.2)), max(1, round(0.7 * _SS)))

    # Склеиваем корпус и детали через общую маску силуэта
    full = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    full.blit(metal, (0, 0))
    full.blit(stripes, (0, 0))
    full.blit(body_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    # Контур корпуса (через маску)
    dark_alpha = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    dark_alpha.fill((*_DARK, 255))
    dark_alpha.blit(body_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    border = pygame.Surface((ic.size, ic.size), pygame.SRCALPHA)
    rad = 1.7 * _SS
    for i in range(20):
        ang = math.tau * i / 20
        border.blit(dark_alpha, (round(math.cos(ang) * rad), round(math.sin(ang) * rad)))
    s.blit(border, (0, 0))
    s.blit(full, (0, 0))

    # 5. Ближний хвостовой стабилизатор (стреловидная трапеция с металлическим бликом)
    fin_near = [T(-6.0, 2.6), T(-15.8, 8.8), T(-17.6, 8.8), T(-17.4, 2.4)]
    ic.poly(fin_near, (104, 116, 132), _DARK, 1.5)
    ic.poly([T(-8.0, 3.4), T(-14.6, 7.6), T(-16.0, 7.6), T(-9.5, 3.4)], (162, 176, 194), None, 0)

    # Срез сопла (тёмный обод двигателя в хвосте)
    noz_a, noz_b = T(-17.4, -3.6), T(-17.4, 3.6)
    ic.line(noz_a, noz_b, (38, 42, 52), 2.4)
    return s


def draw_squad_icon(ic: IconCanvas) -> pygame.Surface:
    """Боец спецназа: оливковый бронешлем с креплением ПНВ, наушники, балаклава и бронежилет."""
    s = ic.surf

    # 1. Широкие плечи и бронежилет (тёмный плейт-карриер с ремнями)
    shoulders = [(4, 44), (6, 33), (14, 28.5), (34, 28.5), (42, 33), (44, 44)]
    ic.poly(shoulders, (46, 54, 46), _DARK, 2.2)
    # Плечевые бронеплиты (оливковые, скошенные)
    pad_l = [(4.5, 43), (6.5, 33.5), (13.5, 29.5), (16, 35), (13, 44)]
    pad_r = [(43.5, 43), (41.5, 33.5), (34.5, 29.5), (32, 35), (35, 44)]
    ic.poly(pad_l, (92, 108, 72), _DARK, 1.8)
    ic.poly(pad_r, (92, 108, 72), _DARK, 1.8)
    # Центральная плита бронежилета и подсумки
    ic.rbox(16, 31.5, 16, 12.5, (62, 74, 56), _DARK, 1.8, 2.0)
    for px in (17.5, 22.5, 27.5):
        ic.rbox(px, 36.5, 3.4, 7.0, (78, 92, 66), _DARK, 1.1, 0.7)
    # Ремни нагрудника к плечам
    ic.poly([(14.5, 29.5), (18.5, 29.5), (20, 34), (16, 34.5)], (40, 47, 40), _DARK, 1.2)
    ic.poly([(33.5, 29.5), (29.5, 29.5), (28, 34), (32, 34.5)], (40, 47, 40), _DARK, 1.2)

    # 2. Балаклава на шее и нижней части лица (тёмный антрацит, угловатая челюсть)
    face = [(15.5, 15), (32.5, 15), (33.5, 24), (30, 30.5), (24, 32), (18, 30.5), (14.5, 24)]
    ic.poly(face, (44, 50, 58), _DARK, 2.0)
    # Складки балаклавы под подбородком
    ic.line((19, 26.5), (28, 29), (66, 74, 84), 1.1)
    ic.line((19.5, 29), (28, 30.2), (60, 68, 78), 1.0)

    # 3. Тактический визор/очки (единая строгая полоса спецназовца, а не «ботан» очки)
    visor = [(14.8, 17.2), (33.2, 17.2), (32.4, 22.2), (26.8, 23.2), (24, 22.0), (21.2, 23.2), (15.6, 22.2)]
    ic.poly(visor, (28, 40, 56), (12, 16, 24), 1.8)
    # Блик на визоре — сдержанный янтарно-стальной
    ic.poly([(17, 18.4), (28, 18.4), (25.5, 20.4), (18.5, 20.2)], (222, 158, 62), None, 0)
    ic.line((18, 18.4), (30.5, 18.4), (255, 226, 160), 1.0)

    # 4. Наушники активной гарнитуры с обеих сторон шлема
    ic.rbox(11.2, 16.5, 5.2, 9.0, (52, 60, 68), _DARK, 1.6, 2.0)
    ic.rbox(31.6, 16.5, 5.2, 9.0, (52, 60, 68), _DARK, 1.6, 2.0)

    # 5. Оливковый армейский бронешлем с рельефной кромкой (плоский верх, угловатые грани)
    helm = [(11.8, 17.5), (12.5, 10.5), (17.5, 4.8), (30.5, 4.8), (35.5, 10.5), (36.2, 17.5), (32, 16.6), (16, 16.6)]
    ic.poly(helm, (102, 118, 78), _DARK, 2.3)
    # Верхний светлый блик и боковая тень купола
    helm_hi = [(15.5, 11.0), (19.0, 6.4), (29.0, 6.4), (31.8, 11.0), (24, 10.0)]
    ic.poly(helm_hi, (142, 160, 106), None, 0)
    ic.poly([(33.5, 10.0), (35.5, 12.0), (35.8, 16.6), (32.2, 16.0)], (74, 88, 56), None, 0)
    # Козырёк-обод шлема над визором (строгая горизонтальная планка)
    ic.rbox(11.2, 14.8, 25.6, 3.4, (86, 100, 64), _DARK, 1.6, 1.2)

    # 6. Крепление прибора ночного видения (NVG mount) на лбу и красный опознавательный шеврон
    ic.rbox(20.8, 8.2, 6.4, 6.4, (44, 50, 56), _DARK, 1.5, 1.2)
    ic.rbox(22.8, 9.6, 2.4, 3.4, (120, 132, 146), _DARK, 0.9, 0.6)
    ic.rbox(14.2, 10.8, 3.4, 4.6, (206, 48, 52), _DARK, 0.9, 0.7)

    return s
