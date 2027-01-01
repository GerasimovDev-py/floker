"""Тесты новой структуры уровня: 15 волн, рост числа врагов и открытие следующей планеты."""

import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.constants import ENEMY_FIRST_WAVE, FRIGATE_FIRST_WAVE, TOTAL_LEVELS, TOTAL_WAVES
from floker.systems.bank import BankStorage
from floker.systems.waves import WaveManager


class WaveScheduleTests(unittest.TestCase):
    def test_first_waves_and_strict_growth_of_enemy_counts(self) -> None:
        self.assertEqual(TOTAL_WAVES, 15)
        self.assertEqual(ENEMY_FIRST_WAVE, 2)
        self.assertEqual(FRIGATE_FIRST_WAVE, 7)

        # 1-я волна — только астероиды, истребители со 2-й, фрегаты с 7-й
        self.assertEqual(WaveManager.enemy_quota(1, 1), 0)
        self.assertEqual(WaveManager.frigate_quota(1, 1), 0)
        self.assertGreater(WaveManager.enemy_quota(1, 2), 0)
        self.assertEqual(WaveManager.frigate_quota(1, 6), 0)
        self.assertGreater(WaveManager.frigate_quota(1, 7), 0)

        # Число истребителей и общее число вражеских юнитов строго растёт каждую волну со 2-й по 15-ю
        fighter_counts = [WaveManager.enemy_quota(1, w) for w in range(2, TOTAL_WAVES + 1)]
        ship_counts = [WaveManager.ships_quota(1, w) for w in range(2, TOTAL_WAVES + 1)]
        asteroid_counts = [WaveManager._total_for(w) for w in range(1, TOTAL_WAVES + 1)]
        self.assertTrue(all(b > a for a, b in zip(fighter_counts, fighter_counts[1:])),
                        f"истребители не растут каждую волну: {fighter_counts}")
        self.assertTrue(all(b > a for a, b in zip(ship_counts, ship_counts[1:])),
                        f"общее число врагов не растёт каждую волну: {ship_counts}")
        self.assertTrue(all(b > a for a, b in zip(asteroid_counts, asteroid_counts[1:])))

    def test_fifteen_wave_cap(self) -> None:
        w = WaveManager(level=1)
        w.wave = 15
        self.assertTrue(w.is_final_wave)
        w.start_rest(1000)
        self.assertEqual(w.wave, 15, "после 15-й волны следующая волна не запускается")


class PlanetUnlockAndVictoryTests(unittest.TestCase):
    def test_unlock_persistence_and_victory_flow(self) -> None:
        from floker.game import GALAXY_MAP, LEVEL_COMPLETE, PLAYING, Game

        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "save.json"
            g = Game(save_path=save_path)
            try:
                g._start_game(1)
                self.assertEqual(g.waves.wave, 1)
                self.assertEqual(g.bank_storage.get_unlocked_levels(), {1})
                self.assertEqual(g.galaxy_map.unlocked_levels, {1})

                # Эмулируем полное зачистку 15-й волны
                g.waves.wave = TOTAL_WAVES
                g.waves._start_wave(10_000)
                self.assertTrue(g.waves.is_final_wave)
                g.waves.spawned = g.waves.total
                g.waves.enemies_spawned = g.waves.enemy_total
                g.waves.frigates_spawned = g.waves.frigate_total
                g.asteroids.clear()
                g.enemies.clear()
                g.missiles.clear()
                # Волна босса не завершается, пока линкор не появился или пока он жив
                self.assertFalse(g.waves.update(20_000, [], 2.0, 900, active_enemies=0, active_missiles=0))
                g.waves.mark_boss_spawned()
                self.assertFalse(g.waves.update(20_001, [], 2.0, 900, active_enemies=0, active_missiles=0, boss_alive=True))
                # После гибели линкора волна завершается (и переходит к победе через _complete_level)
                wave_done = g.waves.update(20_002, [], 2.0, 900, active_enemies=0, active_missiles=0, boss_alive=False)
                self.assertTrue(wave_done)
                g._complete_level(20_000)

                # Появляется экран «Уровень пройден», открыта планета 2 и это сохранено на диск
                self.assertEqual(g.state, LEVEL_COMPLETE)
                self.assertEqual(g.menu.screen, "level_complete")
                self.assertEqual(g.menu.next_level, 2)
                self.assertEqual(g.bank_storage.get_unlocked_levels(), {1, 2})
                self.assertEqual(BankStorage(save_path).get_unlocked_levels(), {1, 2})

                # Перерисовка экрана победы без ошибок
                g._draw()

                # Кнопка «На карту галактики» (первая в списке, Enter) переводит на карту
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                g._handle_events()
                self.assertEqual(g.state, GALAXY_MAP)
                self.assertIn(2, g.galaxy_map.unlocked_levels)

                # На карте нажимаем Enter при выбранной планете 2 -> выбор способности -> стартует Уровень 2
                g.galaxy_map.selected_level = 2
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                g._handle_events()
                from floker.game import ABILITY_SELECT
                self.assertEqual(g.state, ABILITY_SELECT)
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1))
                g._handle_events()
                self.assertEqual(g.state, PLAYING)
                self.assertEqual(g.current_level, 2)

                # Пока планета 3 закрыта, карта не пускает на неё
                g._open_galaxy_map()
                g.galaxy_map.selected_level = 3
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                g._handle_events()
                self.assertEqual(g.state, GALAXY_MAP)
                self.assertIsNotNone(g.galaxy_map.notice)

                # Прохождение последней планеты (10) открывает сообщение о завершении кампании
                g.bank_storage.unlock_level(TOTAL_LEVELS)
                g._start_game(TOTAL_LEVELS)
                g.waves.wave = TOTAL_WAVES
                g._complete_level(30_000)
                self.assertEqual(g.state, LEVEL_COMPLETE)
                self.assertIsNone(g.menu.next_level)
                g._draw()
            finally:
                g.audio.pause_music()

    def test_bank_ignores_corrupted_unlock_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "save.json"
            p.write_text(json.dumps({"unlocked_levels": [1, "bad", 2, 99, -3, 3.5]}), encoding="utf-8")
            storage = BankStorage(p)
            # 3.5 -> int 3 допустимо, 99 и -3 отбрасываются, 1 гарантирована
            self.assertIn(1, storage.get_unlocked_levels())
            self.assertIn(2, storage.get_unlocked_levels())
            self.assertNotIn(99, storage.get_unlocked_levels())


if __name__ == "__main__":
    unittest.main()
