"""Тесты босса финальной волны: масштаб 2× фрегата, кат-сцена, 6 турелей и поле двух дронов."""

import os
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.constants import (
    BOSS_MAX_HP,
    BOSS_SPRITE_H,
    BOSS_SPRITE_W,
    BOSS_TURRET_INTERVAL_MS,
    TOTAL_WAVES,
)
from floker.entities import Bullet
from floker.entities.boss import EnemyDreadnought
from floker.game import LEVEL_COMPLETE, PLAYING, Game
from floker.sprites import get_enemy_frigate_sprite
from floker.systems.waves import WaveManager
from floker.textures import get_texture


class BossSpriteAndWaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_boss_sprite_is_twice_frigate_scale(self) -> None:
        fr = get_enemy_frigate_sprite()
        bs = get_texture("ships/boss_dreadnought.png")
        self.assertIsNotNone(bs)
        # Визуальный масштаб на экране ровно 2× фрегата (256×272), текстура хранится в HD 512×544 против размытия
        self.assertEqual((BOSS_SPRITE_W, BOSS_SPRITE_H), (fr.get_width() * 2, fr.get_height() * 2))
        self.assertEqual(bs.get_size(), (BOSS_SPRITE_W * 2, BOSS_SPRITE_H * 2))
        self.assertEqual(bs.get_at((0, 0)).a, 0, "фон линкора должен быть прозрачным")

    def test_final_wave_has_only_boss_and_requires_boss_death(self) -> None:
        w = WaveManager(level=1)
        w.wave = TOTAL_WAVES
        w._start_wave(0)
        self.assertEqual(w.total, 0, "на волне босса не должно быть астероидов")
        self.assertEqual(w.enemy_total, 0)
        self.assertEqual(w.frigate_total, 0)
        self.assertEqual(w.boss_total, 1)

        asteroids = []
        for t in range(0, 60_000, 500):
            self.assertFalse(w.update(t, asteroids, 2.0, 500))
            self.assertEqual(w.enemy_group_to_spawn(t, 0, hurry=True), 0)
            self.assertFalse(w.should_spawn_frigate(t, 0))
        self.assertEqual(asteroids, [])
        self.assertFalse(w.update(60_000, [], 2.0, 500, boss_alive=False), "до появления босса волна не кончается")
        w.mark_boss_spawned()
        self.assertFalse(w.update(60_100, [], 2.0, 500, boss_alive=True), "пока босс жив волна идёт")
        self.assertTrue(w.update(60_200, [], 2.0, 500, boss_alive=False), "после гибели босса волна завершается")

    def test_six_turrets_fire_strictly_in_turn(self) -> None:
        boss = EnemyDreadnought(640, 1280, 720)
        now = 10_000
        boss.start_combat(now)
        p = Player_local(640, 900)
        order = []
        shots_total = 0
        for step in range(240):
            now += 20
            shots = boss.update(now, p, 1280, 720, )
            if shots:
                shots_total += len(shots)
                order.append((boss.fire_index - 1) % 6)
        self.assertEqual(len(boss.MOUNT_OFFSETS), 6)
        self.assertGreaterEqual(shots_total, 12, "турели должны активно стрелять")
        for idx, t_idx in enumerate(order):
            self.assertEqual(t_idx, idx % 6, f"турели стреляют не по очереди: {order}")


def Player_local(x: float, y: float):
    from floker.entities import Player
    p = Player()
    p.rect.center = (x, y)
    return p


