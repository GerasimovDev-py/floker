"""Пули игрока."""

import math

import pygame

from ..constants import BULLET_SPEED
from ..sprites import get_bolt_sprite


class Bullet:
    def __init__(
        self, center_x: int, center_y: int, direction: tuple[float, float]
    ) -> None:
        self.x = float(center_x)
        self.y = float(center_y)
        self.vx = direction[0] * BULLET_SPEED
        self.vy = direction[1] * BULLET_SPEED
        self.rect = pygame.Rect(0, 0, 10, 10)
        self.rect.center = (center_x, center_y)

    def update(self) -> None:
        self.x += self.vx
        self.y += self.vy
        self.rect.center = (round(self.x), round(self.y))

    def is_offscreen(self, width: int, height: int) -> bool:
        return (
            self.rect.right < 0
            or self.rect.left > width
            or self.rect.bottom < 0
            or self.rect.top > height
        )

    def draw(self, surface: pygame.Surface) -> None:
        angle_deg = math.degrees(math.atan2(self.vy, self.vx))
        bolt = get_bolt_sprite(angle_deg)
        surface.blit(bolt, bolt.get_rect(center=self.rect.center), special_flags=pygame.BLEND_RGB_ADD)
