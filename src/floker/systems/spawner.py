"""Создание астероидов и бонусов."""

import random

import pygame

from ..constants import (
    ASTEROID_SIZE,
    ASTEROID_SPEED,
    BUFF_SPAWN_CHANCE,
    BUFF_SIZE,
    MAX_FALLING_BUFFS,
)
from ..entities.asteroid import Asteroid
from ..entities.buff import Buff


def _screen_width() -> int:
    disp = pygame.display.get_surface()
    return disp.get_width() if disp else 800


def spawn_asteroid(
    asteroids: list[Asteroid], speed: float = ASTEROID_SPEED
) -> None:
    """Добавляет на экран ровно один астероид фиксированного размера."""
    x = random.randint(0, _screen_width() - ASTEROID_SIZE)
    asteroids.append(Asteroid(x, ASTEROID_SIZE, speed))


def spawn_buffs(buffs: list[Buff]) -> None:
    if len(buffs) >= MAX_FALLING_BUFFS:
        return
    if random.randint(1, BUFF_SPAWN_CHANCE) == 1:
        x = random.randint(0, _screen_width() - BUFF_SIZE)
        buffs.append(Buff(x))
