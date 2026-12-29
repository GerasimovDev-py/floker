"""Турели на базе игрока (до 6 штук)."""

import math

import pygame

from ..constants import TURRET_FIRE_INTERVAL_MS


class Turret:
    def __init__(self, slot_index: int) -> None:
        self.slot_index = slot_index
        self.last_shot = -TURRET_FIRE_INTERVAL_MS  # готова к бою сразу после постройки
        self.angle = -math.pi / 2
        self.beam_end: tuple[int, int] | None = None
        self.beam_until = 0

    @property
    def interval(self) -> int:
        return TURRET_FIRE_INTERVAL_MS

    def draw(self, surface: pygame.Surface, x: int, base_top: int, now: int) -> None:
        cy = base_top - 8
        # Основание турели
        pygame.draw.circle(surface, (35, 55, 80), (x, cy), 13)
        pygame.draw.circle(surface, (110, 190, 255), (x, cy), 13, width=2)

        # Стволы, повёрнутые на цель
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        for off in (-3.5, 3.5):
            bx = x + side[0] * off
            by = cy + side[1] * off
            ex = bx + fwd[0] * 23
            ey = by + fwd[1] * 23
            pygame.draw.line(surface, (150, 210, 255), (bx, by), (ex, ey), 4)
            pygame.draw.line(surface, (235, 250, 255), (bx, by), (ex, ey), 2)

        pygame.draw.circle(surface, (90, 235, 255), (x, cy), 5)
        pygame.draw.circle(surface, (220, 255, 255), (x, cy), 2)

        # Короткая лазерная вспышка при попадании
        if self.beam_end is not None and now < self.beam_until:
            muzzle = (round(x + fwd[0] * 24), round(cy + fwd[1] * 24))
            pygame.draw.line(surface, (70, 200, 255), muzzle, self.beam_end, 5)
            pygame.draw.line(surface, (230, 255, 255), muzzle, self.beam_end, 2)
            pygame.draw.circle(surface, (160, 240, 255), self.beam_end, 12)
