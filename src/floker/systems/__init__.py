"""Игровые системы: спавн, волны и столкновения."""

from .collisions import check_player_hit, collect_buffs, handle_bullet_hits
from .spawner import spawn_asteroid, spawn_buffs
from .waves import WaveManager

__all__ = [
    "WaveManager",
    "check_player_hit",
    "collect_buffs",
    "handle_bullet_hits",
    "spawn_asteroid",
    "spawn_buffs",
]
