"""Тесты планеты 2 (30 волн, только свои враги — Разбойники с текстурой razboinik.png)."""

import math
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from floker.constants import RAIDER_FIRST_WAVE, RAIDER_MAX_PER_WAVE
from floker.entities import Bullet, EnemyFighter, Player
from floker.entities.raider import EnemyRaider, get_raider_sprite
from floker.systems.waves import WaveManager


class RaiderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_texture_loaded_clean_and_half_fighter_hp(self) -> None:
        sp = get_raider_sprite()
        self.assertEqual(sp.get_at((0, 0)).a, 0, "небо на текстуре разбойника должно быть снято (прозрачные углы)")
        self.assertGreater(sp.get_at((sp.get_width() // 2, sp.get_height() // 2)).a, 200)

        for w in (3, 5, 8):
            f = EnemyFighter(400, wave=w, difficulty="normal")
            r = EnemyRaider(400, wave=w, difficulty="normal")
            self.assertAlmostEqual(r.max_hp / f.max_hp, 0.5, delta=0.01)
            self.assertEqual(r.max_hp, int(round(f.max_hp * 0.5)))

    def test_chases_player_to_ram_instead_of_center_orbit(self) -> None:
        player = Player()
        player.rect.center = (1000, 620)
        player.vx = player.vy = 0.0
        r = EnemyRaider(250, wave=4, rng=random.Random(3))
        r.y = 80.0
        r.rect.center = (round(r.x), round(r.y))

        d_start = math.hypot(player.rect.centerx - r.x, player.rect.centery - r.y)
        now = 10_000
        for _ in range(160):  # ~2.5 секунды погони
            now += 16
            r.update(now, player, 1280, 720, [], [r], bullets=[])
        d_end = math.hypot(player.rect.centerx - r.x, player.rect.centery - r.y)
        self.assertLess(d_end, d_start - 220, "разбойник должен сокращать дистанцию до игрока (гонится таранить)")

        # Таран наносит урон игроку через игровой цикл
        from floker.game import Game
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g._start_game(2)
                r2 = EnemyRaider(g.player.rect.centerx, wave=4)
                r2.x, r2.y = g.player.rect.center
                r2.rect.center = g.player.rect.center
                r2.angle = 0.0
                g.enemies.append(r2)
                g.player.invuln_until = 0
                hp0 = g.player.hp
                g._update_enemies(pygame.time.get_ticks() + 50_000, g.screen.get_width(), g.screen.get_height())
                self.assertLess(g.player.hp, hp0, "таран разбойника наносит урон кораблю игрока")
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_dash_triggers_on_incoming_player_bullets_not_on_receding(self) -> None:
        player = Player()
        player.rect.center = (100, 700)
        player.vx = player.vy = 0.0

        # Без снарядов — дэшей нет
        r = EnemyRaider(640, wave=4)
        r.x, r.y = 640.0, 300.0
        r.rect.center = (640, 300)
        now = 50_000
        for _ in range(40):
            now += 20
            r.update(now, player, 1280, 720, [], [r], bullets=[])
        self.assertEqual(r.dash_count, 0)

        # Снаряд летит ОТ разбойника (ниже него и летит вниз) — дэша нет
        away = Bullet(r.x, r.y + 160, (0, 1), speed_mult=1.0)
        now += 100
        r.update(now, player, 1280, 720, [], [r], bullets=[away])
        self.assertEqual(r.dash_count, 0)

        # Снаряд летит прямо В разбойника (ниже него и летит вверх) — разбойник делает дэш!
        incoming = Bullet(r.x, r.y + 200, (0, -1), speed_mult=1.0)
        now += 100
        r.update(now, player, 1280, 720, [], [r], bullets=[incoming])
        self.assertGreaterEqual(r.dash_count, 1, "при снарядах игрока, летящих в разбойника, он должен делать дэш")
        self.assertGreater(r.dash_until, now)

        # После перезарядки при новом шквале снарядов делает ещё один дэш
        now2 = r.dash_until + 2_000
        inc2 = Bullet(r.x, r.y + 200, (0, -1), speed_mult=1.0)
        r.update(now2, player, 1280, 720, [], [r], bullets=[inc2])
        self.assertGreaterEqual(r.dash_count, 2)

        # Отрисовка разбойника и его рывковой подсветки без ошибок
        surf = pygame.Surface((300, 300), pygame.SRCALPHA)
        r.draw(surf, now2 + 10)
        self.assertIsNotNone(surf.get_bounding_rect(min_alpha=10))

    def test_planet2_waves_30_and_only_raiders_schedule(self) -> None:
        self.assertEqual(RAIDER_FIRST_WAVE, 3)
        w = WaveManager(level=2)
        self.assertEqual(w.total_waves, 30)
        self.assertEqual(RAIDER_MAX_PER_WAVE, 10)

        # Истребителей и фрегатов уровня 1 на планете 2 нет ни на одной волне
        for wave in range(1, 31):
            self.assertEqual(WaveManager.enemy_quota(2, wave), 0)
            self.assertEqual(WaveManager.frigate_quota(2, wave), 0)

        # Разбойники со 3-й волны: 1 шт. на 3-й, рост постепенный до 10 на 10-й
        self.assertEqual(w.raider_quota(2, 1), 0)
        self.assertEqual(w.raider_quota(2, 2), 0)
        self.assertEqual(w.raider_quota(2, 3), 1)
        quotas = [w.raider_quota(2, wave) for wave in range(3, 11)]
        self.assertEqual(quotas[0], 1)
        self.assertEqual(quotas[-1], 10)
        self.assertTrue(all(b >= a for a, b in zip(quotas, quotas[1:])), f"рост не монотонный: {quotas}")
        self.assertEqual(w.raider_quota(2, 25), 10)

        # 15-я волна на планете 2 — НЕ финальная, босса на 15-й нет
        w.wave = 15
        w._start_wave(0)
        self.assertFalse(w.is_final_wave)
        self.assertFalse(w.has_boss_wave)
        self.assertFalse(w.is_final_wave and w.boss_total)

        # 30-я волна — финальная, но БЕЗ линкора; завершается зачисткой врагов
        w.wave = 30
        w._start_wave(0)
        self.assertTrue(w.is_final_wave)
        self.assertFalse(w.has_boss_wave)
        self.assertEqual(w.boss_total, 0)
        self.assertEqual(w.raider_total, 10)

        # Игра на планете 2 не запускает кат-сцену линкора на 15-й и 30-й, а после зачистки 30-й уровень пройден
        from floker.game import Game, LEVEL_COMPLETE
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g._start_game(2)
                for wn in (15, 30):
                    g.waves.wave = wn
                    g.waves._start_wave(pygame.time.get_ticks())
                    g.waves.in_break = False
                    g._update()
                    self.assertIsNone(g.boss, f"на планете 2 не должно быть босса линкора (волна {wn})")

                # Зачистка 30-й волны завершает уровень 2
                g.waves.wave = 30
                g.waves._start_wave(0)
                g.waves.spawned = g.waves.total
                g.waves.raiders_spawned = g.waves.raider_total
                g.asteroids.clear()
                g.enemies.clear()
                done = g.waves.update(99_000, [], 2.0, 900, active_enemies=0, active_missiles=0, boss_alive=False)
                self.assertTrue(done, "30-я волна планеты 2 завершается после зачистки разбойников и астероидов")
                g._complete_level(99_000)
                self.assertEqual(g.state, LEVEL_COMPLETE)
                self.assertIn(3, g.bank_storage.get_unlocked_levels(), "за планетой 2 открывается планета 3")
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()


if __name__ == "__main__":
    unittest.main()
