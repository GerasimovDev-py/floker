"""Тесты PNG-текстур в `textures/` и спрайтовых анимаций, переведённых с кодовой отрисовки."""

import json
import math
import os
import random
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.constants import BASE_HEIGHT, FOUNDATION_HEIGHT
from floker.entities import (
    Asteroid,
    Base,
    BaseMissile,
    Buff,
    Bullet,
    EnemyFighter,
    EnemyFrigate,
    Player,
    Soldier,
    Turret,
)
from floker.sprites import get_enemy_light_sprite, get_ship_sprite
from floker.systems.effects import ParticleSystem
from floker.textures import (
    TEXTURES_DIR,
    blit_anim_frame,
    clear_texture_caches,
    get_animation,
    get_manifest,
    get_texture,
)

REQUIRED_STATIC_PNGS = (
    "ships/player.png",
    "ships/enemy_light.png",
    "ships/enemy_frigate.png",
    "ships/frigate_turret.png",
    "units/soldier_body.png",
    "units/soldier_rifle.png",
    "units/soldier_walk_sheet.png",
    "units/turret_recoil_sheet.png",
    "units/turret_mount_idle.png",
    "units/turret_mount_active.png",
    "projectiles/bolt_player.png",
    "projectiles/bolt_enemy.png",
    "projectiles/rocket_player.png",
    "projectiles/missile_frigate.png",
    "asteroids/asteroid_0.png",
    "asteroids/asteroid_7.png",
    "asteroids/asteroid_sheet.png",
    "buffs/buff_fire_rate.png",
    "base/body_tile.png",
    "base/foundation_tile.png",
    "base/handrail_tile.png",
    "icons/cannon.png",
    "icons/coin.png",
    "ui/cursor.png",
    "ui/lock.png",
    "planets/planet_0.png",
    "planets/planet_9.png",
)


class TextureAssetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))
        clear_texture_caches()

    def test_textures_folder_and_static_pngs_exist(self) -> None:
        self.assertTrue(TEXTURES_DIR.is_dir(), "отдельная папка textures должна существовать в корне")
        for rel in REQUIRED_STATIC_PNGS:
            path = TEXTURES_DIR / rel
            self.assertTrue(path.exists(), f"нет текстуры {rel}")
            surf = pygame.image.load(str(path))
            self.assertGreater(surf.get_width(), 0)
            self.assertGreater(surf.get_height(), 0)

    def test_animation_sheets_match_manifest_geometry(self) -> None:
        manifest = get_manifest()
        self.assertTrue(manifest.get("animations"))
        anims = manifest["animations"]
        expected_keys = {
            "player_thruster", "enemy_thruster", "frigate_thruster", "missile_thruster", "rocket_thruster",
            "muzzle_turret", "muzzle_soldier", "muzzle_enemy", "enemy_charge",
            "explosion_fire", "explosion_asteroid", "explosion_purple",
            "shockwave_fire", "shockwave_purple", "hit_spark",
            "shield_spin", "shield_hit", "shield_break", "player_shield",
            "buff_pulse", "damage_fire", "smoke_puff", "missile_marker", "missile_brackets",
            "turret_recoil", "soldier_walk",
        }
        self.assertTrue(expected_keys.issubset(anims.keys()), "не все кодовые анимации переведены в спрайт-листы")

        for name in expected_keys:
            info = anims[name]
            loaded = get_animation(name)
            self.assertIsNotNone(loaded, name)
            self.assertEqual(loaded["frame_width"], info["frame_width"])
            self.assertEqual(len(loaded["frames"]), info["frame_count"])
            sheet = pygame.image.load(str(TEXTURES_DIR / info["path"]))
            self.assertEqual(
                sheet.get_width(),
                info["frame_width"] * info["frame_count"],
                f"{name}: ширина спрайт-листа должна делиться на размер кадра",
            )
            self.assertGreaterEqual(sheet.get_height(), info["frame_height"])

    def test_loader_and_pivot_blit(self) -> None:
        self.assertEqual(get_ship_sprite().get_size(), (80, 80))
        self.assertEqual(get_enemy_light_sprite().get_size(), (64, 96))
        self.assertIsNotNone(get_texture("projectiles/bolt_player.png", alpha=False))

        target = pygame.Surface((200, 200), pygame.SRCALPHA)
        target.fill((0, 0, 0, 0))
        # Неповоротный кадр: pivot кадра player_thruster должен попасть ровно в точку pos
        anim = get_animation("player_thruster")
        px, py = anim["pivot"]
        pos = (100, 80)
        self.assertTrue(blit_anim_frame(target, "player_thruster", 0, pos, use_pivot=True))
        # Под точкой сопла ниже должно быть пламя (непрозрачные пиксели), а выше кадра — пусто
        below = target.get_at((pos[0], pos[1] + 18))
        self.assertGreater(below.a, 100)
        above = target.get_at((pos[0], pos[1] - 20))
        self.assertEqual(above.a, 0)

    def test_planet_textures_have_soft_atmosphere_edges(self) -> None:
        sp = pygame.image.load(str(TEXTURES_DIR / "planets/planet_0.png")).convert_alpha()
        size = sp.get_width()
        self.assertEqual(sp.get_size(), (172, 172))
        cx = size // 2
        # Центр сферы непрозрачен, самый внешний край холста почти полностью растворяется
        self.assertGreater(sp.get_at((cx, cx)).a, 240)
        self.assertLess(sp.get_at((cx, 0)).a, 15)
        # За пределами сферы (радиус 72 при холсте 172) видно мягкое свечение атмосферы, затухающее наружу
        r_surface, r_glow_near, r_glow_far = 72, 79, 83
        a_surface = sp.get_at((cx, cx - r_surface)).a
        a_near = sp.get_at((cx, cx - r_glow_near)).a
        a_far = sp.get_at((cx, cx - r_glow_far)).a
        self.assertGreater(a_near, 15, "у планеты должна быть видна мягкая атмосфера вне диска")
        self.assertGreater(a_surface, a_near)
        self.assertGreater(a_near, a_far)
        # Нигде по радиальному профилю нет жёсткого скачка альфы (резкая «острая» кромка 0->255 отсутствует)
        alphas = [sp.get_at((cx, y)).a for y in range(0, cx)]
        max_step = max(abs(alphas[i] - alphas[i - 1]) for i in range(1, len(alphas)))
        self.assertLess(max_step, 125, "края планеты должны быть мягкими, без пиксельных ступенек")

    def test_entities_render_with_textures_and_fallback(self) -> None:
        for ignore in ("0", "1"):
            os.environ["FLOKER_IGNORE_TEXTURES"] = ignore
            clear_texture_caches()
            try:
                surf = pygame.Surface((1280, 720))
                surf.fill((8, 10, 20))
                base = Base()
                base.sync_screen(1280, 720)
                base.draw(surf)
                base.draw_front_handrail(surf)

                p = Player()
                p.invuln_until = pygame.time.get_ticks() + 500
                p.draw(surf, 1000)

                t = Turret(0)
                t.recoil = 0.5
                t.flash_until = 2000
                t.beam_until = 2000
                t.beam_end = (300, 300)
                t.target_pos = (300, 300)
                t.locked = True
                t.draw(surf, 200, base.deck_top, 1000)

                s = Soldier(0, 300, random.Random(1))
                s.patrol_target_x = s.x + 100
                s.flash_until = 2000
                s.draw(surf, base.deck_top, 1000)

                e = EnemyFighter(500, rng=random.Random(2))
                e.charging = True
                e.charge_ratio = 0.8
                e.muzzle_flash_until = 2000
                e.draw(surf, 1000)

                f = EnemyFrigate(800, rng=random.Random(3))
                f.shield_hit_until = 1000 + 120
                f.turret_flash_until = [1000 + 30, 0]
                f.draw(surf, 1000)
                f.shield = 0
                f.hp = f.max_hp * 0.4
                f.missile_phase = True
                f.shield_break_until = 1000 + 300
                f.hull_hit_until = 1000 + 120
                f.draw(surf, 1000)

                m = BaseMissile(400, 200, 500, 650, 0)
                m.smoke = [(400, 210), (400, 220)]
                m.draw(surf, 1000)

                r = Bullet(450, 200, (0, -1), is_rocket=True)
                r.draw(surf)
                Asteroid(600, 50).draw(surf)
                Buff(300).draw(surf)

                fx = ParticleSystem()
                fx.add_ship_explosion(500, 300, big=True)
                fx.add_asteroid_explosion(700, 300, 50)
                fx.add_splash_explosion(600, 400, 145)
                fx.add_hit_spark(550, 250)
                fx.update_and_draw(surf)
                if ignore == "0":
                    self.assertGreater(len(fx.animations), 0)
                fx.clear()
                self.assertEqual(fx.animations, [])
            finally:
                os.environ.pop("FLOKER_IGNORE_TEXTURES", None)
                clear_texture_caches()


class SoldierWalkAndBulletSpawnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))
        clear_texture_caches()

    def test_skeletal_walk_frames_and_hand_tracking(self) -> None:
        walk = get_animation("soldier_walk")
        left = get_animation("soldier_walk_left")
        self.assertIsNotNone(walk)
        self.assertIsNotNone(left)
        self.assertGreaterEqual(len(walk["frames"]), 8)
        self.assertGreater(walk["stride_px"], 5.0)
        # В кадрах шага действительно переставляются ноги (кадры заметно различаются)
        f0 = pygame.image.tobytes(walk["frames"][0], "RGBA")
        f2 = pygame.image.tobytes(walk["frames"][2], "RGBA")
        self.assertNotEqual(f0, f2)
        # Хват винтовки справа у правого бойца и слева у отражённого
        self.assertTrue(all(v > 0 for v in walk["hand_dx"]))
        self.assertTrue(all(v < 0 for v in left["hand_dx"]))

        # Фаза шага зависит от пройденной дистанции
        s = Soldier(0, 100.0, rng=random.Random(5))
        s.patrol_target_x = 600.0
        s.next_patrol_at = 10**9
        s.walk_phase = 0.0
        now = 1000
        for _ in range(20):
            now += 50
            s.update(now, 1920, 1000, [])
        self.assertNotEqual(s.walk_phase, 0.0)
        surf = pygame.Surface((800, 600))
        for phase in [i / 8 for i in range(8)]:
            s.walk_phase = phase
            s.draw(surf, 560, now)
            s.facing_left = not s.facing_left
            s.draw(surf, 560, now)

    def test_player_bullets_spawn_at_nose_and_draw_under_hull(self) -> None:
        from floker.game import Game, PLAYING

        g = Game()
        g.state = PLAYING
        g.player.invuln_until = 0
        g.player.rect.center = (640, 420)
        g.player.angle = -math.pi / 2
        g.player.vx = g.player.vy = 0.0
        g.last_shot = -100_000

        g._fire_weapon(500_000, (640, 50))
        self.assertGreater(len(g.bullets), 0)
        b = g.bullets[0]
        # Снаряд стартует ближе к носу (примерно на 24 px выше центра), а не в центре корпуса
        self.assertLess(b.rect.centery, g.player.rect.centery - 15)
        self.assertAlmostEqual(b.rect.centerx, g.player.rect.centerx, delta=3)

        # Пули рисуются ПОД корпусом: снаряд под бронёй почти не виден, а поверх корпуса сильно перекрывает её
        cx, cy = g.player.rect.center
        s_solo = pygame.Surface((800, 800))
        s_under = pygame.Surface((800, 800))
        s_over = pygame.Surface((800, 800))
        for s in (s_solo, s_under, s_over):
            s.fill((10, 14, 24))
        fixed_now = 123_456
        sample = (cx, cy)

        g.player.draw(s_solo, fixed_now)
        b = Bullet(cx, cy, (0.0, -1.0))
        b.draw(s_under)
        g.player.draw(s_under, fixed_now)

        g.player.draw(s_over, fixed_now)
        b2 = Bullet(cx, cy, (0.0, -1.0))
        b2.draw(s_over)

        def diff(col_a, col_b) -> int:
            return abs(col_a.r - col_b.r) + abs(col_a.g - col_b.g) + abs(col_a.b - col_b.b)

        solo_col = s_solo.get_at(sample)
        under_diff = diff(solo_col, s_under.get_at(sample))
        over_diff = diff(solo_col, s_over.get_at(sample))
        self.assertLess(under_diff, 15)
        self.assertGreater(over_diff, 40)


if __name__ == "__main__":
    unittest.main()
