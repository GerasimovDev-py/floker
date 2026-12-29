"""Обработка столкновений, урона и сплеша ракет."""

import math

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


def _kill_dead(asteroids: list[Asteroid]) -> int:
    dead = [a for a in asteroids if a.hp <= 0]
    for a in dead:
        asteroids.remove(a)
    return len(dead)


def handle_bullet_hits(
    bullets: list[Bullet], asteroids: list[Asteroid]
) -> tuple[int, list[tuple[int, int, int]], list[tuple[int, int, int]], list[tuple[int, int]]]:
    """Возвращает (убито, сплеши (x,y,r), погибшие астероиды (x,y,size), искры попаданий (x,y))."""
    kills = 0
    splashes: list[tuple[int, int, int]] = []
    dead_spots: list[tuple[int, int, int]] = []
    impacts: list[tuple[int, int]] = []

    def collect_dead() -> int:
        nonlocal kills
        dead = [a for a in asteroids if a.hp <= 0]
        for a in dead:
            dead_spots.append((a.rect.centerx, a.rect.centery, a.rect.width))
            asteroids.remove(a)
        kills += len(dead)
        return len(dead)

    for b in bullets[:]:
        hit_ast: Asteroid | None = None
        for a in asteroids[:]:
            if b.rect.colliderect(a.rect):
                hit_ast = a
                break
        if hit_ast is None:
            continue

        if b in bullets:
            bullets.remove(b)
        impacts.append(b.rect.center)

        if b.is_rocket:
            cx, cy = hit_ast.rect.center
            r = b.splash_radius
            for a in asteroids[:]:
                dist = math.hypot(a.rect.centerx - cx, a.rect.centery - cy)
                if dist <= r + a.rect.width / 2:
                    a.hp -= b.damage
            collect_dead()
            splashes.append((cx, cy, r))
        else:
            hit_ast.hp -= b.damage
            collect_dead()

    return kills, splashes, dead_spots, impacts
