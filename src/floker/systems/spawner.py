"""Создание астероидов и бонусов."""

import random

import pygame

from ..constants import (
    ASTEROID_MAX_SIZE,
    ASTEROID_MIN_SIZE,
    ASTEROID_SPEED,
    BUFF_SPAWN_CHANCE,
    BUFF_SIZE,
)
from ..entities.asteroid import Asteroid
from ..entities.buff import Buff


def _screen_width() -> int:
    disp = pygame.display.get_surface()
    return disp.get_width() if disp else 800


def spawn_asteroid(
    asteroids: list[Asteroid], speed: int = ASTEROID_SPEED
) -> None:
    """Добавляет на экран ровно один астероид."""
    size = random.randint(ASTEROID_MIN_SIZE, ASTEROID_MAX_SIZE)
    x = random.randint(0, _screen_width() - size)
    asteroids.append(Asteroid(x, size, speed))


def spawn_buffs(buffs: list[Buff]) -> None:
    if random.randint(1, BUFF_SPAWN_CHANCE) == 1:
        x = random.randint(0, _screen_width() - BUFF_SIZE)
        buffs.append(Buff(x))
