"""Цельный набор сглаженных векторных иконок для улучшений, оружия и интерфейса."""

import math

import pygame

from ..textures import get_scaled_texture

_SS = 4  # суперсемплинг геометрии иконок для ровных кромок без лесенок
_icon_cache: dict[tuple[str, int], pygame.Surface] = {}


def _build_icon(key: str, size: int) -> pygame.Surface:
    side = 48 * _SS
    surf = pygame.Surface((side, side), pygame.SRCALPHA)

    def p(x: float, y: float) -> tuple[int, int]:
        return (round(x * _SS), round(y * _SS))

    def pts(seq) -> list[tuple[int, int]]:
        return [p(x, y) for x, y in seq]

    def poly(seq, fill, outline=(16, 23, 36), width: float = 2.0) -> None:
        pygame.draw.polygon(surf, fill, pts(seq))
        if outline is not None and width > 0:
            pygame.draw.polygon(surf, outline, pts(seq), width=max(1, round(width * _SS)))

    def rbox(x: float, y: float, w: float, h: float, fill, outline=(16, 23, 36), width: float = 1.8, radius: float = 2.5) -> None:
        rect = pygame.Rect(round(x * _SS), round(y * _SS), round(w * _SS), round(h * _SS))
        pygame.draw.rect(surf, fill, rect, border_radius=max(1, round(radius * _SS)))
        if outline is not None and width > 0:
            pygame.draw.rect(surf, outline, rect, width=max(1, round(width * _SS)), border_radius=max(1, round(radius * _SS)))

    def line(a, b, col, w: float) -> None:
        pygame.draw.line(surf, col, p(*a), p(*b), max(1, round(w * _SS)))

    def circ(cx: float, cy: float, r: float, col, width: float = 0) -> None:
        pygame.draw.circle(surf, col, p(cx, cy), max(1, round(r * _SS)), width=max(1, round(width * _SS)) if width else 0)

    dark = (18, 25, 38)

    if key in ("damage", "repair", "rocket", "squad"):
        from .icon_art import IconCanvas, draw_damage_icon, draw_repair_icon, draw_rocket_icon, draw_squad_icon
        ic = IconCanvas()
        if key == "damage":
            draw_damage_icon(ic)
        elif key == "repair":
            draw_repair_icon(ic)
        elif key == "rocket":
            draw_rocket_icon(ic)
        else:
            draw_squad_icon(ic)
        return pygame.transform.smoothscale(ic.surf, (size, size))
    if key.startswith("st_"):
        from .icon_art import draw_station_skill_icon
        return draw_station_skill_icon(key, size)

    if key == "base_hp":
        outer = [(24, 4), (41, 10), (38.5, 27), (24, 43), (9.5, 27), (7, 10)]
        inner = [(24, 8), (36.5, 12.5), (34, 25.5), (24, 38), (14, 25.5), (11.5, 12.5)]
        poly(outer, (25, 105, 68), dark, 2.4)
        poly(inner, (62, 194, 114), (140, 250, 175), 1.2)
        rbox(21.3, 14, 5.4, 18, (236, 255, 240), None, radius=1.2)
        rbox(15, 20.3, 18, 5.4, (236, 255, 240), None, radius=1.2)

    elif key == "move_speed":
        for y in (16, 24, 32):
            line((4, y), (11, y), (95, 195, 255), 2.4)
        left = [(13, 8), (27, 24), (13, 40), (19, 24)]
        right = [(23, 8), (38, 24), (23, 40), (29, 24)]
        poly(left, (52, 142, 224), dark, 2.0)
        poly(right, (125, 226, 255), dark, 2.0)

    elif key == "bullet_speed":
        for idx, y in enumerate((13, 24, 35)):
            length = 29 if idx == 1 else 24
            x0 = 40 - length
            line((4, y), (x0 - 3, y), (75, 175, 250), 2.2)
            body = [(x0, y - 3.4), (33, y - 3.4), (41, y), (33, y + 3.4), (x0, y + 3.4)]
            poly(body, (255, 198, 72) if idx == 1 else (135, 224, 255), dark, 1.7)
            line((x0 + 3, y - 1.5), (31, y - 1.5), (255, 250, 220), 1.1)

    elif key == "fire_rate":
        # Две дуги разгона по бокам молнии скорострельности
        for a0, a1 in ((125, 235), (-55, 55)):
            arc_pts = []
            for i in range(19):
                a = math.radians(a0 + (a1 - a0) * i / 18)
                arc_pts.append(p(24 + math.cos(a) * 19, 24 + math.sin(a) * 19))
            pygame.draw.lines(surf, (255, 148, 45), False, arc_pts, round(3.4 * _SS))
        bolt = [(27, 4), (11, 27), (21.5, 27), (18.5, 44), (37, 19), (26.5, 19)]
        poly(bolt, (255, 204, 65), dark, 2.2)
        poly([(25, 11), (17, 24), (23, 24)], (255, 244, 175), None, 0)

    elif key == "damage":
        # Короткие лучи взрыва за корпусом тяжёлого снаряда
        for i in range(8):
            a = math.tau * i / 8 + math.pi / 8
            line((24 + math.cos(a) * 13, 24 + math.sin(a) * 13),
                 (24 + math.cos(a) * 20, 24 + math.sin(a) * 20), (255, 125, 65), 2.5)
        poly([(18, 27), (12, 37), (18, 35)], (180, 55, 48), dark, 1.6)
        poly([(30, 27), (36, 37), (30, 35)], (180, 55, 48), dark, 1.6)
        poly([(24, 5), (30.5, 16), (30.5, 35), (17.5, 35), (17.5, 16)], (238, 88, 66), dark, 2.2)
        poly([(24, 5), (30.5, 16), (17.5, 16)], (255, 168, 112), None, 0)
        line((21, 19), (21, 31), (255, 205, 180), 1.8)
        rbox(16.5, 33, 15, 4.5, (92, 40, 40), dark, 1.2, 1)

    elif key == "spread":
        for tx, ty in ((10, 10), (24, 6), (38, 10)):
            line((24, 38), (tx, ty), dark, 5.2)
            line((24, 38), (tx, ty), (255, 184, 65), 2.8)
        for tx, ty in ((10, 9), (24, 5), (38, 9)):
            circ(tx, ty, 4.6, (255, 105, 55))
            circ(tx, ty, 2.3, (255, 240, 180))
        circ(24, 38, 6.5, (70, 86, 108))
        circ(24, 38, 6.5, dark, 1.6)
        circ(24, 38, 3, (255, 215, 105))

    elif key == "squad":
        # Боевой шлем с очками на лбу и синяя тактическая накидка (мотив референсов солдат)
        poly([(10, 28), (19, 31), (15, 41), (7, 37)], (82, 145, 235), dark, 1.8)
        helm = [(12, 25), (13, 15), (18, 8), (30, 8), (35, 15), (36, 25), (31, 33), (17, 33)]
        poly(helm, (72, 84, 102), dark, 2.2)
        poly([(16, 16), (19, 11), (29, 11), (32, 16)], (118, 136, 160), None, 0)
        rbox(11, 19, 26, 7, (48, 130, 190), dark, 1.6, 2.5)
        rbox(14, 21, 8, 3, (175, 240, 255), None, radius=1)
        rbox(26, 21, 8, 3, (175, 240, 255), None, radius=1)
        rbox(17, 6, 14, 4, (52, 58, 70), dark, 1.2, 1.5)
        poly([(19, 7), (21, 5), (23, 7)], (230, 65, 70), None, 0)

    elif key == "repair":
        # Гаечный ключ с открытой разрезной губкой и мятный крест ремонта
        line((13, 36), (30, 19), dark, 11.0)
        line((13, 36), (30, 19), (168, 184, 204), 7.0)
        line((14, 34), (29, 19), (235, 244, 252), 1.6)
        jaw = [(28, 4), (37, 4), (43, 10), (40, 18), (32, 21), (27, 15)]
        poly(jaw, (168, 184, 204), dark, 2.0)
        poly([(34, 4), (40, 10), (35, 15), (30, 10)], (18, 25, 38), None, 0)
        circ(13, 36, 5.5, (168, 184, 204))
        circ(13, 36, 2.2, (18, 25, 38))
        circ(13, 14, 10, (22, 92, 70))
        circ(13, 14, 10, dark, 1.8)
        rbox(10.7, 8.2, 4.6, 11.6, (150, 255, 195), None, radius=1)
        rbox(7.2, 11.7, 11.6, 4.6, (150, 255, 195), None, radius=1)

    elif key == "turret":
        # Миниатюра новой массивной двуствольной турели, направленной вверх-вправо
        poly([(8, 41), (11, 34), (37, 34), (40, 41)], (58, 72, 92), dark, 2.0)
        rbox(13, 30, 22, 6, (96, 116, 142), dark, 1.5, 2)
        # Стволы
        for (sx, sy), (ex, ey) in (((22, 24), (39, 8)), ((26, 28), (43, 13))):
            line((sx, sy), (ex, ey), dark, 7.0)
            line((sx, sy), (ex, ey), (148, 168, 194), 4.2)
            line((sx + 0.6, sy - 0.6), (ex + 0.6, ey - 0.6), (226, 238, 250), 1.2)
        head = [(11, 32), (12, 21), (19, 16), (29, 17), (35, 25), (33, 32)]
        poly(head, (78, 96, 120), dark, 2.0)
        poly([(15, 22), (20, 18), (28, 19), (30, 23), (16, 25)], (134, 156, 182), None, 0)
        circ(25, 25, 3.2, (75, 225, 255))
        circ(25, 25, 3.2, dark, 1.0)

    elif key == "minigun":
        for bx in (15, 24, 33):
            rbox(bx - 3.2, 6, 6.4, 29, (158, 174, 196), dark, 1.6, 1.5)
            rbox(bx - 1.6, 7.5, 2.0, 25, (236, 244, 255), None, radius=0.8)
            circ(bx, 6.5, 2.2, (30, 38, 50))
        rbox(10.5, 15, 27, 4.2, (86, 102, 124), dark, 1.2, 1.2)
        rbox(10.5, 26, 27, 4.2, (86, 102, 124), dark, 1.2, 1.2)
        rbox(10, 32, 28, 9, (236, 156, 58), dark, 2.0, 2.5)

    elif key == "rocket":
        ang = math.radians(35)

        def rpt(lx: float, ly: float) -> tuple[float, float]:
            return (24 + lx * math.cos(ang) - ly * math.sin(ang), 24 + lx * math.sin(ang) + ly * math.cos(ang))

        # Огненный след двигателя
        poly([rpt(-3.5, 14), rpt(0, 23), rpt(3.5, 14)], (255, 125, 45), dark, 1.4)
        poly([rpt(-1.8, 13), rpt(0, 19), rpt(1.8, 13)], (255, 236, 155), None, 0)
        # Крылья и корпус ракеты
        poly([rpt(-5, 5), rpt(-12, 14), rpt(-5, 12)], (152, 78, 220), dark, 1.8)
        poly([rpt(5, 5), rpt(12, 14), rpt(5, 12)], (152, 78, 220), dark, 1.8)
        body = [rpt(0, -20), rpt(6.5, -9), rpt(6.5, 12), rpt(-6.5, 12), rpt(-6.5, -9)]
        poly(body, (218, 214, 242), dark, 2.0)
        poly([rpt(0, -20), rpt(6.5, -9), rpt(-6.5, -9)], (196, 118, 255), dark, 1.2)
        line(rpt(-2.5, -5), rpt(-2.5, 9), (255, 255, 255), 1.8)
        circ(*rpt(0, -1), 2.5, (115, 48, 175))

    elif key == "cannon":
        # Тяжёлая пушка с массивным дульным тормозом и бронемаской
        poly([(11, 41), (14, 32), (34, 32), (37, 41)], (62, 86, 120), dark, 2.0)
        rbox(15, 25, 18, 10, (92, 124, 164), dark, 1.8, 2.5)
        rbox(19, 9, 10, 20, (126, 158, 196), dark, 1.8, 2)
        rbox(21.5, 10, 2.5, 17, (226, 242, 255), None, radius=1)
        rbox(16.5, 5, 15, 7, (82, 108, 142), dark, 1.8, 2)
        rbox(21, 5.5, 6, 2, (22, 30, 44), None, radius=0.5)
        circ(24, 29, 3, (85, 220, 255))

    elif key == "reroll":
        for start_deg, end_deg in ((205, 335), (25, 155)):
            arc_pts = []
            for i in range(25):
                a = math.radians(start_deg + (end_deg - start_deg) * i / 24)
                arc_pts.append(p(24 + math.cos(a) * 15, 24 + math.sin(a) * 15))
            pygame.draw.lines(surf, (150, 200, 255), False, arc_pts, round(4.2 * _SS))
            a = math.radians(end_deg)
            tip_x, tip_y = 24 + math.cos(a) * 15, 24 + math.sin(a) * 15
            # Касательная по ходу дуги и нормаль для острия стрелки
            tx, ty = -math.sin(a), math.cos(a)
            nx, ny = math.cos(a), math.sin(a)
            tip = (tip_x + tx * 6, tip_y + ty * 6)
            b1 = (tip_x - tx * 2 + nx * 5, tip_y - ty * 2 + ny * 5)
            b2 = (tip_x - tx * 2 - nx * 5, tip_y - ty * 2 - ny * 5)
            poly([tip, b1, b2], (150, 200, 255), None, 0)

    elif key == "bank":
        rbox(7, 9, 34, 31, (28, 108, 112), dark, 2.4, 5)
        rbox(11, 13, 26, 23, (19, 74, 84), (115, 240, 225), 1.5, 4)
        circ(24, 24.5, 8.2, (110, 240, 222))
        circ(24, 24.5, 6.2, (24, 88, 96))
        for deg in (0, 120, 240):
            a = math.radians(deg)
            line((24, 24.5), (24 + math.cos(a) * 6, 24.5 + math.sin(a) * 6), (175, 255, 242), 1.8)
        circ(24, 24.5, 2.3, (225, 255, 248))

    icon = pygame.transform.smoothscale(surf, (size, size))
    return icon


