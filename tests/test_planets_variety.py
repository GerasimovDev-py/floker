"""Тесты: 3 разные по уровню планеты, разная фактура/кольца/размеры планет на карте и цветной фон боя со звёздами."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from floker.constants import TOTAL_LEVELS
from floker.systems.waves import WaveManager


class PlanetVarietyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_three_levels_and_each_planet_has_distinct_wave_balance(self) -> None:
        self.assertEqual(TOTAL_LEVELS, 3)
        w1, w2, w3 = WaveManager(level=1), WaveManager(level=2), WaveManager(level=3)
        self.assertEqual((w1.total_waves, w2.total_waves, w3.total_waves), (15, 30, 15))
        # Планета 2 — свои враги (разбойники вместо истребителей и фрегатов планеты 1)
        self.assertEqual(w2.enemy_quota(2, 5), 0)
        self.assertEqual(w2.frigate_quota(2, 7), 0)
        self.assertEqual(w2.raider_quota(2, 3), 1)
        self.assertEqual(w2.raider_quota(2, 10), 10)

        from floker.game import Game
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g._start_game(2)
                g.waves.wave = 5
                g.waves._start_wave(0)
                for _ in range(30):
                    g._spawn_scheduled_enemies(20_000, g.screen.get_width())
                self.assertTrue(g.enemies, "на планете 2 есть враги — разбойники")
                self.assertTrue(all(getattr(e, "is_raider", False) for e in g.enemies),
                                "на планете 2 нет истребителей и фрегатов уровня 1 — только разбойники")
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_planets_different_sizes_rings_and_pills_do_not_overlap(self) -> None:
        from floker.ui.galaxy_map import GalaxyMap

        gm = GalaxyMap()
        gm.unlocked_levels = {1, 2, 3}
        for w, h in ((800, 600), (1280, 720), (1920, 1080)):
            pygame.display.set_mode((w, h))
            gm._bg_size = (0, 0)  # принудительная пересборка ассетов под размер
            surf = pygame.Surface((w, h))
            gm.draw(surf, 100)
            self.assertEqual(len(gm._planet_sprites), 3)
            # Разные размеры сфер у трёх планет (каждая следующая больше предыдущей)
            self.assertLess(gm._planet_body_r[0], gm._planet_body_r[1])
            self.assertLess(gm._planet_body_r[1], gm._planet_body_r[2])
            # Планета 2 и планета 3 имеют широкие кольца (холст намного шире сферы), планета 1 — без колец
            self.assertLess(gm._planet_sprites[0].get_width(), gm._planet_sprites[1].get_width())
            # Подписи-плашки под планетами не перекрывают панель станции и не налезают на соседние плашки
            positions = gm._positions(w, h)
            pills = []
            for i, (px, py) in enumerate(positions):
                pills.append(pygame.Rect(px - 80, py + gm._planet_pill_dy[i], 160, 64))
            for a, b in zip(pills, pills[1:]):
                self.assertLess(a.right, b.left)
            st_top = gm._station_rect.top
            self.assertLess(max(p.bottom for p in pills), st_top, "плашки планет не должны налезать на станцию")
        pygame.display.set_mode((1280, 720))

    def test_battle_background_uses_planet_color_and_keeps_stars(self) -> None:
        from floker.game import Game
        from floker.ui.space_bg import SpaceBackground

        bg = SpaceBackground()
        s1 = pygame.Surface((640, 360))
        bg.draw(s1, speed_mult=1.0)
        n_stars_default = sum(len(layer) for layer in bg._layers)

        bg.set_theme_color((210, 120, 60))  # оранжевая планета
        s2 = pygame.Surface((640, 360))
        bg.draw(s2, speed_mult=1.0)
        n_stars_themed = sum(len(layer) for layer in bg._layers)
        self.assertEqual(n_stars_default, n_stars_themed, "звёзды и слои фона должны оставаться на месте")
        self.assertIsNotNone(bg._theme_color)
        # Цвет фона заметно поменялся в сторону цвета планеты (больше красного/тепла, чем у синего дефолта)
        px_default = s1.get_at((320, 180))
        px_themed = s2.get_at((320, 180))
        self.assertGreater(px_themed.r, px_default.r, "фон должен окрашиваться в цвет планеты")

        bg.set_theme_color(None)
        self.assertIsNone(bg._theme_color)

        # Проверяем, что _start_game задаёт разный цвет фона для разных планет
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g._start_game(1)
                c1 = g.space_bg._theme_color
                g._start_game(3)
                c3 = g.space_bg._theme_color
                self.assertIsNotNone(c1)
                self.assertIsNotNone(c3)
                self.assertNotEqual(c1, c3)
                g._open_galaxy_map()
                self.assertIsNone(g.space_bg._theme_color)
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()


if __name__ == "__main__":
    unittest.main()
