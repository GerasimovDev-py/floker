"""Проверки ключевых механик: меню сложности, оружие, баланс, волны, турели, UI и звук."""

import json
import math
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.audio import (
    SR,
    SoundManager,
    _synth_cannon_shot,
    _synth_machinegun_shot,
    ensure_audio_assets,
)
from floker.constants import (
    CREDITS_PER_KILL,
    UPGRADE_PRICES,
    WAVE_BASE_COUNT,
    WAVE_BONUS_BASE,
    WAVE_BONUS_STEP,
    WAVE_COUNT_STEP,
)
from floker.entities import Asteroid, Turret
from floker.entities.turret import get_pivot_position
from floker.systems.bank import BankStorage
from floker.systems.build import PlayerBuild
from floker.systems.upgrades import UPGRADE_INFO, get_upgrade_cost, reroll_upgrades, roll_upgrades
from floker.systems.waves import WaveManager
from floker.ui.fonts import draw_text, render_text, text_width
from floker.ui.icons import draw_item_icon
from floker.ui.menu import Menu


class MenuDifficultyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1920, 1080))

    def test_difficulty_selector_in_settings_and_initial_choice_screen(self) -> None:
        menu = Menu()
        menu.open_settings("main")
        actions = [action for action, _ in menu._items()]
        self.assertIn("difficulty", actions)

        # В настройках сложность меняется стрелками и сообщает об изменении для сохранения
        menu.selected = actions.index("difficulty")
        action = menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
        self.assertEqual(action, "difficulty_changed")
        self.assertEqual(menu.difficulty, "hard")
        menu.difficulty = "normal"

        # Экран карточек используется при самом первом запуске (до первого сохранения сложности)
        self.assertEqual(menu._activate("start"), "start")
        menu.open_difficulty()
        self.assertEqual(menu.screen, "difficulty")
        self.assertEqual(menu.difficulty, "normal")

        action = menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT))
        self.assertIsNone(action)
        action = menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        self.assertEqual(action, "difficulty:easy")
        self.assertEqual(menu.difficulty, "easy")

    def test_difficulty_card_mouse_click(self) -> None:
        menu = Menu()
        menu.open_difficulty()
        cards, _ = menu._difficulty_rects()
        target = cards[2].center
        action = menu.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=target))
        self.assertEqual(action, "difficulty:hard")
        self.assertEqual(menu.difficulty, "hard")


class WeaponLockTests(unittest.TestCase):
    def test_selected_weapon_stays_locked_and_excluded_from_rewards(self) -> None:
        build = PlayerBuild()
        rng = random.Random(123)
        initial_sets = {tuple(roll_upgrades(build, 3, rng)) for _ in range(60)}
        self.assertTrue(any("minigun" in s or "rocket" in s for s in initial_sets))

        self.assertTrue(build.select_weapon("rocket"))
        self.assertFalse(build.select_weapon("minigun"))
        self.assertEqual(build.weapon, "rocket")
        self.assertTrue(build.weapon_chosen)

        for seed in range(100):
            r = random.Random(seed)
            choices = roll_upgrades(build, 3, r)
            self.assertTrue(choices)
            self.assertTrue(all(c not in ("minigun", "rocket") for c in choices))
            rerolled = reroll_upgrades(build, choices, 3, r)
            self.assertTrue(all(c not in ("minigun", "rocket") for c in rerolled))

    def test_game_shop_replaces_other_weapon_cards_immediately(self) -> None:
        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp_dir:
            game = Game(save_path=Path(tmp_dir) / "save.json")
            try:
                game._start_game(1)
                game.credits = 500
                game.shop.open(1, ["rocket", "minigun", "damage"])
                game._buy_shop_item(0)
                self.assertEqual(game.build.weapon, "rocket")
                self.assertTrue(game.build.weapon_chosen)
                self.assertEqual(game.shop.choices[1] in ("minigun", "rocket"), False)
                self.assertNotIn("minigun", game.shop.choices)
                credits_after_buy = game.credits
                self.assertLess(credits_after_buy, 500)

                # Прямая попытка купить чужой тип оружия не списывает деньги и не меняет билд
                game.shop.choices[2] = "minigun"
                game._buy_shop_item(2)
                self.assertEqual(game.credits, credits_after_buy)
                self.assertEqual(game.build.weapon, "rocket")
            finally:
                game.audio.pause_music()


