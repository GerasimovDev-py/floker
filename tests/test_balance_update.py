"""Проверки баланс-обновления: баффы 40с, ремонт базы 30%, огнестрельный звук, винтовка и HP врагов."""

import math
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.audio import SR, SoundManager, _synth_gunshot
from floker.constants import (
    BUFF_DURATION_MS,
    BUFF_SPAWN_CHANCE,
    ENEMY_LIGHT_HP,
    FRIGATE_HP_MAX,
    FRIGATE_SHIELD_MAX,
    MAX_FALLING_BUFFS,
    SOLDIER_FIRE_INTERVAL_MS,
)
from floker.entities import Asteroid, Buff, FireRateBuff, Soldier
from floker.sprites import get_soldier_rifle_sprite, get_soldier_sprite
from floker.systems.build import PlayerBuild
from floker.systems.collisions import handle_bullet_hits
from floker.systems.spawner import spawn_buffs
from floker.systems.upgrades import get_upgrade_cost, reroll_upgrades, roll_upgrades


class BuffAndRepairBalanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_buffs_last_40_seconds_and_drop_less_often(self) -> None:
        self.assertEqual(BUFF_DURATION_MS, 40_000)
        self.assertGreater(BUFF_SPAWN_CHANCE, 600)
        buff = FireRateBuff()
        buff.add_stack(10_000)
        buff.update(10_000 + BUFF_DURATION_MS - 50)
        self.assertEqual(buff.stacks, 1)
        buff.update(10_000 + BUFF_DURATION_MS + 1)
        self.assertEqual(buff.stacks, 0)

        # Одновременно на экране падает не больше лимита, даже при принудительном выпадении
        falling = [Buff(100), Buff(300)][:MAX_FALLING_BUFFS]
        orig_randint = random.randint
        random.randint = lambda a, b: 1
        try:
            spawn_buffs(falling)
        finally:
            random.randint = orig_randint
        self.assertEqual(len(falling), min(2, MAX_FALLING_BUFFS))

    def test_repair_card_double_price_and_30_percent_heal(self) -> None:
        from floker.game import Game

        build = PlayerBuild()
        base_hp_cost = get_upgrade_cost("base_hp", build)
        repair_cost = get_upgrade_cost("repair", build)
        self.assertEqual(repair_cost, base_hp_cost * 2)

        # На полной базе карта не предлагается, на повреждённой — доступна
        self.assertTrue(all("repair" not in roll_upgrades(build, 3, random.Random(s), allow_repair=False) for s in range(60)))
        self.assertTrue(any("repair" in roll_upgrades(build, 3, random.Random(s), allow_repair=True) for s in range(60)))
        self.assertTrue(all("repair" not in reroll_upgrades(build, ["damage", "squad"], 3, random.Random(s), allow_repair=False) for s in range(30)))

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "save.json")
            try:
                g._start_game(1)
                g.credits = 1000
                # Полная база: попытка купить ремонт вручную не списывает деньги и не лечит
                g.shop.open(1, ["repair", "damage", "squad"])
                before_credits = g.credits
                g._buy_shop_item(0)
                self.assertEqual(g.credits, before_credits)
                self.assertIn("не нужен", g.shop_note.lower())

                # Магазин на полной базе вообще не выдаёт карту ремонта
                g._open_upgrade_shop(pygame.time.get_ticks())
                self.assertNotIn("repair", g.shop.choices)
                self.assertEqual(g.state, "upgrade")

                # Прямая проверка лечения 30% от 200 = 60 HP
                g.base.hp = 100
                g.credits = 500
                g.shop.open(2, ["repair", "squad", "damage"])
                g._buy_shop_item(0)
                self.assertEqual(g.base.hp, 160)
                self.assertEqual(g.credits, 500 - repair_cost)

                # Максимальное HP выросло до 250 (через Прочность базы) -> 30% = 75 HP, с потолком max_hp
                g.base.max_hp = 250
                g.base.hp = 160
                g.shop.open(3, ["repair", "squad", "damage"])
                g._buy_shop_item(0)
                self.assertEqual(g.base.hp, 235)
                g.base.hp = 230
                g.shop.open(4, ["repair", "squad", "damage"])
                g._buy_shop_item(0)
                self.assertEqual(g.base.hp, 250, "ремонт не лечит выше максимума")
            finally:
                g.audio.pause_music()


class SoldierWeaponAndSoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_gunshot_synth_has_early_crack_peak_and_no_blaster_sweep(self) -> None:
        samples = _synth_gunshot(0.11, seed=5)
        self.assertTrue(all(math.isfinite(v) for v in samples))
        peak_idx = max(range(len(samples)), key=lambda i: abs(samples[i]))
        self.assertLess(peak_idx, int(0.020 * SR), "у огнестрельного выстрела самый резкий пик — в первых миллисекундах")
        self.assertLess(abs(samples[-1]), 0.01, "хвост выстрела плавно затухает без щелчка")

        manager = SoundManager()
        self.assertTrue(manager.available)
        self.assertEqual(len(manager._gunshot_sounds), 5)
        manager.play_soldier_shoot()
        manager.set_sfx_volume(0.7)

    def test_soldier_rifle_aligned_and_strong_anti_asteroid_fire(self) -> None:
        self.assertLess(SOLDIER_FIRE_INTERVAL_MS, 330, "оперативная группа стреляет часто")
        self.assertGreater(ENEMY_LIGHT_HP, 80)
        self.assertEqual((FRIGATE_SHIELD_MAX, FRIGATE_HP_MAX), (390, 870))

        body = get_soldier_sprite(False)
        rifle = get_soldier_rifle_sprite()
        self.assertGreaterEqual(rifle.get_width(), 20)
        self.assertLessEqual(body.get_width(), 34, "у тела солдата нет выступающего вбок старого ствола")

        # Боец стреляет с точного среза дула рядом с плечом, а не из центра тела вертикально
        s = Soldier(0, 600)
        s.patrol_target_x = s.x
        s.next_patrol_at = 10**9
        deck_top = 650
        rock = Asteroid(s.x - 25, 50, 2.4)
        rock.rect.center = (int(s.x) + 30, 300)
        rock.y = float(rock.rect.y)
        shot = None
        now = 10_000
        for _ in range(40):
            now += 13
            shot = s.update(now, 1280, deck_top, [rock])
            if shot is not None:
                break
        self.assertIsNotNone(shot)
        cx, cy = s.x, s._center_y(deck_top)
        dist_from_body_center = math.hypot(shot.rect.centerx - cx, shot.rect.centery - cy)
        self.assertGreater(dist_from_body_center, 18, "снаряд вылетает из дула у плеча, а не из центра корпуса")
        _, _, mx, my = s._muzzle_geometry(cy)
        self.assertLess(math.hypot(shot.x - mx, shot.y - my), 2.0, "пуля совпадает с точкой дула винтовки в руках")

        # Чистая проверка сбития: отряд из 3 бойцов расстреливает поток падающих камней
        soldiers2 = [Soldier(i, 220 + i * 400, random.Random(i + 20)) for i in range(3)]
        rocks2 = []
        for k in range(9):
            sx = 220 + (k % 3) * 400
            a = Asteroid(sx - 25, 50, speed=1.3)  # медленный поток — всё в небе, чтобы считать чистые сбития
            a.rect.center = (sx + ((k % 3) - 1) * 18, 180 + (k // 3) * 120)
            a.y = float(a.rect.y)
            rocks2.append(a)
        start_rocks = len(rocks2)
        bullets2 = []
        t = 50_000
        for _ in range(450):
            t += round(1000 / 75)
            for sol in soldiers2:
                sol.patrol_target_x = sol.x
                sol.next_patrol_at = t + 50_000
                b = sol.update(t, 1280, deck_top, rocks2)
                if b is not None:
                    bullets2.append(b)
            for b in bullets2:
                b.update()
            handle_bullet_hits(bullets2, rocks2)
            bullets2 = [b for b in bullets2 if b.rect.centery > 0 and 0 <= b.rect.centerx <= 1280]
        destroyed = start_rocks - len(rocks2)
        self.assertGreaterEqual(destroyed, 5, f"отряд должен активно сбивать астероиды (сбито {destroyed}/{start_rocks})")

    def test_repair_icon_draws_cleanly(self) -> None:
        from floker.ui.icons import draw_item_icon
        surf = pygame.Surface((120, 120), pygame.SRCALPHA)
        draw_item_icon(surf, "repair", (60, 60), 64)
        self.assertIsNotNone(surf.get_bounding_rect(min_alpha=10))

    def test_wave7_asteroid_speed_surge_and_boss_tempo(self) -> None:
        from floker.constants import (
            BOSS_DRONE_HP,
            BOSS_DRONE_RESPAWN_MS,
            BOSS_MAX_HP,
            BOSS_TURRET_BULLET_SPEED,
            BOSS_TURRET_INTERVAL_MS,
        )
        from floker.entities import EnemyDreadnought
        from floker.systems.waves import WaveManager

        w = WaveManager()
        w.wave = 6
        slow6 = w.speed_multiplier
        w.wave = 7
        fast7 = w.speed_multiplier
        w.wave = 12
        fast12 = w.speed_multiplier
        self.assertLess(slow6, 1.5, "до 7-й волны скорость астероидов растёт плавно")
        self.assertGreaterEqual(fast7, slow6 * 2.0, "с 7-й волны астероиды летят в разы быстрее")
        self.assertGreater(fast12, fast7, "после 7-й скорость продолжает расти")

        self.assertGreaterEqual(BOSS_MAX_HP, 12000)
        self.assertGreaterEqual(BOSS_DRONE_HP, 1400, "у дронов линкора большой запас HP")
        self.assertLessEqual(BOSS_TURRET_INTERVAL_MS, 130, "турели линкора стреляют быстро")
        self.assertLessEqual(BOSS_DRONE_RESPAWN_MS, 3500, "новые дроны вылетают очень быстро")

        # Точность: лучи снарядов по неподвижной цели проходят близко к ней, очерёдность сохраняется
        from floker.entities import Player

        boss = EnemyDreadnought(640, 1280, 720)
        now = 50_000
        boss.start_combat(now)
        player = Player()
        player.rect.center = (640, 620)
        player.vx = player.vy = 0.0
        rays: list[tuple[float, float, float, float]] = []
        order = []
        for _ in range(300):  # 6 секунд модельного времени с шагом 20 мс
            now += 20
            shots = boss.update(now, player, 1280, 720)
            for b in shots:
                rays.append((b.x, b.y, b.vx, b.vy))
                order.append((boss.fire_index - 1) % 6)

        self.assertGreaterEqual(len(rays), 20, "турели стреляют плотно")
        self.assertEqual(order, [i % 6 for i in range(len(order))], "очерёдность 6 турелей сохраняется")

        px, py = player.rect.center
        close_hits = 0
        for x0, y0, vx, vy in rays:
            len_sq = max(1e-6, vx * vx + vy * vy)
            # Ближайшая точка траектории снаряда к центру игрока (в пределах дальности полёта)
            t_hit = max(0.0, min(120.0, ((px - x0) * vx + (py - y0) * vy) / len_sq))
            cx, cy = x0 + vx * t_hit, y0 + vy * t_hit
            if math.hypot(px - cx, py - cy) <= 26.0:
                close_hits += 1
        self.assertGreaterEqual(close_hits / len(rays), 0.85,
                                f"снаряды должны точно ложиться в цель ({close_hits}/{len(rays)})")


if __name__ == "__main__":
    unittest.main()
