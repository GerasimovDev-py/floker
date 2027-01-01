"""Глобальная карта галактики: маршрут планет, прогресс прохождения, Космическая станция и баннеры."""

import math
import random

import pygame

from ..constants import PLANET_WAVES, TOTAL_LEVELS, TOTAL_WAVES
from ..systems.progression import xp_to_next
from ..textures import get_scaled_texture, get_texture
from .fonts import draw_text
from .station_art import build_space_station_sprite
from .theme import draw_button, draw_panel
from .xp_bar import draw_player_xp_panel

# Неоднообразный маршрут: неровный охват вокруг центра галактики (проверен отсутствием наложений плашек
# и дисков на разрешениях 800×600, 1280×720 и 1920×1080).
_PLANET_LAYOUT = [
    (0.22, 0.33),
    (0.50, 0.31),
    (0.78, 0.33),
]

# Неровные коэффициенты изгиба дуг маршрута между соседними планетами (в долях длины сегмента)
_ROUTE_BENDS = (0.16, -0.14, 0.12, -0.17, 0.30, -0.12, 0.15, -0.11, -0.14)

_PLANET_NAMES = [
    "Сектор Солнца",
    "Пояс Койпера",
    "Орион-Альфа",
    "Центавр",
    "Плеяды",
    "Сириус",
    "Вега",
    "Шлюз Андромеды",
    "Тёмная Пустота",
    "Ядро Галактики",
]

_PLANET_PALETTES = [
    ((45, 135, 235), (16, 48, 115), (135, 225, 255)),   # 1 — голубая океаническая планета
    ((228, 192, 118), (112, 80, 42), (255, 234, 172)),  # 2 — золотистый газовый гигант Сатурн с кольцом
    ((238, 96, 42), (92, 22, 18), (255, 178, 85)),      # 3 — огненный вулканический мир
    ((170, 80, 200), (70, 25, 95), (235, 170, 255)),
    ((60, 185, 165), (20, 75, 70), (160, 255, 230)),
    ((90, 110, 235), (30, 40, 115), (165, 190, 255)),
    ((230, 195, 85), (105, 80, 25), (255, 235, 160)),
    ((205, 75, 95), (90, 25, 40), (255, 155, 170)),
    ((110, 100, 135), (35, 30, 48), (175, 165, 210)),
    ((240, 225, 170), (125, 90, 40), (255, 250, 220)),
]


def _draw_lock(surface: pygame.Surface, center: tuple[int, int]) -> None:
    lock_tex = get_texture("ui/lock.png")
    if lock_tex is not None:
        surface.blit(lock_tex, lock_tex.get_rect(center=(center[0], center[1])))
        return
    cx, cy = center
    pygame.draw.rect(surface, (200, 205, 220), (cx - 8, cy - 2, 16, 13), border_radius=3)
    pygame.draw.arc(surface, (200, 205, 220), (cx - 6, cy - 12, 12, 14), 0, math.pi, 3)
    pygame.draw.circle(surface, (35, 40, 60), (cx, cy + 3), 2)


def _draw_check_badge(surface: pygame.Surface, center: tuple[int, int], r: int = 11) -> None:
    cx, cy = center
    pygame.draw.circle(surface, (24, 112, 68), (cx, cy), r)
    pygame.draw.circle(surface, (120, 250, 165), (cx, cy), r, width=2)
    pygame.draw.lines(surface, (235, 255, 240), False,
                      [(cx - round(r * 0.45), cy), (cx - round(r * 0.1), cy + round(r * 0.38)),
                       (cx + round(r * 0.5), cy - round(r * 0.38))], 2)


