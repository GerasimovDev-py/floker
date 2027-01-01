"""Тесты: лок карточек магазина, бонусы 1–2 волн, отряд дешевле турели и стреляет по кораблям,
названия улучшений, бесконтактный подрыв и урон ракетницы, скорость пуль пушки, полный экран и курсор."""

import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.constants import (
    BULLET_SPEED,
    ROCKET_PROXIMITY_RADIUS,
    UPGRADE_PRICES,
    WEAPON_BASE_DAMAGE,
    WEAPON_BULLET_SPEED_MULT,
    RESOLUTIONS,
    wave_clear_bonus,
)
from floker.entities import Bullet, EnemyFighter, Player, Soldier
from floker.systems.build import PlayerBuild
from floker.systems.collisions import handle_bullet_hits, handle_bullets_vs_enemies
from floker.systems.upgrades import UPGRADE_INFO, get_upgrade_cost


class ShopLockAndEarlyWaveBonusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def _make_game(self, tmp: str):
        from floker.game import Game

        return Game(save_path=Path(tmp) / "save.json")

    def _press(self, key: int) -> None:
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))

    def test_save_button_explicitly_keeps_cards_only_when_pressed(self) -> None:
        from floker.game import UPGRADE

        with tempfile.TemporaryDirectory() as tmp:
            g = self._make_game(tmp)
            try:
                g._start_game(1)
                now = pygame.time.get_ticks()

                # 1) Нажатие «Сохранить» клавишей S перед Next -> карты повторятся после следующей волны
                g.waves.wave = 1
                g._open_upgrade_shop(now)
                self.assertEqual(g.state, UPGRADE)
                cards_a = ["damage", "fire_rate", "squad"]
                g.shop.open(1, cards_a)
                self.assertFalse(g.shop.save_cards)

                self._press(pygame.K_s)
                g._handle_events()
                self.assertTrue(g.shop.save_cards)

                # Нажимаем «Следующая волна» — сохранённые карты должны запомниться для следующего магазина
                self._press(pygame.K_RETURN)
                g._handle_events()
                self.assertEqual(g.state, "playing")
                self.assertEqual(g._locked_shop_choices, cards_a)

                g.waves.wave = 2
                g._open_upgrade_shop(now + 60_000)
                self.assertEqual(g.shop.choices, cards_a, "после нажатия «Сохранить» предметы должны остаться теми же")
                self.assertTrue(g.shop.locked_from_prev)
                self.assertFalse(g.shop.save_cards, "сохранение не должно держаться автоматически вечно")

                # 2) Во втором магазине НЕ нажимали «Сохранить» -> после следующей волны предметы НОВЫЕ
                g._close_shop_next_wave()
                g.waves.wave = 3
                with mock.patch("floker.game.roll_upgrades", return_value=["move_speed", "base_hp", "bullet_speed"]):
                    g._open_upgrade_shop(now + 120_000)
                self.assertFalse(g.shop.locked_from_prev)
                self.assertEqual(g.shop.choices, ["move_speed", "base_hp", "bullet_speed"])

                # 3) Нажали кнопку «Сохранить» мышью по реальному прямоугольнику кнопки -> даже после покупки карты сохранятся
                cards_b = ["turret", "squad", "damage"]
                g.shop.open(3, cards_b)
                g.credits = 5000
                g._buy_shop_item(0)  # купили турель — раньше это сбрасывало лок, теперь решает кнопка
                _, _, save_rect, *_ = g.shop._layout(*g.screen.get_size())
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=save_rect.center))
                g._handle_events()
                self.assertTrue(g.shop.save_cards, "клик мышью по кнопке «Сохранить» включает сохранение карт")
                g._close_shop_next_wave()
                g.waves.wave = 4
                g._open_upgrade_shop(now + 180_000)
                self.assertEqual(g.shop.choices, cards_b)

                # 4) Нажали «Сохранить», но потом отключили перед Next -> предметы НОВЫЕ
                g.shop.toggle_save_cards()
                self.assertTrue(g.shop.save_cards)
                g.shop.toggle_save_cards()
                self.assertFalse(g.shop.save_cards)
                g._close_shop_next_wave()
                g.waves.wave = 5
                with mock.patch("floker.game.roll_upgrades", return_value=["base_hp", "fire_rate", "squad"]):
                    g._open_upgrade_shop(now + 240_000)
                self.assertEqual(g.shop.choices, ["base_hp", "fire_rate", "squad"])

                # Отрисовка кнопок на всех разрешениях без ошибок и без наложений
                shop_cards, r_r, s_r, b_r, n_r, _ = g.shop._layout(800, 600)
                btn_rects = [r_r, s_r, b_r, n_r]
                for a, b in zip(btn_rects, btn_rects[1:]):
                    self.assertLess(a.right, b.left)
                for w, h in ((800, 600), (1280, 720), (1920, 1080)):
                    canvas = pygame.Surface((w, h))
                    g.shop.draw(canvas, 100, 50, g.build, g.shop_note)
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_early_waves_give_more_money(self) -> None:
        self.assertGreater(wave_clear_bonus(1), wave_clear_bonus(3))
        # 1-я волна даёт ощутимо больше, чем прежние ~62 кредита
        from floker.constants import CREDITS_PER_KILL, WAVE_BASE_COUNT
        payout1 = WAVE_BASE_COUNT * CREDITS_PER_KILL + wave_clear_bonus(1)
        self.assertGreaterEqual(payout1, 100)


class SquadAndRocketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_squad_cheaper_than_turret_and_shoots_ships(self) -> None:
        build = PlayerBuild()
        squad_cost = get_upgrade_cost("squad", build)
        turret_cost = get_upgrade_cost("turret", build)
        self.assertLess(squad_cost, turret_cost)
        self.assertAlmostEqual(squad_cost, 60, delta=10)
        # И на одинаковых уровнях отряд дешевле турели
        build.add_level("squad", 3)
        build.add_level("turret", 3)
        self.assertLess(get_upgrade_cost("squad", build), get_upgrade_cost("turret", build))

        # Боец стреляет по кораблю врага, когда астероидов вокруг нет
        soldier = Soldier(0, 640, rng=__import__("random").Random(3))
        soldier.patrol_target_x = 640
        soldier.next_patrol_at = 10**9
        enemy = EnemyFighter(640, wave=3)
        enemy.y = 420.0
        enemy.rect.center = (640, 420)

        deck_top = 980
        now = 10_000
        fired: list[Bullet] = []
        for _ in range(60):
            now += 16
            b = soldier.update(now, 1280, deck_top, [], [enemy])
            if b is not None:
                fired.append(b)
            if fired:
                break
        self.assertTrue(fired, "боец оперативной группы должен открыть огонь по вражескому кораблю")
        self.assertLess(fired[0].vy, 0, "пуля летит вверх в сторону вражеского корабля")

        # Пули бойцов реально наносят урон вражескому кораблю через общую систему попаданий
        hp_before = enemy.hp
        bullets = list(fired)
        for _ in range(120):
            for b in bullets:
                b.update()
            handle_bullets_vs_enemies(bullets, [enemy], now)
            bullets = [b for b in bullets if not b.is_offscreen(1280, 1080)]
            now += 13
        self.assertLess(enemy.hp, hp_before, "пули бойцов наносят урон вражескому кораблю")

    def test_rocket_base_damage_up_and_proximity_detonation(self) -> None:
        self.assertGreater(WEAPON_BASE_DAMAGE["rocket"], 110)
        self.assertGreater(ROCKET_PROXIMITY_RADIUS, 20)

        # Ракета НЕ попадает прямо в истребитель, а пролетает рядом — взрывается и ранит его сплешем
        e = EnemyFighter(500, wave=3)
        e.y = 300.0
        e.rect.center = (500, 300)
        # Прямое попадание при таком смещении невозможно
        rocket = Bullet(500 + 38, 300, (0, -1), damage=150, is_rocket=True, splash_radius=145)
        rocket.rect.center = (538, 300)
        self.assertFalse(e.collides_rect(rocket.rect), "прямого попадания быть не должно — проверяем именно подрыв рядом")

        hp_before = e.hp
        bullets = [rocket]
        splashes, _ = handle_bullets_vs_enemies(bullets, [e], 10_000)
        self.assertEqual(bullets, [], "ракета взорвалась рядом с врагом и исчезла с поля")
        self.assertEqual(len(splashes), 1)
        self.assertLess(e.hp, hp_before, "враг получил урон от взрыва рядом")

        # То же у астероидов: пролёт рядом подрывает ракету
        from floker.entities import Asteroid
        rock = Asteroid(100, 50, speed=0)
        rock.rect.center = (200, 300)
        rocket2 = Bullet(200 + 36, 300, (0, -1), damage=150, is_rocket=True, splash_radius=145)
        rocket2.rect.center = (236, 300)
        bullets2 = [rocket2]
        _, splashes2, _, _ = handle_bullet_hits(bullets2, [rock])
        self.assertEqual(bullets2, [])
        self.assertEqual(len(splashes2), 1)

    def test_cannon_bullet_speed_significantly_faster(self) -> None:
        self.assertGreaterEqual(WEAPON_BULLET_SPEED_MULT["cannon"], 1.5)

        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g._start_game(1)
                g.player.rect.center = (640, 800)
                now = pygame.time.get_ticks()
                g._fire_weapon(now + 1000, (640, 200))
                self.assertTrue(g.bullets)
                b = g.bullets[-1]
                spd = math.hypot(b.vx, b.vy)
                self.assertGreater(spd, BULLET_SPEED * 1.5, f"снаряды пушки должны лететь намного быстрее базовых 10 px/кадр: {spd}")
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_upgrade_names_are_clean_not_slop(self) -> None:
        self.assertNotEqual(UPGRADE_INFO["damage"][0], "Мощность урона")
        for key, (title, desc) in UPGRADE_INFO.items():
            self.assertNotIn("Мощность урона", title)
            self.assertNotIn("Оружие:", title)
            self.assertTrue(title and len(title) <= 26)


class TurretBalanceUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_half_screen_range_and_100_percent_asteroid_destruction(self) -> None:
        from floker.constants import (
            TURRET_MIN_RANGE,
            TURRET_RANGE_SCREEN_FRACTION,
            TURRET_SHIP_LOCK_MS,
            TURRET_SHIP_TURN_SPEED,
            TURRET_TURN_SPEED,
        )
        from floker.entities import Asteroid, Turret

        self.assertEqual(TURRET_RANGE_SCREEN_FRACTION, 0.5)
        self.assertEqual(TURRET_MIN_RANGE, 0)
        self.assertLess(TURRET_SHIP_TURN_SPEED, TURRET_TURN_SPEED)
        self.assertGreaterEqual(TURRET_SHIP_LOCK_MS, 1000)

        pygame.display.set_mode((1280, 720))
        origin = (640, 680)  # половина ширины 1280 = 640 px радиуса

        # 1) Астероид в радиусе половины экрана (расстояние ~500 < 640) с большим HP — уничтожается на 100%
        near_rock = Asteroid(0, 50, speed=0)
        near_rock.rect.center = (640, 180)
        near_rock.hp = 200
        t = Turret(0)
        now = 10_000
        for _ in range(300):
            now += 20
            t.update(now, origin, [near_rock], [])
            if near_rock.hp <= 0:
                break
        self.assertLessEqual(near_rock.hp, 0, "турель должна уничтожить астероид в радиусе в 100% случаев")
        self.assertEqual(t.shots_missed, 0, "по астероидам промахов быть не должно")

        # 2) Астероид за пределами половины экрана (у дальнего верхнего угла, расстояние ~877 > 640) — вне радиуса
        outside_rock = Asteroid(0, 50, speed=0)
        outside_rock.rect.center = (40, 40)
        t2 = Turret(0)
        now = 20_000
        for _ in range(80):
            now += 20
            t2.update(now, origin, [outside_rock], [])
        self.assertIsNone(t2.target_pos, "астероид дальше половины экрана не должен браться в наведение")
        self.assertEqual(t2.shots_fired, 0)
        self.assertEqual(outside_rock.hp, 20)

    def test_turret_shoots_ships_but_aims_longer(self) -> None:
        from floker.entities import Turret

        origin = (640, 980)
        ship = EnemyFighter(400, wave=4)
        ship.x, ship.y = 320.0, 500.0
        ship.rect.center = (320, 500)

        # Для сравнения время захвата астероида на том же азимуте
        from floker.entities import Asteroid
        rock = Asteroid(295, 50, speed=0)
        rock.rect.center = (320, 500)

        t_ship = Turret(0)
        t_ship.angle = -math.pi / 2  # смотрит вертикально вверх — нужен большой доворот на ~45°
        t_ship.target_angle = t_ship.angle
        now = 50_000
        ship_first_shot_ms = None
        start_now = now
        for _ in range(400):  # до 8 секунд
            now += 20
            t_ship.update(now, origin, [], [ship])
            if t_ship.shots_fired > 0:
                ship_first_shot_ms = now - start_now
                break

        t_rock = Turret(0)
        t_rock.angle = -math.pi / 2
        t_rock.target_angle = t_rock.angle
        now_r = 50_000
        rock_first_shot_ms = None
        start_r = now_r
        for _ in range(400):
            now_r += 20
            t_rock.update(now_r, origin, [rock], [])
            if t_rock.shots_fired > 0:
                rock_first_shot_ms = now_r - start_r
                break

        self.assertIsNotNone(ship_first_shot_ms, "по истечении времени наведения турель открывает огонь по кораблю")
        self.assertIsNotNone(rock_first_shot_ms)
        self.assertGreater(ship_first_shot_ms, 1300, "наведение на корабль должно занимать заметное время")
        self.assertGreater(ship_first_shot_ms, rock_first_shot_ms * 2.5,
                           f"по кораблям наводиться должны намного дольше, чем по камням (ship {ship_first_shot_ms} мс vs rock {rock_first_shot_ms} мс)")


class FullscreenAndCursorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_fullscreen_toggle_in_settings_persists_and_hotkeys_work(self) -> None:
        from floker.game import MENU, PLAYING, Game
        from floker.systems.bank import BankStorage
        from floker.ui.menu import Menu

        menu = Menu()
        menu.open_settings("main")
        actions = [a for a, _ in menu._items()]
        self.assertIn("fullscreen", actions)
        # Все кнопки настроек без наложений на каждом разрешении
        for w, h in RESOLUTIONS:
            pygame.display.set_mode((w, h))
            rects = menu._item_rects()
            for a, b in zip(rects, rects[1:]):
                self.assertLess(a.bottom, b.top)
            self.assertLess(rects[-1].bottom, h - 20)
            canvas = pygame.Surface((w, h))
            menu.draw(canvas, 0)
        pygame.display.set_mode((1280, 720))

        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "save.json"
            g = Game(save_path=save_path)
            try:
                self.assertFalse(g.menu.fullscreen)
                # Отдельное меню: стрелка вправо меняет значение и возвращает действие
                menu.fullscreen = False
                menu.selected = actions.index("fullscreen")
                self.assertEqual(
                    menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT)),
                    "fullscreen_changed",
                )
                self.assertTrue(menu.fullscreen)

                # Пункт меню в игре переключает режим и применяет окно через Game
                g.menu.open_settings("main")
                idx = [a for a, _ in g.menu._items()].index("fullscreen")
                g.menu.selected = idx
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
                g._handle_events()
                self.assertTrue(g.menu.fullscreen)
                self.assertTrue(BankStorage(save_path).get_settings()["fullscreen"])
                self.assertTrue(bool(g.screen.get_flags() & pygame.FULLSCREEN))

                # Alt+Enter и F11 переключают туда-обратно
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=pygame.KMOD_LALT))
                g._handle_events()
                self.assertFalse(g.menu.fullscreen)
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F11))
                g._handle_events()
                self.assertTrue(g.menu.fullscreen)

                # Повторный запуск Game подхватывает сохранённый режим
                g._save_menu_settings()
                g2 = Game(save_path=save_path)
                try:
                    self.assertTrue(g2.menu.fullscreen)
                    self.assertTrue(bool(g2.screen.get_flags() & pygame.FULLSCREEN))
                finally:
                    g2.audio.pause_music()
                    pygame.mixer.music.stop()
            finally:
                g.menu.fullscreen = False
                g._apply_resolution()
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_system_cursor_hidden_in_gameplay_and_restored_in_menu(self) -> None:
        from floker.game import MENU, PLAYING, Game

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g.state = MENU
                g._draw()
                self.assertFalse(g._hw_cursor_hidden)

                g._start_game(1)
                self.assertEqual(g.state, PLAYING)
                g._draw()
                self.assertTrue(g._hw_cursor_hidden)

                g._pause_game()
                g._draw()
                self.assertFalse(g._hw_cursor_hidden)
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()


if __name__ == "__main__":
    unittest.main()