def draw_item_icon(surface: pygame.Surface, key: str, center: tuple[int, int], size: int = 48) -> None:
    """Рисует закэшированную иконку заданного размера вокруг центра."""
    size = max(8, int(size))
    cache_key = (key, size)
    icon = _icon_cache.get(cache_key)
    if icon is None:
        icon = get_scaled_texture(f"icons/{key}.png", size, size) or _build_icon(key, size)
        if len(_icon_cache) > 400:
            _icon_cache.clear()
        _icon_cache[cache_key] = icon
    surface.blit(icon, icon.get_rect(center=(round(center[0]), round(center[1]))))


def draw_coin(surface: pygame.Surface, center: tuple[int, int], r: int = 12) -> None:
    """Объёмная золотая монета кредитов с внутренним бортом."""
    cx, cy = round(center[0]), round(center[1])
    side = max(8, round((r + 1) * 64 / 25))
    coin_tex = get_scaled_texture("icons/coin.png", side, side)
    if coin_tex is not None:
        surface.blit(coin_tex, coin_tex.get_rect(center=(cx, cy + 1)))
        return
    pygame.draw.circle(surface, (92, 58, 12), (cx, cy + 1), r + 1)
    pygame.draw.circle(surface, (238, 174, 40), (cx, cy), r)
    pygame.draw.circle(surface, (255, 222, 95), (cx - 1, cy - 1), max(2, r - 2))
    pygame.draw.circle(surface, (255, 238, 155), (cx - 1, cy - 1), max(2, round(r * 0.55)))
    pygame.draw.line(surface, (164, 106, 22), (cx, cy - round(r * 0.36)), (cx, cy + round(r * 0.36)), max(1, r // 4))
