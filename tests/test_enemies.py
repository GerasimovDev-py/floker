"""Тесты вражеских лёгких истребителей: модель, ИИ, волновой выпуск, урон и награды."""

import math
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.constants import (
    ENEMY_BULLET_DAMAGE,
    ENEMY_BULLET_SPEED,
    ENEMY_FIRST_SPAWN_DELAY_MS,
    ENEMY_KILL_CREDITS,
)
from floker.entities import EnemyBullet, EnemyFighter, Player
from floker.entities.bullet import Bullet
from floker.sprites import get_enemy_light_sprite
from floker.systems.collisions import handle_bullets_vs_enemies
from floker.systems.waves import WaveManager


class EnemySpriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_reference_sprite_transparent_and_colored(self) -> None:
        sp = get_enemy_light_sprite()
        self.assertEqual(sp.get_size(), (64, 96))
        self.assertEqual(sp.get_at((0, 0)).a, 0)
        self.assertEqual(sp.get_at((63, 95)).a, 0)
        # Центральный фюзеляж непрозрачен, серебристый нос сверху, сопло внизу
        self.assertGreater(sp.get_at((32, 42)).a, 200)
        nose = sp.get_at((32, 8))
        self.assertGreater(min(nose.r, nose.g, nose.b), 150)
        bottom_glow = max(
            (sp.get_at((32, y)).r for y in range(78, 85)),
            default=0,
        )
        self.assertGreater(bottom_glow, 140)

    def test_fighter_draws_without_errors_at_angles_and_states(self) -> None:
        e = EnemyFighter(400, wave=4, rng=random.Random(1))
        e.state = "combat"
        surf = pygame.Surface((800, 600))
        for angle in (-math.pi, -math.pi / 2, 0.0, math.pi / 2, 2.4):
            e.angle = angle
            e.charging = True
            e.charge_ratio = 0.7
            e.draw(surf, 1000)
        e.hp = 20
        e.hit_flash_until = 2000
        e.draw(surf, 1100)
        b = EnemyBullet(400, 200, (0.0, 1.0))
        for _ in range(3):
            b.update()
        b.draw(surf)


class EnemyAIBehaviorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    @staticmethod
    def _player_at(x: int, y: int) -> Player:
        p = Player()
        p.rect.center = (x, y)
        return p

    def test_flies_to_middle_then_maneuvers_charges_and_shoots_player(self) -> None:
        sw, sh = 1280, 720
        player = self._player_at(640, 640)
        e = EnemyFighter(640, wave=4, difficulty="normal", anchor_rx=0.5, rng=random.Random(7))
        self.assertEqual(e.state, "entry")
        self.assertLess(e.y, 0)
        self.assertEqual(e.shots_fired, 0)

        now = 50_000
        entered_at = None
        saw_charge = False
        combat_xs: list[float] = []
        combat_ys: list[float] = []
        fired: list[EnemyBullet] = []
        for _ in range(950):  # ~15.2 секунды модельного времени
            now += 16
            shots = e.update(now, player, sw, sh, [], [e])
            if e.state == "combat" and entered_at is None:
                entered_at = now
            saw_charge = saw_charge or e.charging
            if e.state == "combat":
                combat_xs.append(e.x)
                combat_ys.append(e.y)
            fired.extend(shots)

        self.assertIsNotNone(entered_at)
        self.assertLess(entered_at, 62_000, "истребитель должен достигнуть середины, а не висеть на подлёте")
        # Середина верхней/центральной зоны (ниже верхнего HUD, выше корабля игрока)
        self.assertGreater(min(combat_ys), 190)
        self.assertLess(max(combat_ys), sh * 0.56)
        self.assertGreater(max(combat_xs) - min(combat_xs), 120, "истребитель обязан маневрировать по горизонтали")
        self.assertTrue(saw_charge, "перед залпом должна быть видна подготовка выстрела")
        self.assertGreaterEqual(len(fired), 4)
        self.assertTrue(all(b.vy > 0 for b in fired), "при игроке внизу вражеские снаряды летят в сторону игрока (вниз)")

    def test_aims_upward_when_player_flies_above(self) -> None:
        sw, sh = 1280, 720
        player = self._player_at(640, 620)
        e = EnemyFighter(640, wave=4, difficulty="normal", anchor_rx=0.5, rng=random.Random(12))
        now = 10_000
        for _ in range(400):
            now += 16
            e.update(now, player, sw, sh, [], [e])
            if e.state == "combat":
                break
        self.assertEqual(e.state, "combat")

        # Игрок резко поднялся над истребителем
        player.rect.center = (round(e.x), 90)
        upward_shots: list[EnemyBullet] = []
        for _ in range(250):
            now += 16
            upward_shots.extend(e.update(now, player, sw, sh, [], [e]))
        self.assertTrue(upward_shots)
        self.assertTrue(any(b.vy < 0 for b in upward_shots), "стволы наводятся на игрока и стреляют вверх, если он выше")

    def test_pause_time_shift_preserves_charge_timer(self) -> None:
        e = EnemyFighter(500, wave=4)
        e.state = "combat"
        e.next_shot_at = 50_000
        e.shift_time(10_000)
        self.assertEqual(e.next_shot_at, 60_000)
        # Сдвинутое время ещё не наступило — выстрела нет
        shots = e.update(59_000, self._player_at(500, 650), 1280, 720, [], [e])
        self.assertEqual(shots, [])


