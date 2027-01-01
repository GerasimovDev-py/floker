"""Живой космический фон: туманности, параллакс звёзд и мягкая виньетка."""

import random

import pygame

from ..sprites import make_glow_texture
from ..textures import get_scaled_texture, get_texture


class SpaceBackground:
    """Многослойный фон космоса, который плавно движется и подходит под любое разрешение."""

    def __init__(self) -> None:
        self._size = (0, 0)
        self._layers: list[list[dict]] = []
        self._nebulas: list[tuple[pygame.Surface, float, float]] = []
        self._vignette: pygame.Surface | None = None
        self._last_tick = 0
        self._theme_color: tuple[int, int, int] | None = None

    def set_theme_color(self, color: tuple[int, int, int] | None) -> None:
        """Задаёт цвет планеты для туманностей/фона боя (None — стандартный синий космос). Звёзды и слои не трогаются."""
        color = tuple(int(max(0, min(255, c))) for c in color) if color is not None else None
        if color == self._theme_color:
            return
        self._theme_color = color
        w, h = self._size
        if w > 0 and h > 0:
            # Перестраиваем только туманности под новый цвет — звёзды и виньетка сохраняются как есть
            self._rebuild_nebulas(w, h)

    def _rebuild_nebulas(self, w: int, h: int) -> None:
        glow_blue = make_glow_texture(220, (30, 65, 165))
        glow_violet = make_glow_texture(220, (95, 30, 150))
        glow_teal = make_glow_texture(200, (20, 95, 110))
        nb_w, nb_h = max(360, w // 2), max(300, int(h * 0.62))
        nb_vw, nb_vh = int(nb_w * 0.9), int(nb_h * 0.95)
        nb_tw, nb_th = int(nb_w * 0.8), int(nb_h * 0.8)

        if self._theme_color is None:
            self._nebulas = [
                (get_scaled_texture("glows/nebula_blue.png", nb_w, nb_h, alpha=False) or pygame.transform.smoothscale(glow_blue, (nb_w, nb_h)), 0.08, 0.22),
                (get_scaled_texture("glows/nebula_violet.png", nb_vw, nb_vh, alpha=False) or pygame.transform.smoothscale(glow_violet, (nb_vw, nb_vh)), 0.62, 0.16),
                (get_scaled_texture("glows/nebula_teal.png", nb_tw, nb_th, alpha=False) or pygame.transform.smoothscale(glow_teal, (nb_tw, nb_th)), 0.36, 0.58),
            ]
            return

        r, g, b = self._theme_color
        # Три оттенка одного цвета планеты (яркий, тёмный насыщенный, средний) — все туманности в цвет планеты
        c1 = (min(255, round(r * 0.55)), min(255, round(g * 0.55)), min(255, round(b * 0.55)))
        c2 = (min(255, round(r * 0.72 + 18)), min(255, round(g * 0.72 + 10)), min(255, round(b * 0.72)))
        c3 = (min(255, round(r * 0.38)), min(255, round(g * 0.38)), min(255, round(b * 0.38)))
        s1 = pygame.transform.smoothscale(make_glow_texture(220, c1), (nb_w, nb_h))
        s2 = pygame.transform.smoothscale(make_glow_texture(220, c2), (nb_vw, nb_vh))
        s3 = pygame.transform.smoothscale(make_glow_texture(220, c3), (nb_tw, nb_th))
        self._nebulas = [(s1, 0.08, 0.22), (s2, 0.62, 0.16), (s3, 0.36, 0.58)]

    def _build(self, w: int, h: int) -> None:
        self._size = (w, h)
        rng = random.Random(2026)
        specs = [
            (max(60, w * h // 16000), 10.0, 1, (125, 145, 195)),   # дальние звёзды
            (max(32, w * h // 36000), 24.0, 1, (175, 200, 255)),   # средние
            (max(12, w * h // 90000), 46.0, 2, (235, 245, 255)),   # яркие передние
        ]
        self._layers = []
        for count, speed, rad, col in specs:
            stars = [{"x": rng.uniform(0, w), "y": rng.uniform(0, h), "speed": speed * rng.uniform(0.8, 1.25), "r": rad, "col": col, "phase": rng.uniform(0, 6.28)} for _ in range(count)]
            self._layers.append(stars)

        # Крупные мягкие цветные туманности (в зависимости от выбранной планеты)
        self._rebuild_nebulas(w, h)

        # Виньетка по краям экрана (затемнение углов для глубины)
        vig = pygame.Surface((w, h), pygame.SRCALPHA)
        # Полупрозрачные мягкие полосы у верхнего края
        for y in range(80):
            a = round(55 * (1 - y / 80) ** 2)
            pygame.draw.line(vig, (2, 4, 12, a), (0, y), (w, y))
        self._vignette = vig

    def draw(self, surface: pygame.Surface, speed_mult: float = 1.0) -> None:
        w, h = surface.get_size()
        if self._size != (w, h) or not self._layers:
            self._build(w, h)

        now = pygame.time.get_ticks()
        dt = (now - self._last_tick) / 1000.0 if self._last_tick else 0.016
        self._last_tick = now
        dt = min(0.05, max(0.0, dt))

        # Глубокий космический фон: тёмный градиент, подкрашенный цветом выбранной планеты (если задан)
        surface.fill((5, 8, 20))
        th = self._theme_color
        for y in range(0, h, 8):
            t = y / h
            col = (round(10 - 5 * t), round(15 - 8 * t), round(32 - 14 * t))
            if th is not None:
                k = 0.16 * (1.0 - 0.45 * t)
                col = (
                    min(255, round(col[0] + th[0] * k)),
                    min(255, round(col[1] + th[1] * k)),
                    min(255, round(col[2] + th[2] * k)),
                )
            pygame.draw.rect(surface, col, (0, y, w, min(8, h - y)))

        for glow_surf, rx, ry in self._nebulas:
            dx = int(rx * w + math_sin_drift(now, rx) * w * 0.03) - glow_surf.get_width() // 2
            dy = int(ry * h) - glow_surf.get_height() // 2
            surface.blit(glow_surf, (dx, dy), special_flags=pygame.BLEND_RGB_ADD)

        for layer in self._layers:
            for s in layer:
                s["y"] += s["speed"] * speed_mult * dt
                if s["y"] > h + 4:
                    s["y"] = -4
                    s["x"] = random.uniform(0, w)
                px, py = round(s["x"]), round(s["y"])
                r = s["r"]
                if r == 1:
                    pygame.draw.circle(surface, s["col"], (px, py), 1)
                elif get_texture("ui/star.png") is not None:
                    star = get_texture("ui/star.png")
                    surface.blit(star, star.get_rect(center=(px, py)))
                else:
                    pygame.draw.circle(surface, (55, 70, 120), (px, py), r + 3)
                    pygame.draw.circle(surface, s["col"], (px, py), r)
                    # Крестовый блик на яркой звезде
                    pygame.draw.line(surface, (150, 175, 230), (px - 6, py), (px + 6, py), 1)
                    pygame.draw.line(surface, (150, 175, 230), (px, py - 6), (px, py + 6), 1)

        if self._vignette is not None:
            surface.blit(self._vignette, (0, 0))


def math_sin_drift(now: int, seed: float) -> float:
    import math

    return math.sin(now * 0.00008 + seed * 10)
