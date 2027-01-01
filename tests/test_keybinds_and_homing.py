"""Тесты назначения клавиш (экран, сохранение, применение в бою и магазине) и новой атаки линкора:
метка прицела на игроке, звук наведения ракет, рой самонаводящихся ракет и их сбитие пулями."""

import math
import os
import random
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from floker.constants import (
    BOSS_HOMING_MISSILE_COUNT,
    BOSS_HOMING_MISSILE_DAMAGE,
    BOSS_HOMING_MISSILE_HP,
    BOSS_MISSILE_LOCK_MS,
)
from floker.entities import Bullet, EnemyDreadnought, Player
from floker.entities.missile import HomingMissile, draw_missile_lock_marker
from floker.systems.bank import BankStorage
from floker.systems.keybinds import ACTION_ORDER, DEFAULT_KEYBINDS, KeyBindings, clean_keybinds, key_label


class KeyBindingsCoreTests(unittest.TestCase):
    def test_defaults_bind_and_group_isolated_conflicts(self) -> None:
        kb = KeyBindings()
        self.assertIn(pygame.K_w, kb.keys_for("move_up"))
        self.assertIn(pygame.K_UP, kb.keys_for("move_up"))
        self.assertIn(-1, kb.keys_for("shoot"))
        self.assertIn(pygame.K_SPACE, kb.keys_for("shoot"))

        # Переназначение вверх на I — старый W больше не двигает вверх
        kb.bind("move_up", pygame.K_i)
        self.assertEqual(kb.keys_for("move_up"), [pygame.K_i])
        fake_keys = defaultdict(bool, {pygame.K_w: True})
        self.assertFalse(kb.is_pressed("move_up", fake_keys))
        fake_keys[pygame.K_i] = True
        self.assertTrue(kb.is_pressed("move_up", fake_keys))

        # Конфликт внутри группы магазина: вешаем реролл на B (банк) — клавиши меняются местами
        kb.bind("reroll", pygame.K_b)
        self.assertEqual(kb.keys_for("reroll"), [pygame.K_b])
        self.assertEqual(kb.keys_for("bank"), [pygame.K_r])

        # S есть и в движении вниз (бой), и в сохранении карт (магазин) — группы не конфликтуют
        kb.bind("buy_1", pygame.K_s)
        self.assertIn(pygame.K_s, kb.keys_for("move_down"), "S в магазине не должен ломать движение вниз")

    def test_mouse_buttons_and_code_validation(self) -> None:
        kb = KeyBindings()
        kb.bind("shoot", -3)  # ПКМ
        self.assertTrue(kb.is_pressed("shoot", {}, mouse_pressed=(False, False, True)))
        self.assertFalse(kb.is_pressed("shoot", {}, mouse_pressed=(True, False, False)))
        self.assertTrue(kb.matches_event("shoot", pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3)))
        self.assertFalse(kb.matches_event("shoot", pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)))

        cleaned = clean_keybinds({
            "dash": [pygame.K_LSHIFT, pygame.K_UP, "bad", -99, True],
            "shoot": "oops",
            "unknown_action": [pygame.K_q],
        })
        self.assertEqual(cleaned["dash"], [pygame.K_LSHIFT, pygame.K_UP])
        self.assertEqual(cleaned["shoot"], DEFAULT_KEYBINDS["shoot"])
        self.assertNotIn("unknown_action", cleaned)

        # Сохранённые LShift и стрелки должны пережить очистку (SDL2 коды > 10^9)
        kb2 = KeyBindings(cleaned)
        self.assertEqual(kb2.keys_for("dash"), [pygame.K_LSHIFT, pygame.K_UP])

        self.assertEqual(key_label(-1), "ЛКМ")
        self.assertEqual(key_label(pygame.K_SPACE), "Пробел")
        self.assertEqual(key_label(pygame.K_w), "W")


class KeyBindingsPersistenceAndGameplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_storage_roundtrip_and_gameplay_rebinds(self) -> None:
        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "save.json"
            kb = KeyBindings()
            kb.bind("move_left", pygame.K_u)
            kb.bind("pause", pygame.K_p)
            kb.bind("dash", pygame.K_q)
            kb.bind("shoot", pygame.K_j)
            kb.bind("reroll", pygame.K_f)

            storage = BankStorage(save_path)
            storage.save_keybinds(kb.as_dict())
            fresh = BankStorage(save_path)
            self.assertEqual(fresh.get_keybinds()["dash"], [pygame.K_q])

            g = Game(save_path=save_path)
            try:
                # Game при старте подхватил сохранённые назначения
                self.assertEqual(g.keybinds.keys_for("pause"), [pygame.K_p])
                g._start_game(1)
                pygame.event.clear()

                # Движение: U вместо A
                keys = defaultdict(bool, {pygame.K_u: True})
                g.player.vx = 0.0
                g.player._fx = float(g.player.rect.x)
                start_x = g.player.rect.x
                now_ms = 1000.0
                for _ in range(30):
                    now_ms += 20
                    g.player.move(keys, dt_s=0.02, now_ms=now_ms, keybinds=g.keybinds)
                self.assertLess(g.player.rect.x, start_x, "корабль должен лететь влево по переназначенной клавише U")
                g.player.vx = 0.0
                only_a = defaultdict(bool, {pygame.K_a: True})
                gx0 = g.player.rect.x
                g.player._fx = float(gx0)
                g.player.rect.x = gx0
                for _ in range(15):
                    now_ms += 20
                    g.player.move(only_a, dt_s=0.02, now_ms=now_ms, keybinds=g.keybinds)
                self.assertEqual(g.player.rect.x, gx0, "старая клавиша A больше не должна двигать корабль влево")

                # Пауза: P работает, старый Esc больше не ставит на паузу
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
                g._handle_events()
                self.assertEqual(g.state, "playing")
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
                g._handle_events()
                self.assertEqual(g.state, "paused")
                g._resume_game()
                self.assertEqual(g.state, "playing")

                # Рывок: Q работает, старый Shift не запускает рывок
                now = pygame.time.get_ticks()
                g.player.dash_cooldown_until = 0
                with mock.patch("pygame.time.get_ticks", return_value=now):
                    pygame.event.clear()
                    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LSHIFT))
                    g._handle_events()
                    self.assertEqual(g.player.dash_cooldown_until, 0)
                    pygame.event.clear()
                    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q))
                    g._handle_events()
                    self.assertGreater(g.player.dash_cooldown_until, 0, "рывок должен сработать по новой клавише Q")

                # Стрельба: J вместо Пробела и ЛКМ
                g.last_shot = 0
                j_keys = defaultdict(bool, {pygame.K_j: True})
                with mock.patch("pygame.key.get_pressed", return_value=j_keys), \
                     mock.patch("pygame.mouse.get_pressed", return_value=(False, False, False)), \
                     mock.patch("pygame.time.get_ticks", return_value=now + 50_000):
                    g._update()
                    self.assertGreater(len(g.bullets), 0, "огонь должен идти по переназначенной клавише J")
                n_bullets = len(g.bullets)
                space_keys = defaultdict(bool, {pygame.K_SPACE: True})
                with mock.patch("pygame.key.get_pressed", return_value=space_keys), \
                     mock.patch("pygame.mouse.get_pressed", return_value=(True, False, False)), \
                     mock.patch("pygame.time.get_ticks", return_value=now + 100_000):
                    g._update()
                    self.assertEqual(len(g.bullets), n_bullets, "ни Пробел, ни ЛКМ больше не должны стрелять после смены огня")

                # Магазин: реролл перенесён с R на F
                g._open_upgrade_shop(now + 120_000)
                cards_before = list(g.shop.choices)
                g.credits = 500
                with mock.patch("floker.game.reroll_upgrades", return_value=["squad", "base_hp", "bullet_speed"]):
                    pygame.event.clear()
                    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
                    g._handle_events()
                    self.assertEqual(g.shop.choices, cards_before, "старый R не должен делать реролл")
                    pygame.event.clear()
                    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f))
                    g._handle_events()
                    self.assertEqual(g.shop.choices, ["squad", "base_hp", "bullet_speed"], "новый F должен делать реролл")
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()


class KeybindsMenuScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_menu_keybinds_screen_flow_and_render(self) -> None:
        from floker.ui.menu import Menu

        pygame.display.set_mode((1280, 720))
        menu = Menu()
        menu.open_settings("main")
        actions = [a for a, _ in menu._items()]
        self.assertIn("keybinds", actions)

        # Активация пункта «Назначение клавиш»
        menu.selected = actions.index("keybinds")
        result = menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        self.assertIsNone(result)
        self.assertEqual(menu.screen, "keybinds")
        self.assertIsNone(menu.listening_action)

        # Клик по строке «Рывок (дэш)» (индекс 5 в ACTION_ORDER)
        idx = ACTION_ORDER.index("dash")
        rows, bind_rects, reset_rect, back_rect, meta = menu._keybinds_layout(1280, 720)
        res = menu.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=bind_rects[idx].center))
        self.assertIsNone(res)
        self.assertEqual(menu.listening_action, "dash")

        # Esc в режиме ввода отменяет захват и НЕ назначает Esc на рывок
        res = menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertIsNone(res)
        self.assertIsNone(menu.listening_action)
        self.assertIn(pygame.K_LSHIFT, menu.keybinds.keys_for("dash"))

        # Переход по строкам клавиатурой и назначение Enter'ом
        menu.selected = idx
        menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        self.assertEqual(menu.listening_action, "dash")
        res = menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t))
        self.assertEqual(res, "keybinds_changed")
        self.assertEqual(menu.keybinds.keys_for("dash"), [pygame.K_t])

        # Кнопка «По умолчанию» возвращает все клавиши назад
        res = menu.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=reset_rect.center))
        self.assertEqual(res, "keybinds_changed")
        self.assertEqual(menu.keybinds.keys_for("dash"), DEFAULT_KEYBINDS["dash"])

        # Кнопка «Назад» ведёт обратно в Настройки с выделением пункта «Назначение клавиш»
        menu.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=back_rect.center))
        self.assertEqual(menu.screen, "settings")
        self.assertEqual(menu._items()[menu.selected][0], "keybinds")

        # Отрисовка и раскладка без наложений и выходов за экран на всех разрешениях
        menu.open_keybinds("settings")
        menu.listening_action = "shoot"
        for w, h in ((800, 600), (1280, 720), (1920, 1080)):
            canvas = pygame.Surface((w, h))
            menu._keybinds_layout(w, h)
            rr, br, rs, bk, mt = menu._keybinds_layout(w, h)
            self.assertLessEqual(rs.top, bk.top + 1)
            for row in rr:
                self.assertGreaterEqual(row.left, 0)
                self.assertLessEqual(row.right, w)
                self.assertLess(row.bottom, rs.top, f"строки налезают на кнопки снизу при {w}x{h}")
            self.assertLess(bk.bottom, h - 20)
            # Вызываем полный draw экрана клавиш через surface
            menu_screen_draw(canvas, menu)
        pygame.display.set_mode((1280, 720))


def menu_screen_draw(surface, menu):
    # draw() проверяет pygame.display.get_surface() в _metrics, но keybinds рисуется по размеру переданного surface
    menu.draw(surface, 0)


class BossHomingAttackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_lock_sound_synth_and_playback(self) -> None:
        from floker.audio import SoundManager, _synth_missile_lock

        samples = _synth_missile_lock(BOSS_MISSILE_LOCK_MS / 1000.0)
        self.assertTrue(all(math.isfinite(v) for v in samples))
        self.assertLess(abs(samples[-1]), 0.02, "звук наведения плавно затухает в конце без щелчка")
        self.assertGreater(max(abs(v) for v in samples), 0.4)

        sm = SoundManager()
        self.assertIsNotNone(sm._missile_lock_snd)
        sm.play_missile_lock()

    def test_boss_lock_phase_then_missile_swarm(self) -> None:
        from floker.constants import BOSS_HOMING_FIRST_DELAY_MS, BOSS_HOMING_INTERVAL_MS

        boss = EnemyDreadnought(640, 1280, 720)
        now = 100_000
        boss.start_combat(now)
        player = Player()
        player.rect.center = (640, 620)

        # До первого таймера атаки ракет нет
        boss.update(now + BOSS_HOMING_FIRST_DELAY_MS - 50, player, 1280, 720)
        self.assertEqual(boss.missile_attack_state, "idle")
        self.assertFalse(boss.missile_lock_active)

        # Таймер наступил -> фаза захвата цели, во время захвата ракеты ЕЩЁ не вылетают
        boss.update(now + BOSS_HOMING_FIRST_DELAY_MS, player, 1280, 720)
        self.assertEqual(boss.missile_attack_state, "locking")
        self.assertTrue(boss.missile_lock_active)
        self.assertEqual(boss.drain_homing_missiles(), [])

        # В середине захвата — метка ещё на игроке, прогресс между 0 и 1, ракет пока нет
        mid = boss.missile_lock_started_at + BOSS_MISSILE_LOCK_MS // 2
        boss.update(mid, player, 1280, 720)
        self.assertTrue(boss.missile_lock_active)
        self.assertGreater(boss.missile_lock_ratio(mid), 0.3)
        self.assertLess(boss.missile_lock_ratio(mid), 0.8)
        self.assertEqual(boss.drain_homing_missiles(), [])

        # После завершения захвата начинается пуск кучи ракет
        all_launched = []
        t = boss.missile_lock_until
        for _ in range(60):
            t += 100
            boss.update(t, player, 1280, 720)
            all_launched.extend(boss.drain_homing_missiles())
        self.assertEqual(len(all_launched), BOSS_HOMING_MISSILE_COUNT)
        self.assertGreater(BOSS_HOMING_MISSILE_COUNT, 6, "в залпе должна быть именно куча ракет")
        self.assertEqual(boss.missile_attack_state, "idle")
        # Следующая атака запланирована на будущее (через интервал после окончания серии пусков)
        self.assertGreater(boss.next_missile_attack_at, t)
        self.assertGreaterEqual(boss.next_missile_attack_at - t, BOSS_HOMING_INTERVAL_MS - 4500)

    def test_homing_missile_chases_only_player_and_is_shootable(self) -> None:
        from floker.systems.collisions import handle_bullets_vs_missiles

        # Ракета вылетела горизонтально, но доворачивает к игроку внизу справа
        m = HomingMissile(300, 300, initial_angle=0.0)
        target1 = (300, 700)
        ang0 = abs((target1[0] - m.x, target1[1] - m.y)[1]) / max(1.0, math.hypot(target1[0] - m.x, target1[1] - m.y))
        for _ in range(40):
            expired = m.update(target1, dt_s=1.0 / 75.0)
            self.assertFalse(expired)
        # После ~0.5 сек доворота ракета идёт вниз к цели
        vy = math.sin(m.angle)
        self.assertGreater(vy, 0.3, "самонаводящаяся ракета должна развернуться в сторону игрока")

        # Игрок улетел вбок — ракета перенацеливается за новым положением игрока
        new_target = (900, m.y)
        a_before = math.atan2(new_target[1] - m.y, new_target[0] - m.x)
        err_before = abs((a_before - m.angle + math.pi) % math.tau - math.pi)
        for _ in range(40):
            m.update(new_target, dt_s=1.0 / 75.0)
        a_after = math.atan2(new_target[1] - m.y, new_target[0] - m.x)
        err_after = abs((a_after - m.angle + math.pi) % math.tau - math.pi)
        self.assertLess(err_after, err_before)

        # Сбитие обычной пулей через общую систему перехвата ракет
        m2 = HomingMissile(500, 300, 0.0, hp=BOSS_HOMING_MISSILE_HP)
        b = Bullet(500, 300, (0, -1), damage=25)
        b.rect.center = (500, 300)
        bullets = [b]
        handle_bullets_vs_missiles(bullets, [m2])
        self.assertEqual(bullets, [])
        self.assertLessEqual(m2.hp, 0, "ракета самонаведения сбивается выстрелом из оружия")

        # Ракетница сплешем сбивает сразу несколько ракет рядом
        ms = [HomingMissile(500 + i * 30, 300, 0.0, hp=20) for i in range(4)]
        rb = Bullet(500, 300, (0, -1), damage=150, is_rocket=True, splash_radius=145)
        rb.rect.center = (500, 300)
        bl = [rb]
        handle_bullets_vs_missiles(bl, ms)
        self.assertTrue(all(x.hp <= 0 for x in ms))

    def test_game_integration_lock_marker_missiles_shotdown_and_boss_death_cleanup(self) -> None:
        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g._start_game(1)
                sw, sh = g.screen.get_size()
                g.waves.wave = 15
                g.waves._start_wave(10_000)
                g._start_boss_cutscene(10_000, sw, sh)
                now = 20_000
                g._finish_cutscene(now)
                self.assertIsNotNone(g.boss)
                boss = g.boss
                boss.start_combat(now)

                # Заставляем босса начать захват прямо сейчас и проверяем звук наведения + метку
                boss.next_missile_attack_at = now + 100
                with mock.patch.object(g.audio, "play_missile_lock", wraps=g.audio.play_missile_lock) as lock_snd:
                    g._update_boss(now + 120, sw, sh)
                    self.assertTrue(boss.missile_lock_active)
                    self.assertEqual(lock_snd.call_count, 1)
                    # Пока захват идёт, звук не должен спамиться каждый кадр
                    g._update_boss(now + 300, sw, sh)
                    self.assertEqual(lock_snd.call_count, 1)

                # Метка прицела рисуется на игроке (видны яркие красно-оранжевые пиксели вокруг корабля)
                marker_surf = pygame.Surface((200, 200), pygame.SRCALPHA)
                class _FakeP:
                    rect = pygame.Rect(0, 0, 40, 40)
                fp = _FakeP()
                fp.rect.center = (100, 110)
                draw_missile_lock_marker(marker_surf, fp, 0.8, now + 300)
                self.assertIsNotNone(marker_surf.get_bounding_rect(min_alpha=30))

                canvas = pygame.Surface((sw, sh))
                g._draw_world(canvas, now + 300)

                # Доводим захват до конца и собираем весь рой ракет через штатный _update_boss
                t = boss.missile_lock_until
                for _ in range(40):
                    t += 80
                    g._update_boss(t, sw, sh)
                self.assertEqual(len(g.homing_missiles), BOSS_HOMING_MISSILE_COUNT)

                # Ракеты летят ТОЛЬКО за игроком (Game передаёт координаты корабля игрока)
                m0 = g.homing_missiles[0]
                x0, y0 = m0.x, m0.y
                player_hp0 = g.player.hp
                g.player.rect.center = (sw // 2, sh - 150)
                # Отодвинем ракету подальше от игрока, чтобы она долетала и догоняла, а не сразу попадала
                for m in g.homing_missiles:
                    m.x, m.y = m.x, m.y - 350
                    m.rect.center = (round(m.x), round(m.y))

                # Игрок расстреливает половину ракет пулями (сбитие в _update_homing_missiles)
                score_before = g.score
                half_targets = g.homing_missiles[:6]
                for m in half_targets:
                    b = Bullet(m.rect.centerx, m.rect.centery, (0, -1), damage=50)
                    b.rect.center = m.rect.center
                    g.bullets.append(b)
                g._update_homing_missiles(t + 50)
                self.assertLessEqual(len(g.homing_missiles), BOSS_HOMING_MISSILE_COUNT - 6)
                self.assertGreater(g.score, score_before)

                # Полёт ракет за игроком: после нескольких кадров оставшиеся сближаются с кораблём
                dist_before = min(math.hypot(m.x - g.player.rect.centerx, m.y - g.player.rect.centery) for m in g.homing_missiles)
                for _ in range(35):
                    g._update_homing_missiles(t + 100)
                dist_after = min(math.hypot(m.x - g.player.rect.centerx, m.y - g.player.rect.centery) for m in g.homing_missiles)
                self.assertLess(dist_after, dist_before)

                # Урон от ракеты по игроку при прямом столкновении
                g.player.invuln_until = 0
                g.player.dash_invuln_until = 0
                hp_before = g.player.hp
                if g.homing_missiles:
                    mm = g.homing_missiles[0]
                else:
                    mm = HomingMissile(g.player.rect.centerx, g.player.rect.centery, 0.0)
                    g.homing_missiles.append(mm)
                mm.x, mm.y = g.player.rect.center
                mm.rect.center = g.player.rect.center
                hit = g._update_homing_missiles(t + 500)[0]
                self.assertTrue(hit)
                self.assertEqual(g.player.hp, hp_before - BOSS_HOMING_MISSILE_DAMAGE)

                # Гибель линкора очищает оставшиеся ракеты самонаведения
                g.homing_missiles.append(HomingMissile(500, 400, 0.0))
                boss.hp = 0
                g._process_boss_deaths(t + 600)
                self.assertIsNone(g.boss)
                self.assertEqual(g.homing_missiles, [])
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()


if __name__ == "__main__":
    unittest.main()