class EnemyWaveAndCombatTests(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_enemy_quota_schedule_and_wave_completion(self) -> None:
        self.assertEqual([WaveManager.enemy_quota(1, w) for w in (1, 2, 3)], [0, 2, 3])
        # Истребители начинаются со 2-й волны и растут с каждой волной: 2, 3, 4, 5...
        self.assertEqual(WaveManager.enemy_quota(1, 4), 4)
        self.assertEqual(WaveManager.enemy_quota(1, 5), 5)
        self.assertEqual(WaveManager.enemy_quota(1, 6), 6)
        self.assertEqual(WaveManager.enemy_quota(1, 8), 8)
        self.assertEqual(WaveManager.enemy_quota(1, 15), 15)
        quotas = [WaveManager.enemy_quota(1, w) for w in range(2, 16)]
        self.assertTrue(all(b > a for a, b in zip(quotas, quotas[1:])))
        self.assertEqual(WaveManager.enemy_quota(2, 2), 0, "на планете 2 нет истребителей уровня 1 — там разбойники")
        self.assertEqual(WaveManager.enemy_quota(1, 2), 2)

        w = WaveManager(level=1)
        w.wave = 2
        w._start_wave(0)
        self.assertEqual(w.enemy_total, 2)
        self.assertFalse(w.should_spawn_enemy(ENEMY_FIRST_SPAWN_DELAY_MS - 1))
        self.assertTrue(w.should_spawn_enemy(ENEMY_FIRST_SPAWN_DELAY_MS))
        self.assertFalse(w.should_spawn_enemy(ENEMY_FIRST_SPAWN_DELAY_MS + 1))

        w.spawned = w.total  # все астероиды волны уже выпущены и расстреляны
        self.assertFalse(w.update(20_000, [], 2.0, 900, active_enemies=1))
        # Даже без активных врагов волна не кончается, пока не выпущены все истребители квоты
        self.assertFalse(w.update(20_001, [], 2.0, 900, active_enemies=0))
        w.next_enemy_spawn_at = 20_002
        self.assertTrue(w.should_spawn_enemy(20_002))
        self.assertTrue(w.update(20_003, [], 2.0, 900, active_enemies=0))

    def test_game_spawns_fighters_from_wave_two_and_cleans_up(self) -> None:
        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "save.json")
            try:
                g._start_game(1)
                self.assertEqual(g.waves.enemy_total, 0)
                self.assertEqual(g.enemies, [])

                g.waves.wave = 2
                g.waves._start_wave(0)
                sw, sh = g.screen.get_size()
                g._spawn_scheduled_enemies(1000, sw)
                self.assertEqual(g.enemies, [])
                g._spawn_scheduled_enemies(ENEMY_FIRST_SPAWN_DELAY_MS, sw)
                # Во 2-й волне истребители влетают звеном из 2 кораблей — оба сразу на поле
                self.assertEqual(len(g.enemies), 2)
                self.assertGreater(g.enemy_alert_until, 0)
                self.assertEqual(g.waves.enemies_left(len(g.enemies)), 2)

                # Вражеский снаряд наносит урон кораблю и уважает неуязвимость после первого попадания
                g.player.rect.center = (640, 620)
                g.player.invuln_until = 0
                hp_before = g.player.hp
                now = 50_000
                g.enemy_bullets.append(EnemyBullet(g.player.rect.centerx, g.player.rect.centery, (0, 1), speed=0.0))
                g.enemy_bullets.append(EnemyBullet(g.player.rect.centerx, g.player.rect.centery, (0, 1), speed=0.0))
                player_hit = g._update_enemies(now, sw, sh)
                self.assertTrue(player_hit)
                self.assertEqual(g.player.hp, hp_before - ENEMY_BULLET_DAMAGE, "неуязвимость защищает от двойного урона в один кадр")

                # Магазин/переход между волнами зачищает снаряды врагов
                g._open_upgrade_shop(now + 1000)
                self.assertEqual(g.enemy_bullets, [])
                self.assertEqual(g.enemies, [])
                self.assertEqual(g.state, "upgrade")
                g._close_shop_next_wave()
                self.assertEqual(g.waves.wave, 3)
                self.assertEqual(g.waves.enemy_total, 3)
            finally:
                g.audio.pause_music()

    def test_bullet_and_rocket_kills_reward_once_without_asteroid_counter(self) -> None:
        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "save.json")
            try:
                g._start_game(1)
                now = 10_000
                e1 = EnemyFighter(500, wave=4)
                e2 = EnemyFighter(560, wave=4)  # на расстоянии 60 — попадает в сплеш ракеты
                for e in (e1, e2):
                    e.y = 350.0
                    e.rect.center = (round(e.x), 350)
                    g.enemies.append(e)

                # Обычная пуля наносит урон и не убивает за один выстрел с базовой пушкой
                bullet = Bullet(500, 350, (0, -1), damage=20)
                bullet.rect.center = (500, 350)
                g.bullets.append(bullet)
                splashes, impacts = handle_bullets_vs_enemies(g.bullets, g.enemies, now)
                self.assertEqual(g.bullets, [])
                self.assertEqual(impacts, [(500, 350)])
                self.assertEqual(e1.hp, e1.max_hp - 20)
                self.assertEqual(g._collect_enemy_deaths(), 0)

                # Добиваем первого обычной пулей (с уроном, перекрывающим текущее HP истребителя)
                finisher = Bullet(500, 350, (0, -1), damage=e1.hp + 20)
                finisher.rect.center = (500, 350)
                g.bullets.append(finisher)
                handle_bullets_vs_enemies(g.bullets, g.enemies, now)
                credits_before = g.credits
                self.assertEqual(g._collect_enemy_deaths(), 1)
                self.assertEqual(g.credits, credits_before + ENEMY_KILL_CREDITS)
                self.assertEqual(g._collect_enemy_deaths(), 0)
                self.assertEqual(g.credits, credits_before + ENEMY_KILL_CREDITS)
                self.assertEqual(g.waves.killed, 0, "сбитые истребители не искажают счётчик сбитых астероидов")

                # Ракета убивает оставшегося истребителя и даёт фиолетовый сплеш
                rocket = Bullet(e2.rect.centerx, e2.rect.centery, (0, -1), damage=e2.hp + 30, is_rocket=True, splash_radius=145)
                rocket.rect.center = e2.rect.center
                g.bullets.append(rocket)
                splashes, _ = handle_bullets_vs_enemies(g.bullets, g.enemies, now)
                self.assertEqual(len(splashes), 1)
                self.assertEqual(g._collect_enemy_deaths(), 1)
                self.assertEqual(g.enemies, [])
            finally:
                g.audio.pause_music()


if __name__ == "__main__":
    unittest.main()
