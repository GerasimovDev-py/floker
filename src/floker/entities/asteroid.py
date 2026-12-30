"""Астероиды."""

import random

import pygame

from ..constants import ASTEROID_HP, ASTEROID_SPEED
from ..sprites import build_asteroid_sprite
from ..textures import get_scaled_texture


class Asteroid:
    def __init__(self, x: int, size: int, speed: float = ASTEROID_SPEED) -> None:
        self.rect = pygame.Rect(x, -size, size, size)
        self.y = float(-size)
        self.hp = ASTEROID_HP
        self.speed = float(speed)
        rng = random.Random()

        variant = rng.randrange(8)
        box = int(size * 2.5)
        self._image = get_scaled_texture(f"asteroids/asteroid_{variant}.png", box, box)
        if self._image is None:
            self._image, _ = build_asteroid_sprite(size, rng)
        self.angle = rng.uniform(0, 360)
        self.spin = rng.uniform(-0.4, 0.4)  # медленное вращение скалы в полёте

    def update(self) -> None:
        # Дробная накопительная координата: ускорение между волнами не съедается int-округлением Rect
        self.y += self.speed
        self.rect.y = round(self.y)
        self.angle = (self.angle + self.spin) % 360

    def is_offscreen(self, screen_height: int) -> bool:
        return self.rect.top > screen_height

    def draw(self, surface: pygame.Surface) -> None:
        rotated = pygame.transform.rotozoom(self._image, self.angle, 1.0)
        surface.blit(rotated, rotated.get_rect(center=self.rect.center))
