"""База игрока внизу экрана с запасом здоровья."""

import pygame

from ..constants import (
    BASE_DAMAGE,
    BASE_HEIGHT,
    BASE_MAX_HP,
    FOUNDATION_HEIGHT,
    HEIGHT,
    WHITE,
    WIDTH,
)
from ..sprites import make_glow_texture
from ..textures import get_texture
from ..ui.fonts import draw_text

_cyan_glow: pygame.Surface | None = None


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
        global _cyan_glow
        if _cyan_glow is None:
            _cyan_glow = get_texture("glows/cyan_glow.png", alpha=False) or make_glow_texture(20, (60, 200, 255))

        self.max_hp = BASE_MAX_HP
        self.hp = self.max_hp
        self.height = BASE_HEIGHT
        self.foundation_height = FOUNDATION_HEIGHT
        self._body: pygame.Surface | None = None
        self._body_w = 0
        self._foundation: pygame.Surface | None = None
        self._foundation_w = 0
        self._glow_strip: pygame.Surface | None = None
        self._glow_strip_w = 0
        self.hit_flash_until = 0
        self.rect = pygame.Rect(0, HEIGHT - self.height, WIDTH, self.height)
        self.sync_screen(WIDTH, HEIGHT)

    @property
    def deck_top(self) -> int:
        """Верхняя палуба металлического фундамента, на которой стоят турели и патрулируют солдаты."""
        return self.rect.top - self.foundation_height

    def sync_screen(self, w: int, h: int) -> None:
        self.rect = pygame.Rect(0, h - self.height, w, self.height)
        if w != self._body_w or self._body is None:
            tile = get_texture("base/body_tile.png")
            if tile is not None:
                body = pygame.Surface((w, self.height), pygame.SRCALPHA)
                tw = tile.get_width()
                for tx in range(0, w, tw):
                    body.blit(tile, (tx, 0))
                hazard = get_texture("base/hazard_strip.png")
                if hazard is not None:
                    body.blit(hazard, (6, self.height - 6))
                    body.blit(hazard, (w - 58, self.height - 6))
                self._body = body
            else:
                self._body = _build_body(w)
            self._body_w = w
        if w != self._foundation_w or self._foundation is None:
            ftile = get_texture("base/foundation_tile.png")
            if ftile is not None and ftile.get_height() == self.foundation_height + 20:
                found = pygame.Surface((w, self.foundation_height + 20), pygame.SRCALPHA)
                fw = ftile.get_width()
                for tx in range(0, w, fw):
                    found.blit(ftile, (tx, 0))
                self._foundation = found
            else:
                self._foundation = _build_foundation(w, self.foundation_height)
            self._foundation_w = w

    def take_damage(self, amount: int = BASE_DAMAGE) -> None:
        self.hp = max(0, self.hp - amount)
        self.hit_flash_until = pygame.time.get_ticks() + 260

    @property
    def is_destroyed(self) -> bool:
        return self.hp <= 0

    def draw_front_handrail(self, surface: pygame.Surface) -> None:
        """Нижний передний поручень и световые маячки поверх палубы (после турелей и солдат)."""
        w = surface.get_width()
        deck_y = self.deck_top
        # Низкая передняя балка палубы из плитки спрайта
        ht = get_texture("base/handrail_tile.png")
        if ht is not None:
            tw = ht.get_width()
            for tx in range(0, w, tw):
                surface.blit(ht, (tx, deck_y))
            return
        pygame.draw.rect(surface, (30, 38, 50), (0, deck_y + 4, w, 5))
        pygame.draw.line(surface, (148, 164, 184), (0, deck_y + 4), (w, deck_y + 4), 1)
        for x in range(48, w, 120):
            pygame.draw.circle(surface, (255, 185, 50), (x, deck_y + 6), 2)

    def draw(self, surface: pygame.Surface) -> None:
        now = pygame.time.get_ticks()
        w = surface.get_width()
        gw = max(200, w // 4)
        if self._glow_strip is None or self._glow_strip_w != gw:
            self._glow_strip = pygame.transform.smoothscale(_cyan_glow, (gw, 36))
            self._glow_strip_w = gw
        glow = self._glow_strip
        for gx in range(60, w, 150):
            surface.blit(glow, glow.get_rect(center=(gx, self.rect.top)), special_flags=pygame.BLEND_RGB_ADD)

        # Металлический фундамент с задними поручнями (турели и бойцы рисуются позже — стоят на нём)
        if self._foundation is not None:
            surface.blit(self._foundation, (0, self.deck_top - 20))
        # Передний корпус базы с HP-полоской рисуется поверх нижней кромки фундамента
        surface.blit(self._body, (0, self.rect.top))

        if now < self.hit_flash_until:
            flash = pygame.Surface((w, self.foundation_height + self.height + 20), pygame.SRCALPHA)
            flash.fill((255, 70, 50, 85))
            surface.blit(flash, (0, self.deck_top - 20))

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


def _build_foundation(width: int, height: int) -> pygame.Surface:
    """Металлическая платформа с рёбрами, заклёпками и задними защитными поручнями (высота ~height+20)."""
    rail_h = 20
    surf = pygame.Surface((width, height + rail_h), pygame.SRCALPHA)
    dy = rail_h  # координата верхней палубы внутри спрайта (снизу ляжет на deck_top..rect.top)

    # Задние поручни: вертикальные стойки и два металлических перила
    for x in range(8, width - 4, 76):
        pygame.draw.rect(surf, (62, 74, 92), (x, dy - 18, 4, 20))
        pygame.draw.line(surf, (152, 170, 192), (x + 1, dy - 17), (x + 1, dy + 1), 1)
    for ry in (dy - 16, dy - 8):
        pygame.draw.line(surf, (34, 42, 54), (0, ry + 1), (width, ry + 1), 3)
        pygame.draw.line(surf, (118, 134, 156), (0, ry), (width, ry), 2)

    # Металлическая палуба с градиентом и рифлением
    for y in range(dy, dy + height):
        t = (y - dy) / max(1, height - 1)
        col = (round(82 - 48 * t), round(94 - 54 * t), round(112 - 64 * t))
        pygame.draw.line(surf, col, (0, y), (width, y))

    # Несущие двутавровые балки и диагональные связи
    for x in range(0, width, 64):
        pygame.draw.rect(surf, (24, 30, 40), (x, dy + 4, 7, height - 4))
        pygame.draw.rect(surf, (98, 114, 136), (x + 1, dy + 4, 2, height - 4))
        pygame.draw.line(surf, (38, 48, 62), (x + 7, dy + 8), (min(width, x + 64), dy + height - 3), 2)
        pygame.draw.circle(surf, (168, 184, 204), (x + 3, dy + 8), 1)

    # Верхняя стальная плита палубы и жёлто-чёрная сигнальная кромка слева/справа
    pygame.draw.rect(surf, (38, 48, 62), (0, dy - 1, width, 6))
    pygame.draw.rect(surf, (166, 182, 202), (0, dy - 1, width, 2))
    for sx in (8, width - 70):
        for i in range(0, 56, 10):
            pts = [(sx + i, dy + 6), (sx + i + 5, dy + 6), (sx + i + 10, dy + 11), (sx + i + 5, dy + 11)]
            pygame.draw.polygon(surf, (214, 172, 46), pts)
    return surf
