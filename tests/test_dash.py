"""Тесты дэша (Shift) корабля игрока: направления, кулдаун, неуязвимость и звук."""

import math
import os
import unittest
from collections import defaultdict

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.audio import _synth_dash_boost, ensure_audio_assets
from floker.constants import DASH_COOLDOWN_MS, DASH_DURATION_MS
from floker.entities import Asteroid, Player

SHIFT_KEYS = (pygame.K_LSHIFT, pygame.K_RSHIFT)


class DashMechanicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_direction_smart_mode_keys_priority_then_cursor(self) -> None:
        p = Player()
        p.rect.center = (640, 360)
        target = (940, 360)  # курсор справа

        # Без клавиш движения — рывок к курсору
        dx, dy = p.compute_dash_direction(target, keys=defaultdict(bool), mode="smart")
        self.assertAlmostEqual(dx, 1.0, places=4)
        self.assertAlmostEqual(dy, 0.0, places=4)

        # С зажатой клавишей влево — рывок по клавише, вопреки курсору
        keys = defaultdict(bool)
        keys[pygame.K_a] = True
        dx, dy = p.compute_dash_direction(target, keys=keys, mode="smart")
        self.assertAlmostEqual(dx, -1.0, places=4)
        self.assertAlmostEqual(dy, 0.0, places=4)

        # Диагональный ввод нормализован
        keys[pygame.K_w] = True
        dx, dy = p.compute_dash_direction(target, keys=keys, mode="smart")
        self.assertAlmostEqual(math.hypot(dx, dy), 1.0, places=4)

        # Альтернативные режимы тоже работают и легко переключаются
        dx_aim, _ = p.compute_dash_direction(target, keys=keys, mode="aim")
        self.assertGreater(dx_aim, 0.99)
        dx_away, _ = p.compute_dash_direction(target, keys=defaultdict(bool), mode="away_cursor")
        self.assertLess(dx_away, -0.99)

        p.rect.center = (200, 360)
        dx_c, _ = p.compute_dash_direction(target, keys=defaultdict(bool), sw=1280, sh=720, mode="center")
        self.assertGreater(dx_c, 0.5)  # к центру экрана

    def test_dash_distance_cooldown_and_iframes(self) -> None:
        p = Player()
        p.rect.center = (500, 400)
        p._fx, p._fy = float(p.rect.x), float(p.rect.y)
        p._last_rect_pos = (p.rect.x, p.rect.y)

        now0 = 1000
        self.assertTrue(p.try_dash(now0, (900, 400), keys=defaultdict(bool)))
        # Повторный запуск на перезарядке запрещён
        self.assertFalse(p.try_dash(now0 + 50, (900, 400), keys=defaultdict(bool)))
        # Неуязвимость на рывке работает
        self.assertTrue(p.is_invulnerable(now0 + 60))
        self.assertFalse(p.take_damage(20, now0 + 60))
        self.assertEqual(p.hp, p.max_hp)

        start_x = p.rect.centerx
        start_y = p.rect.centery
        free_keys = defaultdict(bool)
        dt = 1.0 / 75.0
        t = now0
        # Проигрываем весь скачок и немного скольжения после него
        while t < now0 + DASH_DURATION_MS:
            t += dt * 1000.0
            p.move(free_keys, dt_s=dt, now_ms=t)
        dist_x = p.rect.centerx - start_x
        self.assertGreater(dist_x, 150, "рывок должен дать ощутимый скачок вперёд")
        self.assertLess(dist_x, 280, "рывок не должен быть бесконечным")
        self.assertAlmostEqual(p.rect.centery - start_y, 0, delta=4)

        # После окончания перезарядки рывок снова доступен
        self.assertTrue(p.try_dash(now0 + DASH_COOLDOWN_MS + 10, (500, 100), keys=defaultdict(bool)))

    def test_pause_shift_time_keeps_dash_cooldown(self) -> None:
        p = Player()
        p.try_dash(1000, (900, 500), keys=defaultdict(bool))
        cd_before = p.dash_cooldown_until
        inv_before = p.dash_invuln_until
        p.shift_time(700)
        self.assertEqual(p.dash_cooldown_until, cd_before + 700)
        self.assertEqual(p.dash_invuln_until, inv_before + 700)
        self.assertEqual(p.invuln_until, 0, "нулевой таймер неуязвимости не должен становиться положительным")

    def test_game_dash_phase_through_asteroids(self) -> None:
        from floker.game import Game, PLAYING

        g = Game()
        g.state = PLAYING
        now = 50_000
        g.player.rect.center = (640, 400)
        g.player._fx, g.player._fy = float(g.player.rect.x), float(g.player.rect.y)
        self.assertTrue(g.player.try_dash(now, (900, 400), keys=defaultdict(bool)))

        rock = Asteroid(g.player.rect.centerx - 25, 50)
        rock.rect.center = g.player.rect.center
        rock.y = float(rock.rect.y)
        g.asteroids.append(rock)

        # Во время неуязвимости дэша астероид не наносит урон и не исчезает — корабль проходит сквозь него
        hits = g._update_player_collisions(now + 30)
        self.assertEqual(hits, 0)
        self.assertEqual(g.player.hp, g.player.max_hp)
        self.assertIn(rock, g.asteroids)

        # После окончания неуязвимости столкновение снова опасно
        later = g.player.dash_invuln_until + 5
        self.assertEqual(g._update_player_collisions(later), 1)
        self.assertLess(g.player.hp, g.player.max_hp)

    def test_dash_sound_synthesized_and_asset_written(self) -> None:
        samples = _synth_dash_boost()
        self.assertGreater(len(samples), 1000)
        self.assertTrue(all(math.isfinite(v) for v in samples))
        self.assertGreater(max(abs(v) for v in samples), 0.1)
        audio_dir = ensure_audio_assets()
        self.assertTrue((audio_dir / "dash_boost.wav").exists())


if __name__ == "__main__":
    unittest.main()
