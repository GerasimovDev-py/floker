"""Тесты баланса: рероллы (30/+50, макс 2 за волну, цена за уровень), стрельба врагов с появления на экране,
редкая «Ширина залпа», HP мобов +50%, бафф линкора и новый бафф лечения (+15 HP, макс 2 за волну)."""

import math
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.constants import (
    BOSS_DRONE_RESPAWN_MS,
    BOSS_TURRET_BULLET_SPEED,
    BOSS_TURRET_DAMAGE,
    BOSS_TURRET_INTERVAL_MS,
    CREDITS_PER_KILL,
    ENEMY_LIGHT_HP,
    ENEMY_LIGHT_HP_PER_WAVE,
    FRIGATE_HP_MAX,
    FRIGATE_SHIELD_MAX,
    HEAL_BUFF_AMOUNT,
    HEAL_BUFF_MAX_PER_WAVE,
    MAX_REROLLS_PER_WAVE,
    REROLL_BASE_COST,
    REROLL_STEP_COST,
    SPREAD_ROLL_WEIGHT,
    UPGRADE_PRICES,
    WAVE_BASE_COUNT,
    WAVE_BONUS_BASE,
    WAVE_BONUS_STEP,
)
from floker.entities import Buff, EnemyDreadnought, EnemyFighter, EnemyFrigate, Player
from floker.systems.build import PlayerBuild
from floker.systems.upgrades import get_upgrade_cost, reroll_upgrades, roll_upgrades


class RerollBalanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_reroll_cost_and_limit_rules(self) -> None:
        self.assertEqual(REROLL_BASE_COST, 30)
        self.assertEqual(REROLL_STEP_COST, 50)
        self.assertEqual(MAX_REROLLS_PER_WAVE, 2)

        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "save.json")
            try:
                g._start_game(1)
                g.credits = 1000
                g.shop.open(1, ["damage", "fire_rate", "squad"])
                self.assertEqual(g.shop.reroll_cost, 30)
                self.assertEqual(g.shop.rerolls_left, 2)

                # Первый реролл стоит 30, второй 80 — оба в пределах одной волны
                g._reroll_shop()
                self.assertEqual(g.credits, 1000 - 30)
                self.assertEqual(g.shop.reroll_cost, 80)
                self.assertEqual(g.shop.rerolls_left, 1)

                g._reroll_shop()
                self.assertEqual(g.credits, 1000 - 30 - 80)
                self.assertEqual(g.shop.reroll_cost, 130)
                self.assertEqual(g.shop.rerolls_left, 0)

                # Третий реролл за ту же волну запрещён: ни деньги, ни карты не меняются
                credits_after_two = g.credits
                choices_after_two = list(g.shop.choices)
                g._reroll_shop()
                self.assertEqual(g.credits, credits_after_two)
                self.assertEqual(g.shop.choices, choices_after_two)
                self.assertIn("Лимит", g.shop_note)

                # Магазин следующей волны: лимит снова 2, но цена СОХРАНЯЕТСЯ (130, а не 30)
                g.shop.open(2, ["damage", "base_hp", "turret"])
                self.assertEqual(g.shop.rerolls_left, 2)
                self.assertEqual(g.shop.reroll_cost, 130)
                g._reroll_shop()
                self.assertEqual(g.credits, credits_after_two - 130)
                self.assertEqual(g.shop.reroll_cost, 180)

                # Отрисовка магазина с исчерпанным лимитом и большой ценой не падает
                g._reroll_shop()
                for res in ((800, 600), (1280, 720), (1920, 1080)):
                    canvas = pygame.Surface(res)
                    g.shop.draw(canvas, 500, 0, g.build, g.shop_note)

                # Новый уровень (планета) — цена реролла сбрасывается до базовой 30
                g._start_game(2)
                self.assertEqual(g.shop.reroll_cost, 30)
                self.assertEqual(g.shop.rerolls_left, 2)
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()


class ImmediateEnemyFireTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_fighter_shoots_immediately_upon_appearing_on_screen(self) -> None:
        sw, sh = 1280, 720
        player = Player()
        player.rect.center = (640, 620)
        e = EnemyFighter(640, wave=3, difficulty="normal", anchor_rx=0.5, rng=random.Random(11))
        self.assertEqual(e.state, "entry")

        now = 10_000
        appeared_ms = None
        first_shot_delay_ms = None
        state_at_first_shot = None
        y_at_first_shot = None
        for _ in range(200):  # 4 секунды полёта
            now += 20
            shots = e.update(now, player, sw, sh, [], [e])
            if appeared_ms is None and e.can_engage():
                appeared_ms = now
            if shots and first_shot_delay_ms is None:
                first_shot_delay_ms = now - appeared_ms if appeared_ms is not None else None
                state_at_first_shot = e.state
                y_at_first_shot = e.y

        self.assertIsNotNone(appeared_ms)
        self.assertIsNotNone(first_shot_delay_ms, "истребитель должен открыть огонь сразу после появления на экране")
        self.assertLessEqual(first_shot_delay_ms, 900, "первый залп — вскоре после появления, без ожидания середины экрана")
        self.assertEqual(state_at_first_shot, "entry", "истребитель стреляет ещё во время подлёта, не долетев до точки маневра")
        self.assertLess(y_at_first_shot, sh * 0.25, "первый залп выпущен в верхней четверти экрана, далеко от середины")

    def test_frigate_turrets_fire_immediately_upon_appearing_on_screen(self) -> None:
        sw, sh = 1280, 720
        player = Player()
        player.rect.center = (640, 620)
        f = EnemyFrigate(640, wave=7, difficulty="normal", anchor_rx=0.5, rng=random.Random(5))
        self.assertEqual(f.state, "entry")

        now = 20_000
        state_at_first_shot = None
        y_at_first_shot = None
        first_shot_ms = None
        for _ in range(120):  # 2.4 секунды
            now += 20
            shots = f.update(now, player, sw, sh, [], [f], missiles_out=[])
            if shots and first_shot_ms is None:
                first_shot_ms = now
                state_at_first_shot = f.state
                y_at_first_shot = f.y

        self.assertIsNotNone(first_shot_ms, "турели фрегата сразу стреляют, как только корабль виден на экране")
        self.assertEqual(state_at_first_shot, "entry", "фрегат стреляет уже на этапе влёта, не дожидаясь середины экрана")
        self.assertLess(y_at_first_shot, sh * 0.3, "фрегат открывает огонь далеко выше середины и своего боевого коридора")


class SpreadRarityAndHpTests(unittest.TestCase):
    def test_spread_is_mega_rare_in_shop_and_reroll(self) -> None:
        self.assertLess(SPREAD_ROLL_WEIGHT, 0.2)
        build = PlayerBuild()
        rng = random.Random(2026)
        rolls = 20_000
        spread_count = 0
        other_counts = {k: 0 for k in UPGRADE_PRICES if k != "spread"}
        for _ in range(rolls):
            cards = roll_upgrades(build, 3, rng, allow_repair=True)
            self.assertEqual(len(cards), 3)
            self.assertEqual(len(set(cards)), 3, "карты в одном магазине не должны повторяться")
            if "spread" in cards:
                spread_count += 1
            for c in cards:
                if c in other_counts:
                    other_counts[c] += 1

        spread_shop_rate = spread_count / rolls
        # Доля магазинов с «Шириной залпа» очень мала (< 5% против ~30% раньше) и карта в разы реже обычной
        self.assertLess(spread_shop_rate, 0.05, f"ширина залпа всё ещё слишком частая: {spread_shop_rate:.3f}")
        expected_regular_per_slot = sum(other_counts.values()) / (rolls * 3)
        spread_per_slot = spread_count / (rolls * 3)
        self.assertLess(spread_per_slot, expected_regular_per_slot / 8)

        # Реролл тоже подчиняется малому шансу и не выдаёт дубликаты
        for seed in range(300):
            r = reroll_upgrades(build, ["damage", "squad", "turret"], 3, random.Random(seed), allow_repair=True)
            self.assertEqual(len(set(r)), 3)

    def test_mobs_hp_increased_by_50_percent(self) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))
        self.assertAlmostEqual(ENEMY_LIGHT_HP / 155.0, 1.5, delta=0.01)
        self.assertGreaterEqual(ENEMY_LIGHT_HP_PER_WAVE, 7 * 1.5)
        self.assertEqual(FRIGATE_HP_MAX, int(580 * 1.5))
        self.assertEqual(FRIGATE_SHIELD_MAX, int(260 * 1.5))

        fighter = EnemyFighter(400, wave=2)
        self.assertEqual(fighter.max_hp, ENEMY_LIGHT_HP)
        frigate = EnemyFrigate(600, wave=7)
        self.assertEqual(frigate.max_hp, FRIGATE_HP_MAX)
        self.assertEqual(frigate.max_shield, FRIGATE_SHIELD_MAX)


class BossBuffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_drone_respawn_faster_and_turrets_stronger_faster_more_accurate(self) -> None:
        self.assertLess(BOSS_DRONE_RESPAWN_MS, 3000)
        self.assertGreater(BOSS_TURRET_BULLET_SPEED, 8.6)
        self.assertLess(BOSS_TURRET_INTERVAL_MS, 115)
        self.assertGreater(BOSS_TURRET_DAMAGE, 6)

        boss = EnemyDreadnought(640, 1280, 720)
        now = 100_000
        boss.start_combat(now)
        player = Player()
        player.rect.center = (640, 640)
        player.vx = player.vy = 0.0

        shots = []
        for _ in range(150):  # 3 секунды модельного времени по 20 мс
            now += 20
            shots.extend(boss.update(now, player, 1280, 720))

        # За 3 секунды при интервале 75 мс должно быть заметно больше выстрелов, чем при прежних 115 мс
        self.assertGreaterEqual(len(shots), 28, f"скорострельность турелей линкора не выросла: {len(shots)} выстр./3с")
        self.assertTrue(all(b.damage == BOSS_TURRET_DAMAGE == 9 for b in shots))
        for b in shots:
            spd = math.hypot(b.vx, b.vy)
            self.assertAlmostEqual(spd, BOSS_TURRET_BULLET_SPEED, delta=0.01)

        # Точность по неподвижной цели: лучи проходят очень близко к центру игрока
        px, py = player.rect.center
        misses = []
        for b in shots:
            len_sq = b.vx * b.vx + b.vy * b.vy
            t = max(0.0, ((px - b.x) * b.vx + (py - b.y) * b.vy) / len_sq)
            cx, cy = b.x + b.vx * t, b.y + b.vy * t
            misses.append(math.hypot(px - cx, py - cy))
        misses.sort()
        median_miss = misses[len(misses) // 2]
        self.assertLess(median_miss, 8.0, f"турели линкора должны быть очень точными, медианный промах {median_miss:.1f}px")

        # Проверяем интервал возрождения дронов с защитным полем
        boss2 = EnemyDreadnought(640, 1280, 720)
        t0 = 50_000
        boss2.start_combat(t0)
        for i, d in enumerate(boss2.drones):
            d.take_damage(d.hp + 1, t0)
            boss2.on_drone_killed(t0 + i)
        self.assertEqual(boss2.drone_respawn_at, t0 + 1 + BOSS_DRONE_RESPAWN_MS)
        boss2.update(t0 + BOSS_DRONE_RESPAWN_MS - 50, player, 1280, 720)
        self.assertFalse(boss2.field_active)
        boss2.update(t0 + 1 + BOSS_DRONE_RESPAWN_MS + 10, player, 1280, 720)
        self.assertTrue(boss2.field_active, "новая пара дронов вылетает ровно через сокращённый интервал")


class HealBuffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_heal_buff_drops_at_most_twice_per_wave_and_resets_next_wave(self) -> None:
        from floker.game import Game

        self.assertEqual(HEAL_BUFF_AMOUNT, 15)
        self.assertEqual(HEAL_BUFF_MAX_PER_WAVE, 2)

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "save.json")
            try:
                g._start_game(1)
                self.assertTrue(g.waves.can_drop_heal_buff())

                # Даже при шансе 100% за одну волну выпадает ровно 2 баффа лечения
                results = [g._try_spawn_heal_buff(chance=1.0) for _ in range(10)]
                self.assertEqual(results.count(True), 2)
                heal_buffs = [b for b in g.buffs if b.kind == "heal"]
                self.assertEqual(len(heal_buffs), 2)

                # Дроп с убийства врагов тоже не превышает общий лимит волны
                e = EnemyFighter(300, wave=2)
                e.y, e.hp = 200.0, 0
                g.enemies.append(e)
                with mock.patch("random.random", return_value=0.0):
                    g._collect_enemy_deaths()
                self.assertEqual(len([b for b in g.buffs if b.kind == "heal"]), 2)

                # Следующая волна — лимит сбрасывается и снова можно выпустить максимум 2
                g.waves.start_rest(10_000)
                self.assertEqual(g.waves.heal_buffs_dropped, 0)
                self.assertTrue(g.waves.can_drop_heal_buff())
                results_w2 = [g._try_spawn_heal_buff(chance=1.0) for _ in range(5)]
                self.assertEqual(results_w2.count(True), 2)
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_picking_up_heal_buff_restores_15_hp_capped_at_max(self) -> None:
        from floker.game import PLAYING, Game

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "save.json")
            try:
                g._start_game(1)
                now = pygame.time.get_ticks()
                g.waves.next_spawn_at = now + 1_000_000  # не спавнить астероиды во время теста
                g.waves.next_enemy_spawn_at = now + 1_000_000
                g.waves.next_frigate_spawn_at = now + 1_000_000

                g.player.hp = 60
                b = Buff(g.player.rect.centerx, float(g.player.rect.y), kind="heal")
                b.rect.center = g.player.rect.center
                b.y = float(b.rect.y)
                g.buffs.append(b)
                with mock.patch("pygame.time.get_ticks", return_value=now):
                    g._update()
                self.assertEqual(g.state, PLAYING)
                self.assertEqual(g.player.hp, 75, "подбор баффа лечит ровно на +15 HP")
                self.assertGreater(g.heal_notice_until, now)
                g._draw()  # кадр с зелёной плашкой «+15 HP» отрисовывается без ошибок

                # Не лечит выше максимального HP
                g.player.hp = 95
                b2 = Buff(g.player.rect.centerx, float(g.player.rect.y), kind="heal")
                b2.rect.center = g.player.rect.center
                b2.y = float(b2.rect.y)
                g.buffs.append(b2)
                with mock.patch("pygame.time.get_ticks", return_value=now + 20):
                    g._update()
                self.assertEqual(g.player.hp, 100)

                # Старый бафф скорострельности по-прежнему даёт стак скорострельности и не лечит
                g.player.hp = 50
                fr = Buff(g.player.rect.centerx, float(g.player.rect.y), kind="fire_rate")
                fr.rect.center = g.player.rect.center
                fr.y = float(fr.rect.y)
                g.buffs.append(fr)
                stacks_before = g.fire_rate_buff.stacks
                with mock.patch("pygame.time.get_ticks", return_value=now + 40):
                    g._update()
                self.assertEqual(g.player.hp, 50)
                self.assertEqual(g.fire_rate_buff.stacks, stacks_before + 1)

                # Сам значок баффа отрисовывается с видимым непрозрачным содержимым
                surf = pygame.Surface((120, 120), pygame.SRCALPHA)
                hb = Buff(40, 40, kind="heal")
                hb.rect.center = (60, 60)
                hb.draw(surf)
                self.assertIsNotNone(surf.get_bounding_rect(min_alpha=20))
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()


if __name__ == "__main__":
    unittest.main()