class PersistentProfileTests(unittest.TestCase):
    def setUp(self) -> None:
        from floker.game import Game

        self._game_cls = Game
        pygame.init()
        pygame.display.set_mode((1920, 1080))
        self._tmp = tempfile.TemporaryDirectory()
        self.save_path = Path(self._tmp.name) / "floker_save.json"

    def tearDown(self) -> None:
        pygame.mixer.music.stop()
        pygame.display.set_mode((1920, 1080))
        self._tmp.cleanup()

    def _keys(self, *keys: int) -> None:
        pygame.event.clear()
        for key in keys:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))

    def _step(self, game) -> None:
        game._handle_events()

    def test_difficulty_asked_once_then_skipped_after_menu_and_full_restart(self) -> None:
        from floker.game import GALAXY_MAP, PAUSED, PLAYING

        # Старый сейв игрока содержит только банк
        self.save_path.write_text(json.dumps({"bank": 936}), encoding="utf-8")
        game = self._game_cls(save_path=self.save_path)
        try:
            self.assertEqual(game.bank_storage.bank, 936)
            self.assertIsNone(game.bank_storage.get_difficulty())
            self.assertEqual(game.menu.difficulty, "normal")

            # Первый «Начать игру» показывает экран выбора сложности
            self._keys(pygame.K_RETURN)
            self._step(game)
            self.assertEqual(game.menu.screen, "difficulty")

            # Выбираем «Сложно» кликом по карточке — выбор сразу сохраняется и ведёт на карту
            hard_card = game.menu._difficulty_rects()[0][2]
            pygame.event.clear()
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=hard_card.center))
            self._step(game)
            self.assertEqual(game.state, GALAXY_MAP)
            self.assertEqual(game.menu.difficulty, "hard")
            self.assertEqual(game.bank_storage.get_difficulty(), "hard")

            # Начинаем уровень (выбор способности -> старт), выходим через паузу в главное меню
            self._keys(pygame.K_RETURN)
            self._step(game)
            self.assertEqual(game.state, "ability_select")
            self._keys(pygame.K_1)
            self._step(game)
            self.assertEqual(game.state, PLAYING)
            self._keys(pygame.K_ESCAPE)
            self._step(game)
            self.assertEqual(game.state, PAUSED)
            self._keys(pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN)
            self._step(game)
            self.assertEqual(game.menu.screen, "main")
            self.assertEqual(game.state, "menu")

            # Повторное «Начать игру» сразу открывает карту, не спрашивая сложность заново
            self._keys(pygame.K_RETURN)
            self._step(game)
            self.assertEqual(game.state, GALAXY_MAP)
            self.assertEqual(game.menu.difficulty, "hard")
            game.audio.pause_music()
        finally:
            game.audio.pause_music()

        # Полный перезапуск игры — сложность и банк по-прежнему на месте
        game2 = self._game_cls(save_path=self.save_path)
        try:
            self.assertEqual(game2.bank_storage.bank, 936)
            self.assertEqual(game2.menu.difficulty, "hard")
            self._keys(pygame.K_RETURN)
            self._step(game2)
            self.assertEqual(game2.state, GALAXY_MAP)
            self.assertEqual(game2.menu.difficulty, "hard")
        finally:
            game2.audio.pause_music()

    def test_settings_and_bank_deposit_preserve_each_other(self) -> None:
        from floker.constants import RESOLUTIONS

        target_res_index = RESOLUTIONS.index((1280, 720))
        self.save_path.write_text(json.dumps({
            "bank": 50,
            "difficulty": "easy",
            "settings": {"resolution_index": target_res_index, "sfx_volume": 80, "music_volume": 30},
        }), encoding="utf-8")

        game = self._game_cls(save_path=self.save_path)
        try:
            self.assertEqual(game.screen.get_size(), (1280, 720))
            self.assertEqual(game.menu.difficulty, "easy")
            self.assertEqual(game.audio.sfx_volume, 0.8)
            self.assertAlmostEqual(game.audio.music_volume, 0.3)
            self.assertIsNotNone(game.bank_storage.get_difficulty())

            # Открываем настройки из главного меню (selected=1)
            self._keys(pygame.K_DOWN, pygame.K_RETURN)
            self._step(game)
            self.assertEqual(game.menu.screen, "settings")

            # Строка 0 — сложность: стрелка вправо easy -> normal и сразу на диск
            self._keys(pygame.K_RIGHT)
            self._step(game)
            self.assertEqual(game.menu.difficulty, "normal")
            self.assertEqual(BankStorage(self.save_path).get_difficulty(), "normal")

            # Строка 3 — громкость звуков (+10), строка 4 — громкость музыки (-10)
            self._keys(pygame.K_DOWN, pygame.K_DOWN, pygame.K_DOWN, pygame.K_RIGHT)
            self._step(game)
            self._keys(pygame.K_DOWN, pygame.K_LEFT)
            self._step(game)
            self.assertEqual(game.menu.sfx_volume, 90)
            self.assertEqual(game.menu.music_volume, 20)

            # Строка 1 — разрешение (сдвигаем на следующее в списке)
            self._keys(pygame.K_UP, pygame.K_UP, pygame.K_UP, pygame.K_RIGHT)
            self._step(game)
            self.assertEqual(game.menu.resolution_index, target_res_index + 1)
            self.assertEqual(game.screen.get_size(), RESOLUTIONS[target_res_index + 1])

            # Пополнение банка через игровой метод не должно затирать сложность и настройки
            game.credits = 40
            game._save_to_bank()
            raw = json.loads(self.save_path.read_text(encoding="utf-8"))
            self.assertEqual(raw["bank"], 92)  # 50 + 40 + 2 бонуса
            self.assertEqual(raw["difficulty"], "normal")
            self.assertEqual(raw["settings"]["sfx_volume"], 90)
            self.assertEqual(raw["settings"]["music_volume"], 20)
            self.assertEqual(raw["settings"]["resolution_index"], target_res_index + 1)

            fresh = BankStorage(self.save_path)
            self.assertEqual(fresh.bank, 92)
            self.assertEqual(fresh.get_difficulty(), "normal")
            self.assertEqual(fresh.get_settings(), raw["settings"])

            # Из главного меню старт идёт сразу на карту с выбранной в настройках сложностью
            game._go_to_main_menu()
            self._keys(pygame.K_RETURN)
            self._step(game)
            self.assertEqual(game.state, "galaxy_map")
            self.assertEqual(game.menu.difficulty, "normal")
        finally:
            game.audio.pause_music()

    def test_corrupted_fields_fallback_and_unknown_fields_survive(self) -> None:
        self.save_path.write_text(json.dumps({
            "bank": "oops",
            "difficulty": "nightmare",
            "settings": {"resolution_index": 999, "sfx_volume": 500, "music_volume": -10},
            "future_progress": {"unlocked": [1]},
        }), encoding="utf-8")
        storage = BankStorage(self.save_path)
        self.assertEqual(storage.bank, 0)
        self.assertIsNone(storage.get_difficulty())
        settings = storage.get_settings()
        self.assertEqual(settings["sfx_volume"], 100)
        self.assertEqual(settings["music_volume"], 0)

        self.assertFalse(storage.set_difficulty("nightmare"))
        self.assertTrue(storage.set_difficulty("easy"))
        storage.deposit(15)
        raw = json.loads(self.save_path.read_text(encoding="utf-8"))
        self.assertEqual(raw["bank"], 15)
        self.assertEqual(raw["difficulty"], "easy")
        self.assertEqual(raw["future_progress"], {"unlocked": [1]})


