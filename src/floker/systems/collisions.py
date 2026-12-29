"""Обработка столкновений."""

from ..entities.asteroid import Asteroid
from ..entities.buff import Buff
from ..entities.bullet import Bullet
from ..entities.player import Player


def collect_buffs(player: Player, buffs: list[Buff]) -> int:
    """Подбирает бонусы, вернув количество собранных за кадр."""
    collected = 0
    for buff in buffs[:]:
        if buff.rect.colliderect(player.rect):
            buffs.remove(buff)
            collected += 1
    return collected


def check_player_hit(player: Player, asteroids: list[Asteroid]) -> bool:
    return any(a.rect.colliderect(player.rect) for a in asteroids)


def handle_bullet_hits(bullets: list[Bullet], asteroids: list[Asteroid]) -> int:
    """Удаляет сбитые астероиды и пули, возвращая число уничтоженных астероидов."""
    kills = 0
    for b in bullets[:]:
        for a in asteroids[:]:
            if b.rect.colliderect(a.rect):
                if b in bullets:
                    bullets.remove(b)
                if a in asteroids:
                    asteroids.remove(a)
                kills += 1
                break
    return kills
