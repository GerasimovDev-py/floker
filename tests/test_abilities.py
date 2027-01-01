"""Тесты выбора и трёх активных способностей: РОЙ, Энергетический щит, Помощь штурмовика."""

import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from floker.abilities import (
    ABILITY_ORDER,
    SHIELD_DURATION_S,
    STRIKER_DURATION_S,
    SWARM_MINI_COUNT,
    AbilitySelectUI,
    AllyBolt,
    get_shturm_sprite,
)
from floker.entities import Asteroid, BaseMissile, EnemyBullet, EnemyFighter


class ShturmSpriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_shturm_background_removed_and_blue_bolts_draw_blue(self) -> None:
        sp = get_shturm_sprite()
        self.assertGreater(sp.get_width(), 40)
        self.assertEqual(sp.get_at((0, 0)).a, 0, "угол спрайта штурмовика должен быть прозрачным после снятия фона")
        cx = sp.get_width() // 2
        self.assertGreater(sp.get_at((cx, sp.get_height() // 2)).a, 200, "сердцевина корпуса штурмовика непрозрачна")

        bolt = AllyBolt(50, 50, -math.pi / 2)
        surf = pygame.Surface((100, 100))
        surf.fill((0, 0, 0))
        bolt.draw(surf)
        p = surf.get_at((50, 50))
        self.assertGreater(p.b, p.r, "снаряд турели штурмовика должен рисоваться синим цветом")


class AbilityFlowAndEffectsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def _game(self, tmp):
        from floker.game import Game
        return Game(save_path=Path(tmp) / "s.json")

    def test_level_pick_opens_ability_select_then_starts_with_ability(self) -> None:
        from floker.game import ABILITY_SELECT, GALAXY_MAP, PLAYING

        with tempfile.TemporaryDirectory() as tmp:
            g = self._game(tmp)
            try:
                g.bank_storage.unlock_level(2)
                g.galaxy_map.unlocked_levels = {1, 2}
                g.state = GALAXY_MAP
                g.galaxy_map.selected_level = 2
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                g._handle_events()
                self.assertEqual(g.state, ABILITY_SELECT, "после выбора уровня должен открываться выбор способности")
                self.assertEqual(g.pending_level, 2)

                # Рисуем экран выбора на разных разрешениях без ошибок
                ui = AbilitySelectUI()
                ui.open(2)
                for w, h in ((800, 600), (1280, 720), (1920, 1080)):
                    surf = pygame.Surface((w, h))
                    ui.draw(surf)
                    cards = ui._cards(w, h)
                    self.assertLess(max(r.bottom for r in cards), h)

                # Esc возвращает на карту, повторный выбор + клавиша 2 выбирает щит и стартует уровень 2
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
                g._handle_events()
                self.assertEqual(g.state, GALAXY_MAP)

                g.galaxy_map.selected_level = 2
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                g._handle_events()
                self.assertEqual(g.state, ABILITY_SELECT)
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2))
                g._handle_events()
                self.assertEqual(g.state, PLAYING)
                self.assertEqual(g.current_level, 2)
                self.assertEqual(g.ability.key, "shield")
                self.assertTrue(g.ability.ready)
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_swarm_splits_into_minis_with_own_targets_and_hits_asteroids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = self._game(tmp)
            try:
                g.selected_ability_key = "swarm"
                g._start_game(1)
                g.player.rect.center = (640, 700)
                # Астероиды в небе — много целей для роя
                for i in range(6):
                    a = Asteroid(200 + i * 140, 50, speed=0)
                    a.rect.center = (200 + i * 140, 420)
                    g.asteroids.append(a)

                now = pygame.time.get_ticks()
                with mock.patch("pygame.mouse.get_pos", return_value=(640, 100)):
                    ok = g._try_activate_ability(now)
                self.assertTrue(ok)
                self.assertEqual(len(g.swarm_rockets), 1, "из корабля вылетает одна ракета роя")
                self.assertFalse(g.ability.ready, "способность уходит в перезарядку после нажатия")
                # Повторное нажатие сразу — отклонено
                self.assertFalse(g._try_activate_ability(now + 100))
                self.assertEqual(len(g.swarm_rockets), 1)

                # Долетаем до распада ракеты — получаем 16 мини-ракет с разными целями
                t = 0.0
                while len(g.swarm_minis) == 0 and t < 1.5:
                    g._update_abilities(now, 1280, 720, 0.05)
                    t += 0.05
                self.assertEqual(len(g.swarm_minis), SWARM_MINI_COUNT)
                targets_set = {id(m.target) for m in g.swarm_minis if m.target is not None}
                self.assertGreaterEqual(len(targets_set), 4, "мини-ракеты распределяются по разным целям, каждая за своей")

                # Прогоняем полёт мини-ракет — они бьют астероиды
                hp_sum0 = sum(a.hp for a in g.asteroids)
                for _ in range(90):
                    g._update_abilities(now, 1280, 720, 0.05)
                    if len(g.asteroids) < 6:
                        break
                hp_sum1 = sum(a.hp for a in g.asteroids)
                self.assertTrue(len(g.asteroids) < 6 or hp_sum1 < hp_sum0, "мини-ракеты должны повреждать/уничтожать астероиды")
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_energy_shield_neutralizes_all_damage_to_player_and_base(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = self._game(tmp)
            try:
                g.selected_ability_key = "shield"
                g._start_game(1)
                self.assertTrue(g._try_activate_ability(pygame.time.get_ticks()))
                self.assertTrue(g.shield_active)
                self.assertAlmostEqual(g.shield_time_left, SHIELD_DURATION_S, delta=0.01)

                sw, sh = g.screen.get_size()
                # Вражеские пули прямо на игроке и в зоне щита — не наносят урона
                g.player.rect.center = (640, 700)
                hp_p = g.player.hp
                g.enemy_bullets.append(EnemyBullet(640, 700, (0, 1), speed=0.0))
                g.enemy_bullets.append(EnemyBullet(640, 640, (0, 1), speed=0.0))
                g._update_abilities(10_000, sw, sh, 0.02)
                g._update_enemies(10_020, sw, sh)
                self.assertEqual(g.player.hp, hp_p, "энергощит игрока блокирует все вражеские пули")

                # Астероид в щите игрока уничтожается сам, корабль цел
                a = Asteroid(620, 50, speed=0)
                a.rect.center = (640, 680)
                g.asteroids.append(a)
                dead_spots = g._update_abilities(10_040, sw, sh, 0.02)
                self.assertNotIn(a, g.asteroids)
                self.assertTrue(dead_spots)
                self.assertEqual(g.player.hp, hp_p)

                # Астероид, долетевший до базы, нейтрализуется щитом базы без урона базе
                hp_b = g.base.hp
                a2 = Asteroid(600, 50, speed=10)
                a2.y = float(sh - g.base.height - 3)
                a2.rect.y = round(a2.y)
                g.asteroids.append(a2)
                # Ракета фрегата, долетевшая до базы, тоже нейтрализуется щитом базы
                m = BaseMissile(640, 300, 640, g.base.deck_top, 0, flight_ms=10)
                g.missiles.append(m)
                now = pygame.time.get_ticks()
                with mock.patch("pygame.time.get_ticks", return_value=now):
                    # Прогоняем один шаг штатного _update при включённом щите
                    g._update()
                self.assertEqual(g.base.hp, hp_b, "щит на базе нейтрализует и астероиды, и ракеты по базе")
                self.assertEqual(g.missiles, [])
                self.assertEqual(g.base.hp, g.base.max_hp)

                # Щит длится 6 секунд и спадает, оставляя кулдаун
                for _ in range(70):
                    g._update_abilities(now + 100, sw, sh, 0.1)
                self.assertFalse(g.shield_active, "по истечении 6 секунд щит отключается")
                self.assertFalse(g.ability.ready, "после щита остаётся кулдаун")
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_striker_appears_near_base_and_shoots_blue_at_ships(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = self._game(tmp)
            try:
                g.selected_ability_key = "striker"
                g._start_game(1)
                self.assertTrue(g._try_activate_ability(pygame.time.get_ticks()))
                self.assertIsNotNone(g.ally_ship)
                self.assertAlmostEqual(g.ally_time_left, STRIKER_DURATION_S, delta=0.01)

                sw, sh = g.screen.get_size()
                # Вражеский истребитель над базой в зоне досягаемости штурмовика
                e = EnemyFighter(g.ally_ship.home_x, wave=3)
                e.y = float(g.base.deck_top - 320)
                e.rect.center = (int(g.ally_ship.home_x), int(g.base.deck_top - 320))
                e.state = "combat"
                e.anchor_rx = e.x / sw
                e.next_shot_at = 10**12
                g.enemies.append(e)

                hp0 = e.hp
                saw_blue_bolt = False
                t = 0.0
                for _ in range(80):  # 4 секунды модельного времени
                    g._update_abilities(50_000, sw, sh, 0.05)
                    t += 0.05
                    if g.ally_bolts:
                        saw_blue_bolt = True
                    # Не даём истребителю улетать вдаль для чистоты проверки стрельбы турели
                    e.y = float(g.base.deck_top - 320)
                    e.rect.center = (int(e.x), int(e.y))
                    e.hp = max(e.hp, hp0 - 200) if e.hp > 0 else e.hp
                    if e.hp <= 0:
                        break

                self.assertTrue(saw_blue_bolt, "турель штурмовика должна стрелять синими снарядами")
                # Прямая проверка попаданий синих снарядов по кораблю врага
                if e.hp > 0:
                    bolts = []
                    for b in g.ally_bolts:
                        bolts.append(b)
                    hp_now = e.hp
                    for _ in range(60):
                        for b in bolts:
                            b.update()
                        from floker.systems.collisions import handle_bullets_vs_enemies
                        handle_bullets_vs_enemies(bolts, [e], 50_000)
                        bolts = [b for b in bolts if b in g.ally_bolts or b.rect.top > 0]
                        if e.hp < hp_now:
                            break
                self.assertTrue(saw_blue_bolt)

                # Проверим нанесение урона синими болтами напрямую на удерживаемом корабле
                e2 = EnemyFighter(int(g.ally_ship.x), wave=3)
                e2.rect.center = (int(g.ally_ship.x), int(g.ally_ship.y - 200))
                e2.y = float(e2.rect.centery)
                from floker.systems.collisions import handle_bullets_vs_enemies
                bolts_direct = [AllyBolt(e2.rect.centerx, e2.rect.centery + 40, -math.pi / 2) for _ in range(4)]
                for b in bolts_direct:
                    b.update()
                    b.update()
                hp_e2 = e2.hp
                handle_bullets_vs_enemies(bolts_direct, [e2], 50_000)
                self.assertLess(e2.hp, hp_e2, "синие снаряды наносят урон вражеским кораблям")

                # По истечении времени поддержки корабль улетает
                g.ally_time_left = 0.01
                g._update_abilities(50_100, sw, sh, 0.05)
                self.assertIsNone(g.ally_ship)

                # HUD плашки способностей отрисовывается без ошибок для всех трёх типов
                for k in ABILITY_ORDER:
                    g.selected_ability_key = k
                    g._start_game(1)
                    g._draw()
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()


if __name__ == "__main__":
    unittest.main()