def _station_zone_rect(w: int, h: int) -> pygame.Rect:
    return pygame.Rect(w // 2 - 170, h - 168, 340, 142)


class GalaxyMap:
    """Экран выбора уровня на карте галактики с прогрессом планет, уровнем игрока и станцией."""

    def __init__(self) -> None:
        self.unlocked_levels = {1}
        self.completed_levels: set[int] = set()
        self.player_level = 1
        self.player_xp = 0
        self.selected_level = 1
        self.hover_idx: int | None = None
        self.station_hovered = False
        self.notice = ""
        self.notice_until = 0
        self.banner_text = ""
        self.banner_bonus = 0
        self.banner_until = 0
        self._banner_rect = pygame.Rect(0, 0, 0, 0)
        self._station_rect = _station_zone_rect(1920, 1080)
        self._stars = []
        self._bg_size = (0, 0)
        self._nebula_blue = None
        self._nebula_purple = None
        self._planet_sprites: list[pygame.Surface] = []
        self._station_sprite: pygame.Surface | None = None
        self._back_rect = pygame.Rect(0, 0, 0, 0)

    def show_banner(self, text: str, bonus: int = 0, duration_ms: int = 12000) -> None:
        self.banner_text = text
        self.banner_bonus = bonus
        self.banner_until = pygame.time.get_ticks() + duration_ms

    def _build_assets(self, w: int, h: int) -> None:
        from ..sprites import make_glow_texture

        self._bg_size = (w, h)
        self._stars = [
            (random.randint(0, w), random.randint(0, h), random.choice((1, 1, 2, 3)))
            for _ in range(max(90, w * h // 9000))
        ]
        self._nebula_blue = pygame.transform.smoothscale(make_glow_texture(160, (35, 70, 180)), (w // 2, int(h * 0.7)))
        self._nebula_purple = pygame.transform.smoothscale(make_glow_texture(160, (105, 35, 150)), (int(w * 0.45), int(h * 0.65)))

        self._planet_sprites = []
        self._planet_body_r: list[int] = []
        self._planet_pill_dy: list[int] = []
        base_r = self._radius(w, h)
        for idx in range(TOTAL_LEVELS):
            sprite, body_r, pill_dy = self._build_structural_planet(idx, base_r, _PLANET_PALETTES[idx % len(_PLANET_PALETTES)])
            self._planet_sprites.append(sprite)
            self._planet_body_r.append(body_r)
            self._planet_pill_dy.append(pill_dy)

        if self._station_sprite is None:
            self._station_sprite = get_texture("ui/space_station.png") or build_space_station_sprite()

    @staticmethod
    def _render_planet(r: int, palette: tuple, seed: int) -> pygame.Surface:
        """Гладкая объёмная планета с мягкими краями (4x суперсемплинг) и мягкой короной атмосферы."""
        from ..sprites import make_soft_glow_alpha

        ss = 4
        size = r * 2 + 28
        big_size = size * ss
        cx = cy = big_size / 2.0
        radius_big = r * ss
        light_c, dark_c, rim_c = palette

        glow_radius = size // 2 - 1
        glow_s = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
        steps = 80
        for i in range(steps, 0, -1):
            cr = glow_radius * (i / steps)
            inner_r = r * (glow_radius / (size / 2.0))
            if cr <= inner_r:
                a = 110
            else:
                t_out = (cr - inner_r) / max(1.0, glow_radius - inner_r)
                a = round(110 * ((1.0 - t_out) ** 1.7))
            if a > 0:
                pygame.draw.circle(glow_s, (*rim_c, a), (glow_radius, glow_radius), max(1, round(cr)))
        surf = pygame.transform.smoothscale(glow_s, (big_size, big_size))

        sphere = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
        lx, ly = cx - radius_big * 0.26, cy - radius_big * 0.28
        max_rr = radius_big * 1.55
        for rr in range(round(max_rr), 0, -2):
            t = min(1.0, rr / max_rr)
            col = tuple(round(light_c[i] + (dark_c[i] - light_c[i]) * (t ** 1.05)) for i in range(3))
            pygame.draw.circle(sphere, col, (round(lx), round(ly)), rr)

        mask = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), (round(cx), round(cy)), radius_big)

        rng = random.Random(seed * 97 + 5)
        overlay = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
        for _ in range(13):
            ox = cx + rng.uniform(-radius_big * 0.62, radius_big * 0.62)
            oy = cy + rng.uniform(-radius_big * 0.62, radius_big * 0.62)
            rw = rng.uniform(radius_big * 0.12, radius_big * 0.36)
            rh = max(4, rw * rng.uniform(0.38, 0.75))
            col_mix = rim_c if rng.random() < 0.7 else (235, 248, 255)
            alpha = rng.randint(20, 46)
            pygame.draw.ellipse(overlay, (*col_mix, alpha), (round(ox - rw), round(oy - rh), round(rw * 2), round(rh * 2)))
        soft_ov = pygame.transform.smoothscale(overlay, (big_size // 2, big_size // 2))
        overlay = pygame.transform.smoothscale(soft_ov, (big_size, big_size))
        overlay.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        sphere.blit(overlay, (0, 0))

        shade = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
        step = 4
        for y in range(0, big_size, step):
            rel_y = max(0.0, (y - (cy - radius_big)) / (2 * radius_big))
            a = round(125 * (rel_y ** 1.7))
            if a > 0:
                pygame.draw.rect(shade, (5, 8, 22, a), (0, y, big_size, step + 1))
        shade_x = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
        for x in range(0, big_size, step):
            rel_x = max(0.0, (x - (cx - radius_big)) / (2 * radius_big))
            a = round(85 * (rel_x ** 1.6))
            if a > 0:
                pygame.draw.rect(shade_x, (5, 8, 22, a), (x, 0, step + 1, big_size))
        shade.blit(shade_x, (0, 0))
        shade.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        sphere.blit(shade, (0, 0))

        rim_layer = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
        a_start, a_end = math.pi * 0.78, math.pi * 1.72
        segs = 40
        arc_pts = []
        for j in range(segs + 1):
            t_arc = j / segs
            a = a_start + (a_end - a_start) * t_arc
            rr = radius_big - ss * 1.6
            arc_pts.append((round(cx + math.cos(a) * rr), round(cy + math.sin(a) * rr)))
        for j in range(1, len(arc_pts)):
            t_arc = j / segs
            fade_ends = math.sin(math.pi * t_arc) ** 1.4
            a_val = round(165 * fade_ends)
            if a_val > 2:
                pygame.draw.line(rim_layer, (*rim_c, a_val), arc_pts[j - 1], arc_pts[j], ss * 3)
        rim_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        sphere.blit(rim_layer, (0, 0))

        hl_r = max(4, round(radius_big * 0.36))
        hl_small = make_soft_glow_alpha(hl_r, (240, 250, 255), max_alpha=48, power=2.0, steps=32)
        hl = pygame.transform.smoothscale(hl_small, (hl_r * 2, hl_r * 2))
        sphere.blit(hl, (round(cx - radius_big * 0.36 - hl_r), round(cy - radius_big * 0.38 - hl_r)))

        feather = 2.4 * ss
        soft_mask = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
        r_out = radius_big + feather * 0.5
        r_in = radius_big - feather * 0.5
        steps_m = 90
        for k in range(steps_m, 0, -1):
            cr = r_out * (k / steps_m)
            if cr <= r_in:
                a_m = 255
            elif cr >= r_out:
                a_m = 0
            else:
                a_m = round(255 * (1.0 - (cr - r_in) / (r_out - r_in)))
            if a_m > 0:
                pygame.draw.circle(soft_mask, (255, 255, 255, a_m), (round(cx), round(cy)), max(1, round(cr)))
        sphere.blit(soft_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

        surf.blit(sphere, (0, 0))
        return pygame.transform.smoothscale(surf, (size, size))

    @staticmethod
    def _build_structural_planet(idx: int, r: int, palette: tuple) -> tuple[pygame.Surface, int, int]:
        """Планеты с 4x суперсемплингом (сглаженные края без лесенок) и сплошными полигональными кольцами без дыр."""
        from ..sprites import make_soft_glow_alpha

        ss = 4
        light_c, dark_c, rim_c = palette
        r_b = int(round(r * (0.95 if idx == 0 else (1.05 if idx == 1 else 1.34))))
        side = int(r_b * (2.6 if idx != 1 else 7.6))
        S = side * ss
        cx = cy = side / 2.0

        def P(x: float, y: float) -> tuple[int, int]:
            return (round(x * ss), round(y * ss))

        def poly_rot(cx_l: float, cy_l: float, rad: float, n: int = 64, sx: float = 1.0, sy: float = 1.0) -> list:
            return [P(cx_l + math.cos(math.tau * i / n) * rad * sx, cy_l + math.sin(math.tau * i / n) * rad * sy) for i in range(n)]

        surf = pygame.Surface((S, S), pygame.SRCALPHA)

        # Мягкая сглаженная атмосфера
        glow_r = r_b * (1.45 if idx == 2 else 1.20)
        glow_s = make_soft_glow_alpha(round(glow_r * ss), rim_c if idx != 1 else light_c,
                                      max_alpha=110 if idx == 2 else 75, power=2.2, steps=64)
        glow_ss = pygame.transform.smoothscale(glow_s, (round(glow_r * 2 * ss), round(glow_r * 2 * ss)))
        surf.blit(glow_ss, P(cx - glow_r, cy - glow_r))

        ring_back = None
        ring_front = None
        if idx == 1:
            # Кольца Сатурна — заполненные полигональные кольцевые сектора (без дыр от линий!), наклон плоскости
            tilt = -0.32
            ct, st = math.cos(tilt), math.sin(tilt)

            def rp(a: float, b: float, t: float) -> tuple[int, int]:
                lx, ly = a * math.cos(t), b * math.sin(t)
                return P(cx + lx * ct - ly * st, cy + lx * st + ly * ct)

            ring_back = pygame.Surface((S, S), pygame.SRCALPHA)
            ring_front = pygame.Surface((S, S), pygame.SRCALPHA)
            # (a_внутр, a_внешн, цвет, альфа) — между ними чистые тёмные промежутки и щель Кассини
            bands = [
                (r_b * 1.48, r_b * 1.82, (168, 132, 86), 165),   # внутреннее полупрозрачное кольцо C
                (r_b * 1.86, r_b * 2.48, (246, 214, 146), 245),  # плотное яркое кольцо B (сплошное)
                (r_b * 2.62, r_b * 2.98, (214, 182, 124), 230),  # кольцо A после щели Кассини
            ]
            for a_in, a_out, col, alpha in bands:
                b_out, b_in = a_out * 0.38, a_in * 0.38
                n_seg = 96
                # Задняя половина (t от pi до 2*pi -> локальный y <= 0)
                outer_b = [rp(a_out, b_out, math.pi + math.pi * i / n_seg) for i in range(n_seg + 1)]
                inner_b = [rp(a_in, b_in, math.tau - math.pi * i / n_seg) for i in range(n_seg + 1)]
                pygame.draw.polygon(ring_back, (*col, alpha), outer_b + inner_b)
                # Передняя половина (t от 0 до pi -> локальный y >= 0)
                outer_f = [rp(a_out, b_out, math.pi * i / n_seg) for i in range(n_seg + 1)]
                inner_f = [rp(a_in, b_in, math.pi - math.pi * i / n_seg) for i in range(n_seg + 1)]
                pygame.draw.polygon(ring_front, (*col, min(255, alpha)), outer_f + inner_f)
            surf.blit(ring_back, (0, 0))

        # Сфера на 4x холсте с круглой маской в конце
        sphere = pygame.Surface((S, S), pygame.SRCALPHA)
        mask = pygame.Surface((S, S), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), P(cx, cy), round(r_b * ss))

        max_rr = int(r_b * 1.6 * ss)
        lx, ly = cx - r_b * 0.22, cy - r_b * 0.24
        for rr in range(max_rr, 0, -3):
            t = min(1.0, rr / max_rr)
            col = tuple(round(light_c[i] + (dark_c[i] - light_c[i]) * (t ** 0.95)) for i in range(3))
            pygame.draw.circle(sphere, col, P(lx, ly), rr)

        tex = pygame.Surface((S, S), pygame.SRCALPHA)
        rng = random.Random(300 + idx * 71)

        if idx == 0:
            # Океан + мягкие материки + лёд + мягкие облака (на 4x — без рваных краёв)
            for k in range(8):
                ox = cx + rng.uniform(-r_b * 0.62, r_b * 0.62)
                oy = cy + rng.uniform(-r_b * 0.58, r_b * 0.58)
                rr0 = rng.uniform(r_b * 0.17, r_b * 0.32)
                blob = []
                for a_i in range(24):
                    a = math.tau * a_i / 24
                    rad = rr0 * (0.85 + 0.25 * math.sin(a * 3 + k) + 0.12 * math.cos(a * 5))
                    blob.append(P(ox + math.cos(a) * rad, oy + math.sin(a) * rad * 0.78))
                pygame.draw.polygon(tex, (64, 168, 142, 230), blob)
            # Полярные шапки
            for (yy, ww, hh) in ((cy - r_b * 0.95, r_b * 1.1, r_b * 0.32), (cy + r_b * 0.80, r_b * 0.95, r_b * 0.28)):
                pygame.draw.ellipse(tex, (228, 246, 255, 225), (round((cx - ww / 2) * ss), round((yy - hh / 2) * ss), round(ww * ss), round(hh * ss)))
            # Мягкие облака (сглаживаются при уменьшении)
            for _ in range(10):
                ox = cx + rng.uniform(-r_b * 0.65, r_b * 0.65)
                oy = cy + rng.uniform(-r_b * 0.65, r_b * 0.65)
                rw, rh = rng.uniform(r_b * 0.28, r_b * 0.55), rng.uniform(r_b * 0.035, r_b * 0.07)
                pygame.draw.ellipse(tex, (248, 253, 255, 105), (round((ox - rw) * ss), round((oy - rh) * ss), round(rw * 2 * ss), round(rh * 2 * ss)))
        elif idx == 1:
            # Гладкие параллельные газовые полосы Сатурна (рисуем полосами через полный диск, маска обрежет круг)
            stripe_cols = [
                ((255, 240, 192), 110), ((198, 158, 96), 105), ((255, 232, 168), 95), ((226, 188, 118), 40),
                ((182, 138, 78), 95), ((255, 240, 196), 115), ((206, 168, 106), 85), ((244, 214, 150), 90),
            ]
            n_s = 16
            for si in range(n_s):
                yy0 = cy - r_b + (2 * r_b) * (si / n_s)
                hh = (2 * r_b) / n_s + 0.6
                col, alpha = stripe_cols[si % len(stripe_cols)]
                pygame.draw.rect(tex, (*col, alpha), (round((cx - r_b) * ss), round(yy0 * ss), round(r_b * 2 * ss), round(hh * ss)))
        else:
            # Вулканический мир: светящаяся магма + сглаженные тёмные плиты с лавовыми зазорами
            plates = []
            for _ in range(15):
                ox = cx + rng.uniform(-r_b * 0.88, r_b * 0.88)
                oy = cy + rng.uniform(-r_b * 0.88, r_b * 0.88)
                rad = rng.uniform(r_b * 0.22, r_b * 0.40)
                poly = []
                for k in range(12):
                    a = math.tau * k / 12
                    rr = rad * (0.88 + 0.18 * math.sin(a * 3 + ox))
                    poly.append(P(ox + math.cos(a) * rr, oy + math.sin(a) * rr))
                plates.append(poly)
            pygame.draw.rect(tex, (255, 112, 22, 245), (0, 0, S, S))
            for poly in plates:
                cxp = sum(p[0] for p in poly) / len(poly)
                cyp = sum(p[1] for p in poly) / len(poly)
                halo = [(round(cxp + (x - cxp) * 1.09), round(cyp + (y - cyp) * 1.09)) for x, y in poly]
                pygame.draw.polygon(tex, (255, 178, 48, 235), halo)
                pygame.draw.polygon(tex, (64, 24, 26, 245), poly)

        tex.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        sphere.blit(tex, (0, 0))

        # Мягкое объёмное затенение теневой стороны (без грубых линий — плавная маска градиентом альфы)
        shade = pygame.Surface((S, S), pygame.SRCALPHA)
        n_sh = 60
        for i in range(n_sh):
            t0 = i / n_sh
            y0 = cy - r_b + 2 * r_b * t0
            a = round(88 * (t0 ** 2.2))
            if a:
                pygame.draw.rect(shade, (6, 8, 20, a), (0, round(y0 * ss), S, round(2 * r_b * ss / n_sh) + 3))
        shade.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        sphere.blit(shade, (0, 0))

        # Гладкий атмосферный обод по верхнему левому контуру
        rim_pts = [P(cx + math.cos(a) * (r_b - 1.2), cy + math.sin(a) * (r_b - 1.2))
                   for a in [math.pi * 0.85 + math.pi * 0.95 * (i / 80) for i in range(81)]]
        pygame.draw.lines(sphere, (*rim_c, 170), False, rim_pts, max(2, round(1.4 * ss)))

        # Обрезка всей сферы по маске и 4x даунскейл — гладкие сглаженные края
        sphere.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(sphere, (0, 0))
        if ring_front is not None:
            surf.blit(ring_front, (0, 0))

        final = pygame.transform.smoothscale(surf, (side, side))
        bbox = final.get_bounding_rect(min_alpha=10)
        bottom_off = (bbox.bottom - int(round(cy))) if bbox.height else r_b
        pill_dy = max(r_b + 10, bottom_off + 10)
        return final, r_b, pill_dy

    def _positions(self, w: int, h: int) -> list[tuple[int, int]]:
        return [(int(rx * w), int(ry * h)) for rx, ry in _PLANET_LAYOUT[:TOTAL_LEVELS]]

    def _radius(self, w: int, h: int) -> int:
        return max(26, min(46, int(min(w, h) * 0.042)))

    @staticmethod
    def _banner_rect_for(w: int, h: int) -> pygame.Rect:
        title_y = int(h * 0.025)
        bw = min(640, w - 60)
        return pygame.Rect(w // 2 - bw // 2, title_y + 82, bw, 42)

    def handle_event(self, event: pygame.event.Event) -> str | None:
        disp = pygame.display.get_surface()
        w, h = disp.get_size() if disp else (1920, 1080)
        positions = self._positions(w, h)
        r = self._radius(w, h)
        station_rect = _station_zone_rect(w, h)

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "back"
            if event.key in (pygame.K_e, pygame.K_TAB):
                return "open_station"
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.selected_level = (self.selected_level - 2) % TOTAL_LEVELS + 1
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.selected_level = self.selected_level % TOTAL_LEVELS + 1
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.selected_level in self.unlocked_levels:
                    return f"start_level:{self.selected_level}"
                self.notice = f"Уровень {self.selected_level} пока закрыт — пройдите предыдущую планету"
                self.notice_until = pygame.time.get_ticks() + 2600
        elif event.type == pygame.MOUSEMOTION:
            self.hover_idx = None
            self.station_hovered = station_rect.inflate(0, 24).collidepoint(event.pos)
            for i, (px, py) in enumerate(positions):
                rb_hit = (self._planet_body_r[i] if i < len(self._planet_body_r) else r) + 18
                if math.hypot(event.pos[0] - px, event.pos[1] - py) <= rb_hit:
                    self.hover_idx = i
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._back_rect.collidepoint(event.pos):
                return "back"
            if station_rect.inflate(0, 24).collidepoint(event.pos):
                return "open_station"
            if self._banner_rect.collidepoint(event.pos) and self.banner_text:
                self.banner_until = 0  # клик закрывает поздравительный баннер
                return None
            for i, (px, py) in enumerate(positions):
                rb_hit = (self._planet_body_r[i] if i < len(self._planet_body_r) else r) + 18
                if math.hypot(event.pos[0] - px, event.pos[1] - py) <= rb_hit:
                    level = i + 1
                    self.selected_level = level
                    if level in self.unlocked_levels:
                        return f"start_level:{level}"
                    self.notice = f"Сектор «{_PLANET_NAMES[i]}» (Уровень {level}) пока закрыт — пройдите уровень {level - 1}"
                    self.notice_until = pygame.time.get_ticks() + 2600
                    break
        return None

    def draw(self, surface: pygame.Surface, bank: int, difficulty_label: str = "") -> None:
        w, h = surface.get_size()
        if self._bg_size != (w, h) or not self._planet_sprites:
            self._build_assets(w, h)
        now = pygame.time.get_ticks()

        # Туманности поверх живого космического фона
        surface.blit(self._nebula_blue, (int(w * 0.05), int(h * 0.2)), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(self._nebula_purple, (int(w * 0.5), int(h * 0.15)), special_flags=pygame.BLEND_RGB_ADD)

        # Верхний заголовок и подсказка (компактно, с запасом места под баннер)
        title_y = int(h * 0.025)
        draw_text(
            surface, "КАРТА ГАЛАКТИКИ", (w // 2, title_y), 42, family="title", bold=True,
            gradient=((225, 248, 255), (75, 150, 255)), glow=(50, 130, 240), spacing=2, anchor="midtop",
        )
        w_sel = PLANET_WAVES.get(self.selected_level, TOTAL_WAVES)
        draw_text(
            surface, f"Планета {self.selected_level}: {w_sel} волн до открытия  •  E — станция",
            (w // 2, title_y + 50), 16, (175, 192, 220), shadow=True, anchor="midtop",
        )
        draw_text(
            surface, f"В общем банке: {bank} кред.", (w - 26, 20), 23, (130, 225, 255), bold=True, shadow=True, anchor="topright",
        )
        if difficulty_label:
            draw_text(surface, f"Сложность: {difficulty_label}", (26, 22), 18, (130, 220, 255), bold=True, anchor="topleft")

        # Уровень игрока, полоска и числа опыта в одну строку на одной горизонтали внутри рамки
        xp_rect = pygame.Rect(26, 50, 292, 36)
        draw_player_xp_panel(surface, self.player_level, self.player_xp, xp_to_next(self.player_level), xp_rect)

        # Маршрут: изогнутые дуги Безье с неровной длиной сегментов вместо прямой ломаной
        positions = self._positions(w, h)
        for i in range(len(positions) - 1):
            x1, y1 = positions[i]
            x2, y2 = positions[i + 1]
            dx, dy = x2 - x1, y2 - y1
            dist = max(1.0, math.hypot(dx, dy))
            bend = _ROUTE_BENDS[i % len(_ROUTE_BENDS)]
            px, py = -dy / dist, dx / dist
            cx = (x1 + x2) / 2 + px * bend * dist
            cy = (y1 + y2) / 2 + py * bend * dist
            approx_len = dist * (1.0 + abs(bend) * 0.9)
            steps = max(8, int(approx_len / 15))
            lit = (i + 1) in self.unlocked_levels and (i + 2) in self.unlocked_levels
            col = (80, 158, 235) if lit else (46, 64, 96)
            for s in range(steps + 1):
                t = s / steps
                bx = (1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t ** 2 * x2
                by = (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t ** 2 * y2
                pygame.draw.circle(surface, col, (round(bx), round(by)), 2)

        # Планеты
        r = self._radius(w, h)
        pw = min(176, max(136, int(w * 0.175)))
        for i, ((px, py), sprite) in enumerate(zip(positions, self._planet_sprites)):
            level = i + 1
            unlocked = level in self.unlocked_levels
            completed = level in self.completed_levels
            hovered = self.hover_idx == i
            rb = self._planet_body_r[i] if i < len(self._planet_body_r) else r
            sprite_y = py - sprite.get_height() // 2

            if completed:
                # Пройденная планета — СТАТИЧНОЕ спокойное кольцо без пульсации
                pygame.draw.circle(surface, (45, 115, 82), (px, py), rb + 11, width=1)
                pygame.draw.circle(surface, (75, 205, 130), (px, py), rb + 6, width=2)
            elif unlocked:
                # Только НЕпройденные открытые планеты пульсируют
                pulse = rb + 10 + round(4 * math.sin(now * 0.0045))
                pulse_col = (255, 205, 95) if (hovered or self.selected_level == level) else (85, 195, 255)
                pygame.draw.circle(surface, pulse_col, (px, py), pulse, width=3)

            if unlocked:
                surface.blit(sprite, (px - sprite.get_width() // 2, sprite_y))
                if completed:
                    _draw_check_badge(surface, (px + rb - 3, py - rb + 3), r=10)
            else:
                dimmed = sprite.copy()
                dimmed.fill((85, 95, 118, 255), special_flags=pygame.BLEND_RGBA_MULT)
                surface.blit(dimmed, (px - dimmed.get_width() // 2, sprite_y))
                _draw_lock(surface, (px, py))

            # Статичное тонкое выделение выбранного пунктом с клавиатуры пункта (не пульсирует)
            if self.selected_level == level and unlocked and not completed:
                pass

            if completed:
                tag = "Пройдено"
                tag_col = (110, 240, 165)
                border_col = (70, 200, 130)
            elif unlocked:
                tag = "Не пройдено"
                tag_col = (255, 210, 105)
                border_col = (85, 175, 245)
            else:
                tag = "Закрыто"
                tag_col = (115, 120, 140)
                border_col = (60, 70, 95)

            pill_dy = self._planet_pill_dy[i] if i < len(self._planet_pill_dy) else (r + 10)
            pill = pygame.Rect(px - pw // 2, py + pill_dy, pw, 64)
            plate = pygame.Surface(pill.size, pygame.SRCALPHA)
            pygame.draw.rect(plate, (12, 20, 38, 230), plate.get_rect(), border_radius=11)
            pygame.draw.rect(plate, (*border_col, 180), plate.get_rect(), width=2 if (hovered and unlocked) else 1, border_radius=11)
            surface.blit(plate, pill.topleft)

            draw_text(surface, f"Уровень {level}", (px, pill.top + 4), 18, bold=True,
                      color=(235, 245, 255) if unlocked else (150, 160, 180), anchor="midtop", shadow=True)
            draw_text(surface, _PLANET_NAMES[i], (px, pill.top + 24), 13,
                      color=(180, 200, 228) if unlocked else (125, 135, 155), anchor="midtop")
            draw_text(surface, tag, (px, pill.top + 43), 13, bold=True, color=tag_col, anchor="midtop")

        # Космическая станция в нижней части карты: высокий спрайт слева, подпись и кнопка справа
        st_rect = _station_zone_rect(w, h)
        self._station_rect = st_rect
        st_hover = st_rect.inflate(0, 24).collidepoint(pygame.mouse.get_pos()) or self.station_hovered
        draw_panel(surface, st_rect, accent=(100, 220, 250) if st_hover else (85, 145, 220), alpha=238, radius=16)
        station_img = self._station_sprite or build_space_station_sprite()

        # Мягкое свечение под станцией на панели
        glow_pad = pygame.Surface((st_rect.width, st_rect.height), pygame.SRCALPHA)
        pygame.draw.ellipse(glow_pad, (45, 120, 200, 40), (12, st_rect.height - 32, 120, 24))
        surface.blit(glow_pad, st_rect.topleft)

        draw_h = min(150, st_rect.height + 8)
        draw_w = round(station_img.get_width() * (draw_h / station_img.get_height()))
        st_draw = pygame.transform.smoothscale(station_img, (draw_w, draw_h))
        surface.blit(st_draw, st_draw.get_rect(center=(st_rect.left + 66, st_rect.top + 62)))

        text_cx = st_rect.left + 132 + (st_rect.width - 146) // 2
        draw_text(surface, "Космическая станция", (text_cx, st_rect.top + 26), 17,
                  (150, 240, 255) if st_hover else (215, 238, 255), bold=True, anchor="midtop", shadow=True)
        draw_text(surface, "Улучшения корабля", (text_cx, st_rect.top + 56), 13, (150, 205, 240), anchor="midtop", shadow=False)
        open_btn = pygame.Rect(st_rect.right - 158, st_rect.top + 86, 144, 30)
        draw_button(surface, open_btn, "Открыть (E)", accent=(95, 195, 240) if st_hover else (85, 155, 225),
                    hover=st_hover, size=13)

        # Кнопка возврата в меню
        self._back_rect = pygame.Rect(w - 200, h - 62, 174, 44)
        draw_button(surface, self._back_rect, "В главное меню", accent=(95, 150, 220),
                    hover=self._back_rect.collidepoint(pygame.mouse.get_pos()), size=18)
        draw_text(surface, "Esc: меню", (24, h - 36), 14, (140, 158, 190), anchor="topleft")

        # Сообщение-заметка (например, закрытый сектор) — над кнопкой станции, чтобы не закрывать её
        if now < self.notice_until and self.notice:
            draw_text(surface, self.notice, (st_rect.centerx, st_rect.top - 30), 17,
                      (255, 195, 105), bold=True, shadow=True, anchor="midtop")

        # Поздравительный баннер после перехода с пройденного уровня (+200 кред.)
        self._banner_rect = self._banner_rect_for(w, h)
        if now < self.banner_until and self.banner_text:
            br = self._banner_rect
            draw_panel(surface, br, accent=(110, 235, 160), alpha=246, radius=12, brackets=False)
            pygame.draw.rect(surface, (150, 255, 185), br, width=2, border_radius=12)
            text_max_w = br.width - (150 if self.banner_bonus else 28)
            txt_size = 16 if len(self.banner_text) < 48 else 14
            draw_text(surface, self.banner_text, (br.left + 16, br.centery), txt_size,
                      (235, 255, 240), bold=True, anchor="midleft", shadow=False)
            _ = text_max_w
            if self.banner_bonus:
                chip = pygame.Rect(br.right - 136, br.top + 6, 126, br.height - 12)
                draw_button(surface, chip, f"+{self.banner_bonus} кред.", accent=(110, 225, 120), enabled=True, size=15)
