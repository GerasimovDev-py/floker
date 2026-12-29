"""Пули и ракеты игрока."""

import math

import pygame

from ..constants import BULLET_HEIGHT, BULLET_SPEED, BULLET_WIDTH
from ..sprites import get_bolt_sprite


class Bullet:
    def __init__(
        self,
        center_x: int,
        center_y: int,
        direction: tuple[float, float],
        damage: int = 20,
        speed_mult: float = 1.0,
        is_rocket: bool = False,
        splash_radius: int = 0,
    ) -> None:
        self.x = float(center_x)
        self.y = float(center_y)
        speed = BULLET_SPEED * speed_mult * (0.78 if is_rocket else 1.0)
        self.vx = direction[0] * speed
        self.vy = direction[1] * speed
        self.damage = damage
        self.is_rocket = is_rocket
        self.splash_radius = splash_radius
        self.trail: list[tuple[int, int]] = []
        self.rect = pygame.Rect(0, 0, 14 if is_rocket else BULLET_WIDTH, 16 if is_rocket else BULLET_HEIGHT)
        self.rect.center = (center_x, center_y)

    def update(self) -> None:
        self.x += self.vx
        self.y += self.vy
        self.rect.center = (round(self.x), round(self.y))
        if self.is_rocket:
            self.trail.append(self.rect.center)
            if len(self.trail) > 16:
                self.trail.pop(0)

    def is_offscreen(self, width: int, height: int) -> bool:
        return (
            self.rect.right < 0
            or self.rect.left > width
            or self.rect.bottom < 0
            or self.rect.top > height
        )

    def draw(self, surface: pygame.Surface) -> None:
        if not self.is_rocket:
            angle_deg = math.degrees(math.atan2(self.vy, self.vx))
            bolt = get_bolt_sprite(angle_deg)
            surface.blit(bolt, bolt.get_rect(center=self.rect.center), special_flags=pygame.BLEND_RGB_ADD)
            return

        # Фиолетовый трассер ракеты
        n = len(self.trail)
        for i, pt in enumerate(self.trail):
            ratio = (i + 1) / max(1, n)
            r_outer = max(1, round(9 * ratio))
            pygame.draw.circle(surface, (70, 15, 105), pt, r_outer)
            pygame.draw.circle(surface, (155, 55, 235), pt, max(1, round(r_outer * 0.55)))

        # Корпус ракеты и яркий фиолетовый хвост
        angle = math.atan2(self.vy, self.vx)
        fwd = (math.cos(angle), math.sin(angle))
        side = (-math.sin(angle), math.cos(angle))
        cx, cy = self.rect.center
        nose = (cx + fwd[0] * 10, cy + fwd[1] * 10)
        left = (cx - fwd[0] * 7 + side[0] * 4.5, cy - fwd[1] * 7 + side[1] * 4.5)
        right = (cx - fwd[0] * 7 - side[0] * 4.5, cy - fwd[1] * 7 - side[1] * 4.5)
        pygame.draw.polygon(surface, (215, 150, 255), [nose, left, right])
        tail = (cx - fwd[0] * 14, cy - fwd[1] * 14)
        pygame.draw.circle(surface, (235, 170, 255), (round(tail[0]), round(tail[1])), 4)
        pygame.draw.circle(surface, (205, 85, 255), self.rect.center, 11, width=2)
