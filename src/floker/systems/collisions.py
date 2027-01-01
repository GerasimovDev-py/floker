"""Обработка столкновений, урона и сплеша ракет."""

import math

from ..constants import ROCKET_PROXIMITY_RADIUS
from ..entities.asteroid import Asteroid
from ..entities.buff import Buff
from ..entities.bullet import Bullet
from ..entities.enemy import EnemyFighter
from ..entities.missile import BaseMissile
from ..entities.player import Player


def collect_buffs(player: Player, buffs: list[Buff]) -> list[Buff]:
    """Убирает подобранные кораблём бонусы из списка и возвращает сами объекты (чтобы применить их тип)."""
    collected: list[Buff] = []
    for buff in buffs[:]:
        if buff.rect.colliderect(player.rect):
            buffs.remove(buff)
            collected.append(buff)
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
            if b.is_rocket and math.hypot(a.rect.centerx - b.x, a.rect.centery - b.y) <= ROCKET_PROXIMITY_RADIUS:
                hit_ast = a
                break
        if hit_ast is None:
            continue

        if b in bullets:
            bullets.remove(b)
        impacts.append(b.rect.center)

        if b.is_rocket:
            cx, cy = b.rect.center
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


def handle_bullets_vs_enemies(
    bullets: list[Bullet], enemies: list[EnemyFighter], now: int
) -> tuple[list[tuple[int, int, int]], list[tuple[int, int]]]:
    """Обрабатывает попадания снарядов игрока по истребителям (урон и ракетный сплеш).

    Уничтожение трофеев и выдача кредитов централизованно выполняется в Game, чтобы каждый
    сбитый истребитель награждался ровно один раз независимо от источника урона.
    Возвращает (фиолетовые сплеши ракет (x, y, r), искры попаданий (x, y)).
    """
    splashes: list[tuple[int, int, int]] = []
    impacts: list[tuple[int, int]] = []

    for b in bullets[:]:
        hit_enemy: EnemyFighter | None = None
        for e in enemies:
            if e.hp <= 0:
                continue
            if e.collides_rect(b.rect) or (
                b.is_rocket and math.hypot(e.rect.centerx - b.rect.centerx, e.rect.centery - b.rect.centery) <= ROCKET_PROXIMITY_RADIUS
            ):
                hit_enemy = e
                break
        if hit_enemy is None:
            continue

        if b in bullets:
            bullets.remove(b)
        impacts.append(b.rect.center)

        if b.is_rocket:
            cx, cy = b.rect.center
            r = b.splash_radius
            for e in enemies:
                if e.hp <= 0:
                    continue
                dist = math.hypot(e.x - cx, e.y - cy) if hasattr(e, "x") else math.hypot(e.rect.centerx - cx, e.rect.centery - cy)
                if dist <= r + e.rect.width / 3:
                    e.take_damage(b.damage, now, (cx, cy))
            splashes.append((cx, cy, r))
        else:
            hit_enemy.take_damage(b.damage, now, b.rect.center)

    return splashes, impacts


def handle_bullets_vs_missiles(
    bullets: list[Bullet], missiles: list[BaseMissile]
) -> tuple[list[tuple[int, int, int]], list[tuple[int, int]]]:
    """Перехват ракет фрегата снарядами игрока. Уничтожение и награды — в Game.

    Возвращает (сплеши ракет (x, y, r), искры попаданий (x, y)).
    """
    splashes: list[tuple[int, int, int]] = []
    impacts: list[tuple[int, int]] = []

    for b in bullets[:]:
        hit_m: BaseMissile | None = None
        for m in missiles:
            if m.hp <= 0:
                continue
            if b.rect.colliderect(m.rect) or (
                b.is_rocket and math.hypot(m.x - b.rect.centerx, m.y - b.rect.centery) <= ROCKET_PROXIMITY_RADIUS
            ):
                hit_m = m
                break
        if hit_m is None:
            continue

        if b in bullets:
            bullets.remove(b)
        impacts.append(b.rect.center)

        if b.is_rocket:
            cx, cy = b.rect.center
            r = b.splash_radius
            for m in missiles:
                if m.hp <= 0:
                    continue
                dist = math.hypot(m.x - cx, m.y - cy)
                if dist <= r + m.rect.width / 2:
                    m.take_damage(b.damage)
            splashes.append((cx, cy, r))
        else:
            hit_m.take_damage(b.damage)

    return splashes, impacts