class EconomyAndWaveTests(unittest.TestCase):
    def test_wave_economy_prevents_buying_three_upgrades_per_wave(self) -> None:
        from floker.constants import ENEMY_KILL_CREDITS, wave_clear_bonus

        build = PlayerBuild()
        wave_one_payout = WAVE_BASE_COUNT * CREDITS_PER_KILL + wave_clear_bonus(1)
        lvl0_costs = sorted(get_upgrade_cost(key, PlayerBuild()) for key in UPGRADE_PRICES)
        # На 1-й волне повышенная награда позволяет купить сильное улучшение или 2 дешёвых, но не 3 сразу
        self.assertGreaterEqual(wave_one_payout, get_upgrade_cost("damage", build))
        self.assertLess(wave_one_payout, sum(lvl0_costs[:3]))

        # На 2-й волне тоже повышенный бонус — доход ощутимо больше базового 26+4*w
        wave_two_payout = (WAVE_BASE_COUNT + WAVE_COUNT_STEP) * CREDITS_PER_KILL + wave_clear_bonus(2) + 2 * ENEMY_KILL_CREDITS
        self.assertGreater(wave_clear_bonus(1), WAVE_BONUS_BASE + WAVE_BONUS_STEP * 1)
        self.assertGreater(wave_clear_bonus(2), WAVE_BONUS_BASE + WAVE_BONUS_STEP * 2)
        self.assertGreater(wave_two_payout, 110)

        # Самые мощные улучшения стоят дороже слабых и вспомогательных; отряд дешевле турели
        cost = lambda key: get_upgrade_cost(key, build)
        self.assertGreater(cost("spread"), cost("fire_rate"))
        self.assertGreater(cost("fire_rate"), cost("damage"))
        self.assertGreater(cost("damage"), cost("move_speed"))
        self.assertGreater(cost("turret"), cost("squad"))
        self.assertGreater(cost("squad"), 30)
        self.assertEqual(cost("repair"), cost("base_hp") * 2)

    def test_waves_grow_in_count_speed_and_spawn_density(self) -> None:
        waves = WaveManager()
        totals = []
        speed_mults = []
        intervals = []
        for wave_num in range(1, 6):
            waves.wave = wave_num
            totals.append(WaveManager._total_for(wave_num))
            speed_mults.append(waves.speed_multiplier)
            intervals.append(waves.spawn_interval_for(1000))
        self.assertEqual(totals, [WAVE_BASE_COUNT + WAVE_COUNT_STEP * i for i in range(5)])
        self.assertTrue(all(b > a for a, b in zip(totals, totals[1:])))
        self.assertTrue(all(b > a for a, b in zip(speed_mults, speed_mults[1:])))
        self.assertTrue(all(b < a for a, b in zip(intervals, intervals[1:])))

    def test_asteroid_accumulates_fractional_speed(self) -> None:
        pygame.init()
        pygame.display.set_mode((800, 600))
        a = Asteroid(100, 50, speed=1.25)
        for _ in range(8):
            a.update()
        self.assertEqual(a.rect.y, -50 + 10)


class TurretTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    @staticmethod
    def _asteroid_at(cx: int, cy: int) -> Asteroid:
        a = Asteroid(cx - 25, 50, speed=2.0)
        a.rect.center = (cx, cy)
        a.y = float(a.rect.y)
        return a

    def test_targets_nearest_and_aims_barrel_before_firing(self) -> None:
        origin = get_pivot_position(400, 1030)
        turret = Turret(0)
        # Ближайший астероид выше на экране; более низкий, но дальше по горизонтали — второй
        nearest = self._asteroid_at(origin[0] + 80, origin[1] - 160)   # dist ~179
        lower_farther = self._asteroid_at(origin[0] + 240, origin[1] - 60)  # dist ~247
        asteroids = [lower_farther, nearest]

        now = 10_000
        shot = turret.update(now, origin, asteroids)
        self.assertIsNone(shot, "ствол ещё доворачивается — выстрел до наведения недопустим")
        self.assertEqual(turret.target_pos, nearest.rect.center)

        fired = None
        for _ in range(120):
            now += 30
            # В этом тесте проверяем наведение и выбор цели, снимая ожидание перезарядки
            turret.last_shot = now - turret.interval
            hit = turret.update(now, origin, asteroids)
            if hit is not None:
                fired = hit
                break
        self.assertIs(fired, nearest)
        self.assertTrue(turret.locked)
        self.assertLessEqual(abs(turret.angle - turret.target_angle), 0.1)
        self.assertLess(nearest.hp, 20)
        self.assertEqual(lower_farther.hp, 20)


class FontUiAndAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1920, 1080))

    def test_font_baseline_height_and_anchors_stable(self) -> None:
        texts = ["КОРАБЛЬ", "б д у й р", "FLOKER"]
        heights = {render_text(t, 40, family="title", bold=True, spacing=4).get_height() for t in texts}
        self.assertEqual(len(heights), 1)

        surf = pygame.Surface((800, 300))
        r1 = draw_text(surf, "Корабль", (50, 50), 20, anchor="topleft")
        self.assertEqual((r1.left, r1.top), (50, 50))
        self.assertEqual(text_width("Корабль", 20), r1.width)

    def test_hud_shop_and_icons_render_cleanly_at_common_resolutions(self) -> None:
        from floker.ui.hud import Hud
        from floker.ui.shop import UpgradeShopUI

        surf = pygame.Surface((1920, 1080), pygame.SRCALPHA)
        build = PlayerBuild()
        build.levels.update({"fire_rate": 2, "spread": 1})
        hud = Hud()
        waves = WaveManager()
        for w, h in ((800, 600), (1280, 720), (1920, 1080)):
            canvas = pygame.Surface((w, h))
            hud.draw(canvas, 123456, build, 2, 27, waves, 1000, 75, 100)
            shop = UpgradeShopUI()
            shop.open(2, ["turret", "move_speed", "rocket"])
            shop.draw(canvas, 40, 100, build, "+5% к банку")

        for key in UPGRADE_INFO:
            draw_item_icon(surf, key, (100, 100), 48)
            draw_item_icon(surf, key, (200, 100), 30)
        self.assertIsNotNone(hud)

    def test_synthesized_gun_sounds_have_clean_envelopes_and_manager_loads(self) -> None:
        for synth, dur, seed in ((_synth_cannon_shot, 0.25, 5), (_synth_machinegun_shot, 0.05, 9)):
            samples = synth(dur, seed=seed)
            self.assertAlmostEqual(len(samples), int(dur * SR), delta=2)
            self.assertTrue(all(math.isfinite(v) for v in samples))
            self.assertGreater(max(abs(v) for v in samples), 0.35)
            self.assertLess(abs(samples[0]), 0.03)
            self.assertLess(abs(samples[-1]), 0.005)

        audio_dir = ensure_audio_assets()
        self.assertEqual((audio_dir / ".version").read_text(encoding="utf-8"), "6")
        for name in ("shoot_cannon_0.wav", "shoot_cannon_1.wav", "shoot_cannon_2.wav", "machinegun_base.wav"):
            self.assertTrue((audio_dir / name).exists())

        manager = SoundManager()
        self.assertTrue(manager.available)
        self.assertEqual(len(manager._shoot_tiers), 6)
        self.assertTrue(all(len(tier) == 3 for tier in manager._shoot_tiers))
        self.assertEqual(len(manager._mg_tiers), 4)
        self.assertTrue(all(len(tier) == 4 for tier in manager._mg_tiers))
        manager.play_shoot(400)
        manager.play_machinegun(85)


if __name__ == "__main__":
    unittest.main()
