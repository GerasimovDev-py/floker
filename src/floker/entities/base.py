"""База игрока внизу экрана с запасом здоровья."""

import pygame

from ..constants import (
    BASE_DAMAGE,
    BASE_HEIGHT,
    BASE_MAX_HP,
    HEIGHT,
    WHITE,
    WIDTH,
)
from ..sprites import make_glow_texture
from ..ui.fonts import draw_text

_turret_cache: pygame.Surface | None = None
_cyan_glow: pygame.Surface | None = None


def _build_turret() -> pygame.Surface:
    surf = pygame.Surface((32, 26), pygame.SRCALPHA)
    for bx in (11, 19):
        pygame.draw.rect(surf, (72, 82, 98), (bx - 2, 0, 4, 14))
        pygame.draw.rect(surf, (150, 165, 185), (bx - 2, 0, 2, 13))
        pygame.draw.rect(surf, (40, 46, 58), (bx - 2, 0, 4, 2))
    pts = [(4, 25), (4, 17), (9, 10), (23, 10), (28, 17), (28, 25)]
    pygame.draw.polygon(surf, (74, 88, 110), pts)
    pygame.draw.polygon(surf, (130, 150, 180), [(9, 10), (23, 10), (25, 14), (7, 14)])
    pygame.draw.polygon(surf, (35, 42, 56), pts, width=1)
    pygame.draw.rect(surf, (50, 60, 76), (2, 22, 28, 4))
    pygame.draw.circle(surf, (90, 230, 255), (16, 15), 3)
    pygame.draw.circle(surf, (210, 250, 255), (16, 15), 1)
    return surf


def _build_body(width: int) -> pygame.Surface:
    surf = pygame.Surface((width, BASE_HEIGHT), pygame.SRCALPHA)
    for y in range(BASE_HEIGHT):
        t = y / BASE_HEIGHT
        r = round(48 - 24 * t)
        g = round(60 - 30 * t)
        b = round(80 - 36 * t)
        pygame.draw.line(surf, (r, g, b), (0, y), (width, y))

    for x in range(0, width, 40):
        pygame.draw.line(surf, (18, 24, 34), (x, 4), (x, BASE_HEIGHT))
        pygame.draw.line(surf, (75, 92, 118), (x + 1, 4), (x + 1, BASE_HEIGHT))
        pygame.draw.circle(surf, (120, 138, 165), (x + 4, 6), 1)

    pygame.draw.rect(surf, (95, 115, 145), (0, 0, width, 4))
    pygame.draw.line(surf, (175, 195, 220), (0, 0), (width, 0), 1)

    for start_x in (6, width - 58):
        for i in range(0, 50, 10):
            pts = [(start_x + i, BASE_HEIGHT - 1), (start_x + i + 5, BASE_HEIGHT - 1),
                   (start_x + i + 10, BASE_HEIGHT - 5), (start_x + i + 5, BASE_HEIGHT - 5)]
            pygame.draw.polygon(surf, (200, 160, 40), pts)
    return surf


class Base:
    def __init__(self) -> None:
        global _turret_cache, _cyan_glow
        if _turret_cache is None:
            _turret_cache = _build_turret()
            _cyan_glow = make_glow_texture(20, (60, 200, 255))

        self.max_hp = BASE_MAX_HP
        self.hp = self.max_hp
        self.height = BASE_HEIGHT
        self._body: pygame.Surface | None = None
        self._body_w = 0
        self._turrets_x: list[int] = []
        self.rect = pygame.Rect(0, HEIGHT - self.height, WIDTH, self.height)
        self.sync_screen(WIDTH, HEIGHT)

    def sync_screen(self, w: int, h: int) -> None:
        self.rect = pygame.Rect(0, h - self.height, w, self.height)
        if w != self._body_w or self._body is None:
            self._body = _build_body(w)
            self._body_w = w
            self._turrets_x = list(range(28, max(29, w - 28), 72))

    def take_damage(self, amount: int = BASE_DAMAGE) -> None:
        self.hp = max(0, self.hp - amount)

    @property
    def is_destroyed(self) -> bool:
        return self.hp <= 0

    def draw(self, surface: pygame.Surface) -> None:
        glow = pygame.transform.smoothscale(_cyan_glow, (max(200, surface.get_width() // 4), 36))
        for gx in range(60, surface.get_width(), 150):
            surface.blit(glow, glow.get_rect(center=(gx, self.rect.top)), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.line(surface, (90, 220, 255), (0, self.rect.top - 1), (surface.get_width(), self.rect.top - 1), 2)

        for tx in self._turrets_x:
            surface.blit(_turret_cache, (tx - 16, self.rect.top - 21))
        surface.blit(self._body, (0, self.rect.top))

        bar_rect = pygame.Rect(16, self.rect.top + 6, self.rect.width - 32, 19)
        hp_ratio = self.hp / self.max_hp
        if hp_ratio > 0.5:
            c_top, c_bot = (110, 245, 125), (35, 155, 60)
        elif hp_ratio > 0.25:
            c_top, c_bot = (255, 225, 90), (195, 135, 20)
        else:
            c_top, c_bot = (255, 105, 95), (180, 30, 30)

        pygame.draw.rect(surface, (14, 18, 26), bar_rect, border_radius=4)
        inner = bar_rect.inflate(-4, -4)
        fill_w = round(inner.width * hp_ratio)
        if fill_w > 0:
            fill = pygame.Rect(inner.x, inner.y, fill_w, inner.height)
            pygame.draw.rect(surface, c_bot, fill)
            pygame.draw.rect(surface, c_top, pygame.Rect(fill.x, fill.y, fill.w, fill.h // 2))

        seg_step = inner.width / 10
        for i in range(1, 10):
            sx = round(inner.x + i * seg_step)
            pygame.draw.line(surface, (15, 20, 28), (sx, inner.y), (sx, inner.bottom), 1)

        pygame.draw.rect(surface, (170, 195, 225), bar_rect, width=1, border_radius=4)

        draw_text(
            surface, f"БАЗА   {self.hp} / {self.max_hp} HP", bar_rect.center,
            17, WHITE, bold=True, shadow=True, anchor="center",
        )