class BossGameIntegrationTests(unittest.TestCase):
    def test_cutscene_camera_and_no_other_enemies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g.screen = pygame.display.set_mode((1280, 720))
                g._start_game(1)
                # Переходим сразу на начало 15-й волны с искусственными «остатками» прошлой волны
                from floker.entities import Asteroid, EnemyFighter
                g.asteroids.append(Asteroid(100, 50))
                g.enemies.append(EnemyFighter(300))
                g.waves.wave = TOTAL_WAVES
                g.waves.in_break = False
                g.waves._prepare_counters()

                now = 100_000
                with mock.patch("pygame.time.get_ticks", return_value=now):
                    g._update()
                self.assertIsNotNone(g.boss)
                self.assertEqual(g.boss.state, "cutscene")
                self.assertEqual(g.asteroids, [], "при появлении босса не должно быть астероидов")
                self.assertEqual(g.enemies, [], "при появлении босса не должно быть других кораблей")
                self.assertEqual(g.player.hp, g.player.max_hp)

                # В середине обзора камера приближает линкора и есть чёрные кинематографические полосы
                mid_now = g.cutscene_start + int(g.cutscene_until - g.cutscene_start) * 0.45
                with mock.patch("pygame.time.get_ticks", return_value=mid_now):
                    g._update()
                    g._draw()
                self.assertAlmostEqual(g.screen.get_at((5, 5))[:3], (2, 4, 10), delta=6)
                self.assertGreater(g.boss.y, 0)

                # Во время обзора пули противника не ранят игрока
                from floker.entities import EnemyBullet
                g.enemy_bullets.append(EnemyBullet(g.player.rect.centerx, g.player.rect.centery, (0, -1), speed=0.0))
                with mock.patch("pygame.time.get_ticks", return_value=mid_now + 50):
                    g._update()
                self.assertEqual(g.player.hp, g.player.max_hp)

                # Пропуск кат-сцены пробелом
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
                with mock.patch("pygame.time.get_ticks", return_value=mid_now + 60):
                    g._handle_events()
                self.assertEqual(g.boss.state, "combat")
                self.assertFalse(g._in_cutscene(mid_now + 60))
            finally:
                g.audio.pause_music()

    def test_new_drone_pair_launches_after_respawn_delay(self) -> None:
        from floker.constants import BOSS_DRONE_HP, BOSS_DRONE_RESPAWN_MS
        now = 100_000
        boss = EnemyDreadnought(640, 1280, 720)
        boss.start_combat(now)
        # Сбиваем обоих дронов первой волны
        for i, d in enumerate(boss.drones):
            d.take_damage(BOSS_DRONE_HP + 10, now)
            self.assertEqual(boss.on_drone_killed(now + i * 5), i == 1)
        self.assertFalse(boss.field_active)
        self.assertTrue(boss.drone_respawn_at > now)

        p = Player_local(640, 900)
        # До таймера возрождения поле остаётся снятым
        boss.update(now + 1000, p, 1280, 720)
        self.assertFalse(boss.field_active)
        # По истечении задержки из линкора вылетает новая пара дронов с полным HP и полем
        boss.update(now + BOSS_DRONE_RESPAWN_MS + 50, p, 1280, 720)
        self.assertTrue(boss.field_active)
        self.assertEqual(len(boss.drones), 2)
        self.assertTrue(all(d.hp == BOSS_DRONE_HP for d in boss.drones))
        # Пока новые дроны летят на позиции, поле снова защищает линкор
        hp_b = boss.hp
        boss.take_damage(500, now + BOSS_DRONE_RESPAWN_MS + 60)
        self.assertEqual(boss.hp, hp_b)

    def test_drone_field_indestructible_until_both_drones_dead(self) -> None:
        self.assertGreaterEqual(BOSS_MAX_HP, 4000, "у линкора должно быть огромное количество HP")
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g.screen = pygame.display.set_mode((1280, 720))
                g._start_game(1)
                now = 50_000
                boss = EnemyDreadnought(640, 1280, 720)
                boss.target_y = 220
                boss.start_combat(now)
                g.boss = boss
                g.waves.wave = TOTAL_WAVES
                g.waves.in_break = False
                g.waves._prepare_counters()
                g.waves.mark_boss_spawned()

                # Урон напрямую по боссу под полем не проходит
                hp0 = boss.hp
                self.assertFalse(boss.take_damage(5000, now))
                self.assertEqual(boss.hp, hp0)

                # Пуля игрока в центре поля исчезает об поле без урона боссу
                b = Bullet(boss.rect.centerx, boss.rect.centery, (0, -1), damage=500)
                b.rect.center = (boss.rect.centerx, boss.rect.centery)
                g.bullets.append(b)
                g._update_boss(now, 1280, 720)
                self.assertNotIn(b, g.bullets, "снаряд должен блокироваться полем")
                self.assertEqual(boss.hp, hp0)
                self.assertGreater(len(boss.field_impacts), 0)

                # Уничтожаем ОДНОГО дрона — поле всё ещё непробиваемо!
                boss.drones[0].take_damage(99999, now)
                g._process_boss_deaths(now)
                self.assertTrue(boss.field_active, "пока жив хотя бы один дрон поле должно держаться")
                self.assertFalse(boss.take_damage(300, now))
                self.assertEqual(boss.hp, hp0)

                # Уничтожаем ВТОРОГО дрона — поле исчезает
                boss.drones[1].take_damage(99999, now + 10)
                g._process_boss_deaths(now + 10)
                self.assertFalse(boss.field_active)
                self.assertGreater(boss.field_break_until, now)

                # Теперь пуля пробивает броню босса и снимает HP
                b2 = Bullet(boss.rect.centerx, boss.rect.centery, (0, -1), damage=120)
                b2.rect.center = (boss.rect.centerx, boss.rect.centery)
                g.bullets.append(b2)
                g._update_boss(now + 30, 1280, 720)
                self.assertEqual(boss.hp, hp0 - 120)

                # Уничтожение босса снимает его с поля и завершает 15-ю волну -> победа уровня
                boss.take_damage(boss.hp, now + 50)
                g._process_boss_deaths(now + 50)
                self.assertIsNone(g.boss)
                done = g.waves.update(now + 60, [], 2.0, 900, active_enemies=0, active_missiles=0, boss_alive=False)
                self.assertTrue(done)
                g._complete_level(now + 60)
                self.assertEqual(g.state, LEVEL_COMPLETE)
            finally:
                g.audio.pause_music()


if __name__ == "__main__":
    unittest.main()
