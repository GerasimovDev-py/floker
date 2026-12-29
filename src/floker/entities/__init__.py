"""Игровые сущности."""

from .asteroid import Asteroid
from .base import Base
from .buff import Buff, FireRateBuff
from .bullet import Bullet
from .player import Player

__all__ = ["Asteroid", "Base", "Buff", "Bullet", "FireRateBuff", "Player"]
