"""Тесты фрегата, ракет по базе, инерции игрока, турелей, фундамента и «Оперативной группы»."""

import math
import os
import random
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.constants import (
    BASE_HP_UPGRADE_AMOUNT,
    BASE_MAX_HP,
    BULLET_HEIGHT,
    BULLET_WIDTH,
    FOUNDATION_HEIGHT,
    FRIGATE_HP_MAX,
    FRIGATE_MISSILE_DAMAGE,
    FRIGATE_SHIELD_MAX,
    FRIGATE_TURRET_DAMAGE,
    MAX_SQUAD_SOLDIERS,
    TURRET_DAMAGE,
    UPGRADE_PRICES,
    TURRET_SHIP_DAMAGE,
)
from floker.entities import Asteroid, Base, BaseMissile, Bullet, EnemyFighter, EnemyFrigate, Player, Soldier, Turret
from floker.sprites import get_bolt_sprite, get_enemy_frigate_sprite, get_soldier_sprite
from floker.systems.build import PlayerBuild
from floker.systems.collisions import handle_bullet_hits, handle_bullets_vs_missiles
from floker.systems.upgrades import get_upgrade_cost, is_upgrade_available, roll_upgrades
from floker.systems.waves import WaveManager


class FrigateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1920, 1080))

    def _combat_frigate(self, x: float = 800.0, y: float = 360.0, seed: int = 4) -> EnemyFrigate:
        f = EnemyFrigate(x, wave=10, difficulty="normal", anchor_rx=x / 1920.0, rng=random.Random(seed))
        f.state = "combat"
        f.x, f.y = x, y
        f.angle = math.pi / 2
        f.turret_next_shot = [10_700, 10_800]
        return f

    def test_frigate_sprite_model_clean(self) -> None:
        sp = get_enemy_frigate_sprite()
        self.assertEqual(sp.get_size(), (128, 136))
        self.assertEqual(sp.get_at((0, 0)).a, 0)
        self.assertGreater(sp.get_at((64, 50)).a, 200)

    def test_shield_and_hull_values_and_visual_hit_feedback(self) -> None:
        f = self._combat_frigate()
        self.assertEqual(f.shield, float(FRIGATE_SHIELD_MAX))
        self.assertEqual(f.max_shield, 390)
        self.assertEqual(f.hp, float(FRIGATE_HP_MAX))
        self.assertEqual(f.max_hp, 870)

        now = 10_000
        f.take_damage(30, now, (f.x - 55, f.y + 60))
        self.assertEqual(f.shield, float(FRIGATE_SHIELD_MAX - 30))
        self.assertEqual(f.hp, float(FRIGATE_HP_MAX))
        self.assertGreater(f.shield_hit_until, now)
        self.assertEqual(f.shield_hit_pos, (f.x - 55.0, f.y + 60.0))

        # Сравниваем кадры до и во время вспышки щита — появляются яркие циановые пиксели дуги попадания
        f_clean = self._combat_frigate()
        s1 = pygame.Surface((1920, 1080), pygame.SRCALPHA)
        s2 = pygame.Surface((1920, 1080), pygame.SRCALPHA)
        f_clean.draw(s1, now)
        f.draw(s2, now + 20)
        bright_new = 0
        for y in range(int(f.y - 100), int(f.y + 100), 2):
            for x in range(int(f.x - 100), int(f.x + 100), 2):
                c2, c1 = s2.get_at((x, y)), s1.get_at((x, y))
                if c2.a > c1.a + 40 or (c2.g - c1.g > 30 and c2.b > 150):
                    bright_new += 1
        self.assertGreater(bright_new, 8, "при попадании по щиту на оболочке должна вспыхивать дуга/волны")

        # Пробиваем щит с переливом ровно 10 урона в корпус
        rem_shield = f.shield
        f.take_damage(rem_shield + 10, now + 100, (f.x, f.y - 60))
        self.assertEqual(f.shield, 0.0)
        self.assertEqual(f.hp, float(FRIGATE_HP_MAX - 10))
        self.assertGreater(f.shield_break_until, now)
        f.take_damage(15, now + 300, (f.x + 20, f.y))
        self.assertEqual(f.hp, float(FRIGATE_HP_MAX - 25))
        self.assertGreater(f.hull_hit_until, now + 300)

        # Пока щит есть, снаряд останавливается на его внешнем контуре, после снятия — попадает в корпус
        f2 = self._combat_frigate()
        edge_rect = pygame.Rect(0, 0, 8, 8)
        edge_rect.center = (round(f2.x - f2.SHIELD_RX + 3), round(f2.y))
        self.assertTrue(f2.collides_rect(edge_rect))
        f2.shield = 0.0
        self.assertFalse(f2.collides_rect(edge_rect))

    def test_frigate_turrets_fire_fast_with_lead_and_low_damage(self) -> None:
        f = self._combat_frigate(800, 360)
        player = Player()
        # Игрок строго ниже корпуса и быстро летит вправо -> упреждение смещает стволы вбок от вертикали
        player.rect.center = (800, 960)
        player.vx = 480.0
        player.vy = 0.0

        now = 10_000
        all_shots = []
        for _ in range(150):  # 2.4 секунды
            now += 16
            shots = f.update(now, player, 1920, 1080, [], [f])
            all_shots.extend(shots)
        self.assertGreater(f.shots_fired, 10, "две турели фрегата должны стрелять очень быстро")
        self.assertTrue(all(s.damage == FRIGATE_TURRET_DAMAGE for s in all_shots))
        self.assertLess(FRIGATE_TURRET_DAMAGE, 12)

        # Проверяем угол одного из стволов после наведения: упреждение заметно отклоняет дуло вправо от прямой на игрока
        mx0, my0 = f._mount_world(0)
        direct_ang = math.atan2(player.rect.centery - my0, player.rect.centerx - mx0)
        self.assertNotEqual(f.turret_angles[0], direct_ang)
        # Скорость игрока вправо -> дуло довёрнуто вправо (угол вниз-вправо меньше pi/2 в координатах экрана)
        self.assertLess(f.turret_angles[0], direct_ang - 0.03)
        self.assertGreater(f.turret_angles[0], direct_ang - 0.9)

    def test_shield_loss_triggers_missiles_and_base_hit_50(self) -> None:
        f = self._combat_frigate(900, 400)
        now = 10_000
        # Пока щит цел (даже при потере половины прочности ниже щита нет — пока щит не снят) ракет нет
        f.take_damage(f.shield - 25, now)
        self.assertGreater(f.shield, 0)
        self.assertFalse(f.missile_phase)
        # Снимаем остаток щита -> ракетная фаза включается сразу, корпус при этом ещё почти цел
        f.take_damage(25, now + 10)
        self.assertEqual(f.shield, 0.0)
        self.assertGreater(f.hp, f.max_hp * 0.9)
        self.assertTrue(f.missile_phase)
        self.assertGreaterEqual(f.missiles_launched, 2)
        missiles = f.drain_missiles()
        self.assertGreaterEqual(len(missiles), 2)
        # И продолжает периодически пускать следующие залпы, пока жив
        f._last_update_ms = now
        player = Player()
        player.rect.center = (900, 980)
        for step in range(450):
            now += 16
            f.update(now, player, 1920, 1080, [], [f], missiles_out=missiles)
        self.assertGreater(f.missiles_launched, 2)
        m = missiles[0]
        self.assertEqual(m.damage_to_base, FRIGATE_MISSILE_DAMAGE)
        self.assertEqual(FRIGATE_MISSILE_DAMAGE, 50)

        # Интеграция с базой: долетевшая ракета сносит ровно 50 HP у 200 HP базы
        with tempfile.TemporaryDirectory() as tmp:
            from floker.game import Game
            g = Game(save_path=Path(tmp) / "save.json")
            try:
                g._start_game(1)
                self.assertEqual(g.base.max_hp, 200)
                m2 = BaseMissile(900, 400, 900, g.base.deck_top, now, flight_ms=500)
                g.missiles.append(m2)
                hit = g._update_missiles(now + m2.flight_ms + 50)
                self.assertTrue(hit)
                self.assertEqual(g.base.hp, 150)
                self.assertEqual(g.missiles, [])
            finally:
                g.audio.pause_music()

    def test_wave7_frigate_quota_and_missiles_block_wave_end(self) -> None:
        self.assertEqual(WaveManager.frigate_quota(1, 6), 0)
        self.assertEqual(WaveManager.frigate_quota(1, 7), 1)
        self.assertEqual(WaveManager.frigate_quota(1, 8), 1)
        self.assertEqual(WaveManager.frigate_quota(1, 9), 2)
        self.assertEqual(WaveManager.frigate_quota(1, 15), 5)
        self.assertEqual(WaveManager.frigate_quota(2, 7), 0, "на планете 2 нет фрегатов уровня 1")

        w = WaveManager(level=1)
        w.wave = 7
        w._start_wave(0)
        self.assertEqual(w.frigate_total, 1)
        w.spawned = w.total
        # Без ускорения следующее звено ждёт расписания, с флагом hurry (чистое небо) влетает сразу
        self.assertEqual(w.enemy_group_to_spawn(10, 0, hurry=False), 0)
        self.assertGreater(w.enemy_group_to_spawn(10, 0, hurry=True), 0)
        w.enemies_spawned = w.enemy_total
        w.frigates_spawned = w.frigate_total
        # Все корабли и камни уничтожены, но в небе ещё летит ракета — волна НЕ завершается
        self.assertFalse(w.update(30_000, [], 2.0, 900, active_enemies=0, active_missiles=1))
        self.assertTrue(w.update(30_001, [], 2.0, 900, active_enemies=0, active_missiles=0))

    def test_player_bullets_can_intercept_missiles(self) -> None:
        m = BaseMissile(500, 300, 500, 900, 1000, flight_ms=4000)
        bullets = [Bullet(500, 300, (0, -1), damage=20)]
        bullets[0].rect.center = (round(m.x), round(m.y))
        splashes, impacts = handle_bullets_vs_missiles(bullets, [m])
        self.assertEqual(bullets, [])
        self.assertEqual(m.hp, 15)
        self.assertEqual(impacts, [(round(m.x), round(m.y))])


class TurretNewLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_turrets_always_shoot_asteroids_first_without_missing(self) -> None:
        origin = (400, 900)
        rock = Asteroid(375, 50, 2.0)
        rock.rect.center = (400, 700)  # астероид в зоне — турель берётся за него, даже если рядом корабль
        fighter = EnemyFighter(650, wave=4, rng=random.Random(2))
        fighter.rect.center = (620, 560)
        fighter.x, fighter.y = 620.0, 560.0

        t = Turret(0, rng=random.Random(5))
        now = 50_000
        for _ in range(120):
            now += 20
            t.update(now, origin, [rock], [fighter])
            if rock.hp <= 0:
                break
        self.assertFalse(t.target_is_ship, "при астероидах в зоне турель бьёт астероиды")
        self.assertLess(rock.hp, 20)
        self.assertEqual(rock.hp, 20 - 25 * (t.shots_hit), "по камням каждое попадание проходит без промахов")
        self.assertEqual(t.shots_missed, 0)
        self.assertEqual(fighter.hp, fighter.max_hp, "пока не расстреляны астероиды, турель их не бросает ради корабля")

        # Когда камней в зоне нет — турель открывает огонь по кораблю
        for _ in range(30):
            now += 20
            t.update(now, origin, [], [fighter])
        self.assertTrue(t.target_is_ship)

    def test_turrets_hit_enemy_ships_with_50_percent_chance(self) -> None:
        origin = (640, 980)
        ship = EnemyFrigate(640, wave=10, rng=random.Random(3))
        ship.state = "combat"
        ship.x, ship.y = 640.0, 560.0
        ship.rect.center = (640, 560)
        ship.shield = ship.max_shield = 1_000_000.0  # щит не пробивается, чтобы считать урон напрямую
        t = Turret(0, rng=random.Random(12345))

        now = 100_000
        for _ in range(60):
            now += 30
            t.update(now, origin, [], [ship])
        shots0, hits0, miss0 = t.shots_fired, t.shots_hit, t.shots_missed
        pool0 = ship.shield + ship.hp

        guard = 0
        while t.shots_fired - shots0 < 600 and guard < 20000:
            guard += 1
            t.last_shot = now - t.interval
            t.update(now, origin, [], [ship])
            now += 20
        self.assertEqual(t.shots_fired - shots0, 600)
        hit_ratio = (t.shots_hit - hits0) / 600.0
        self.assertAlmostEqual(hit_ratio, 0.50, delta=0.05)
        self.assertEqual(t.shots_missed - miss0, 600 - (t.shots_hit - hits0))
        pool1 = ship.shield + ship.hp
        self.assertEqual(pool0 - pool1, (t.shots_hit - hits0) * TURRET_SHIP_DAMAGE)


class PlayerBaseSquadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_player_inertia_acceleration_and_coasting(self) -> None:
        p = Player()
        # Стартуем у левого края, чтобы тяжёлому кораблю хватило ~1000 px разгона и длинного скольжения без упора в стену
        p.rect.center = (140, 360)
        p.vx = p.vy = 0.0
        p._fx, p._fy = float(p.rect.x), float(p.rect.y)
        p._last_rect_pos = (p.rect.x, p.rect.y)
        keys = defaultdict(bool)
        keys[pygame.K_d] = True

        dt = 1.0 / 75.0
        p.move(keys, dt_s=dt)
        first_vx = p.vx
        top_vx = p.speed * 75.0
        self.assertGreater(first_vx, 0.0)
        self.assertLess(first_vx, top_vx * 0.12, "первый кадр разгона очень плавный и тяжёлый, без рывка")
        for _ in range(40):
            p.move(keys, dt_s=dt)
        self.assertGreater(p.vx, top_vx * 0.6, "к 40-му кадру тяжёлый корабль набрал больше половины скорости")
        self.assertLess(p.vx, top_vx * 0.85, "но всё ещё разгоняется инерционно, а не мгновенно")
        for _ in range(80):
            p.move(keys, dt_s=dt)
        self.assertGreater(p.vx, top_vx * 0.92)

        # Отпускаем клавишу — длинное тяжёлое космическое скольжение (как у массивного корабля)
        free_keys = defaultdict(bool)
        x_before_release = p.rect.x
        vx_before_release = p.vx
        p.move(free_keys, dt_s=dt)
        self.assertGreater(p.vx, vx_before_release * 0.95, "после отпускания скорость почти не теряется")
        for _ in range(85):
            p.move(free_keys, dt_s=dt)
        self.assertGreater(abs(p.vx), top_vx * 0.12, "даже спустя >1 с скольжения корабль сохраняет ощутимую скорость")
        self.assertLess(abs(p.vx), top_vx * 0.35)
        self.assertGreater(p.rect.x, x_before_release + 200, "тяжёлый корабль проезжает большой инерционный путь")
        # При длительном отпускании сопротивление всё же постепенно гасит скорость
        for _ in range(330):
            p.move(free_keys, dt_s=dt)
        self.assertLess(abs(p.vx), 1.0)

    def test_player_bullets_real_scale_and_base_200_hp(self) -> None:
        b = Bullet(100, 100, (0, -1))
        self.assertEqual((b.rect.width, b.rect.height), (BULLET_WIDTH, BULLET_HEIGHT))
        self.assertLess(b.rect.width, Player().rect.width / 3)
        bolt = get_bolt_sprite(-90)  # снаряд, летящий строго вверх
        self.assertLessEqual(bolt.get_width(), 20)
        self.assertLessEqual(bolt.get_height(), 32)

        base = Base()
        self.assertEqual(base.max_hp, 200)
        self.assertEqual(base.hp, 200)
        self.assertEqual(base.deck_top, base.rect.top - FOUNDATION_HEIGHT)

    def test_squad_upgrade_adds_patrolling_soldiers_on_foundation(self) -> None:
        from floker.game import Game

        build = PlayerBuild()
        self.assertEqual(build.levels.get("squad"), 0)
        self.assertEqual(get_upgrade_cost("squad", build), UPGRADE_PRICES["squad"][0])
        self.assertTrue(is_upgrade_available("squad", build))
        build.levels["squad"] = MAX_SQUAD_SOLDIERS
        self.assertFalse(is_upgrade_available("squad", build))

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "save.json")
            try:
                g._start_game(1)
                self.assertEqual(g.soldiers, [])
                # Фундамент с поручнями уже есть и без солдат, на нём могут стоять турели
                self.assertIsNotNone(g.base._foundation)
                self.assertLess(g.base.deck_top, g.base.rect.top)

                g.credits = 500
                for i in range(4):
                    g.shop.open(g.waves.wave, ["squad", "damage", "fire_rate"])
                    g._buy_shop_item(0)
                    self.assertEqual(len(g.soldiers), i + 1)
                self.assertEqual(g.build.levels["squad"], 4)
                self.assertEqual(len(g.soldiers), 4)

                sw, sh = g.screen.get_size()
                deck_top = g.base.deck_top
                # Солдаты реально обходят широкие участки базы и стреляют по астероидам
                min_x = min(s.x for s in g.soldiers)
                max_x = max(s.x for s in g.soldiers)
                now = 50_000
                asteroids = []
                for ax in (150, 400, 640, 900, 1150):
                    a = Asteroid(ax - 25, 50, 1.0)
                    a.rect.center = (ax, 520)
                    a.y = float(a.rect.y)
                    asteroids.append(a)

                soldier_bullets = []
                for _ in range(1500):  # 30 секунд патрулирования
                    now += 20
                    for s in g.soldiers:
                        b = s.update(now, sw, deck_top, asteroids)
                        if b is not None:
                            soldier_bullets.append(b)
                    min_x = min(min_x, *(s.x for s in g.soldiers))
                    max_x = max(max_x, *(s.x for s in g.soldiers))
                self.assertGreater(max_x - min_x, sw * 0.45, "солдаты патрулируют всю площадь базы, а не стоят столбом")
                self.assertTrue(soldier_bullets)
                self.assertTrue(all(b.damage == 16 for b in soldier_bullets))

                # Пули солдат попадают в астероиды и работают через стандартную систему попаданий
                s0 = g.soldiers[0]
                s0.x = 400.0
                test_rock = Asteroid(375, 50, 1.0)
                test_rock.rect.center = (400, deck_top - 160)
                test_rock.y = float(test_rock.rect.y)
                s0.last_shot = now - 10_000
                bullet = s0.update(now, sw, deck_top, [test_rock])
                self.assertIsNotNone(bullet)
                # Доводим настоящую пулю солдата до камня штатным циклом снарядов и столкновений
                initial_rock_hp = test_rock.hp
                bullets_live = [bullet]
                rocks_live = [test_rock]
                for _ in range(60):
                    for b in bullets_live:
                        b.update()
                    handle_bullet_hits(bullets_live, rocks_live)
                    if test_rock.hp < initial_rock_hp:
                        break
                self.assertLess(test_rock.hp, initial_rock_hp)

                # Полная отрисовка базы с фундаментом, турелями, солдатами и иконкой улучшения
                g.turrets.append(Turret(0))
                g._draw()
            finally:
                g.audio.pause_music()

    def test_shop_card_body_zones_never_overlap_at_any_resolution(self) -> None:
        from floker.systems.upgrades import UPGRADE_INFO
        from floker.ui.shop import UpgradeShopUI, _wrap_text

        shop = UpgradeShopUI()
        for w, h in ((800, 600), (1280, 720), (1920, 1080)):
            cards, reroll_r, *_ = shop._layout(w, h)
            self.assertLess(cards[0].bottom, reroll_r.top)
            for rect in cards:
                for key in UPGRADE_INFO:
                    title_size = 20 if rect.width >= 270 else 18
                    title_lines = _wrap_text(UPGRADE_INFO[key][0], rect.width - 30, title_size, bold=True)[:2]
                    desc_size = 16 if rect.width >= 270 else 15
                    lines, desc_y, step, level_y, preview_top = shop._card_body_layout(
                        rect, key, title_lines, title_size, desc_size
                    )
                    last_bottom = desc_y + (len(lines) - 1) * step + desc_size
                    self.assertLessEqual(last_bottom, preview_top - 2, f"{key} desc overlaps preview at {w}x{h}")
                    self.assertLessEqual(preview_top + 28, level_y)
                    self.assertLessEqual(level_y + 19, rect.bottom - 46)

    def test_squad_icon_and_soldier_sprite_exist(self) -> None:
        from floker.ui.icons import draw_item_icon
        surf = pygame.Surface((200, 200), pygame.SRCALPHA)
        draw_item_icon(surf, "squad", (100, 100), 64)
        self.assertIsNotNone(surf.get_bounding_rect(min_alpha=10))
        s_img = get_soldier_sprite(False)
        self.assertEqual(s_img.get_height(), 49)
        self.assertGreater(s_img.get_width(), 20)
        self.assertEqual(s_img.get_at((0, 0)).a, 0)


if __name__ == "__main__":
    unittest.main()
