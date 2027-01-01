"""Тесты поздравления и бонуса 200 кр. на карте, метки «Пройдено», станции, уровня игрока и цен."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.constants import (
    DASH_COOLDOWN_MS,
    LEVEL_COMPLETE_BANK_BONUS,
    PLAYER_MAX_HP,
    TOTAL_LEVELS,
    XP_FIGHTER_KILL,
    XP_FRIGATE_KILL,
    XP_MISSILE_KILL,
)
from floker.entities import BaseMissile, EnemyFighter, EnemyFrigate
from floker.game import GALAXY_MAP, LEVEL_COMPLETE, PLAYING, STATION, Game
from floker.systems.bank import BankStorage
from floker.systems.progression import (
    STATION_UPGRADES,
    station_upgrade_cost,
    xp_to_next,
)


class CompletionRewardTests(unittest.TestCase):
    def test_level_complete_map_banner_200_bonus_and_completed_tag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "save.json"
            g = Game(save_path=path)
            try:
                g.bank_storage.deposit(50)
                g._start_game(1)
                g.waves.wave = 15
                g._complete_level(10_000)
                self.assertEqual(g.state, LEVEL_COMPLETE)
                self.assertIn(1, g.bank_storage.get_completed_levels())
                self.assertIn(1, BankStorage(path).get_completed_levels())

                bank_before_map = g.bank_storage.bank
                g._open_galaxy_map()
                self.assertEqual(g.state, GALAXY_MAP)
                # Бонус ровно +200 кредитов начисляется в общий банк при переходе на карту
                self.assertEqual(g.bank_storage.bank, bank_before_map + LEVEL_COMPLETE_BANK_BONUS)
                self.assertEqual(g.galaxy_map.banner_bonus, 200)
                self.assertTrue(g.galaxy_map.banner_text)
                self.assertIn(1, g.galaxy_map.completed_levels)
                self.assertIn(2, g.galaxy_map.unlocked_levels)

                # Повторный выход на карту не выдаёт бонус второй раз
                bank_after_first = g.bank_storage.bank
                g._open_galaxy_map()
                self.assertEqual(g.bank_storage.bank, bank_after_first)

                # Пройденная планета не пульсирует (её кольцо одинаково в разное время)
                g.screen = pygame.display.set_mode((1280, 720))
                g.galaxy_map.banner_until = 0  # убираем баннер с пути проверки
                r = g.galaxy_map._radius(1280, 720)
                px, py = g.galaxy_map._positions(1280, 720)[0]
                with mock.patch("pygame.time.get_ticks", return_value=10_000):
                    g.galaxy_map.draw(g.screen, g.bank_storage.bank)
                rb_ring = (g.galaxy_map._planet_body_r[0] if g.galaxy_map._planet_body_r else r) + 6
                ring_a = g.screen.get_at((px, py - rb_ring))
                with mock.patch("pygame.time.get_ticks", return_value=10_350):
                    g.galaxy_map.draw(g.screen, g.bank_storage.bank)
                ring_b = g.screen.get_at((px, py - rb_ring))
                self.assertEqual(ring_a, ring_b)
            finally:
                g.audio.pause_music()


class ProgressionAndStationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_xp_curve_long_and_level_gating(self) -> None:
        # Первые уровни доступны, дальше кривая долгая и строго растущая
        self.assertLessEqual(xp_to_next(1), 130)
        needs = [xp_to_next(lv) for lv in range(1, 25)]
        self.assertTrue(all(b > a for a, b in zip(needs, needs[1:])))
        self.assertGreater(xp_to_next(10), 2200)
        self.assertGreater(xp_to_next(20), 7000)

        with tempfile.TemporaryDirectory() as tmp:
            storage = BankStorage(Path(tmp) / "s.json")
            storage.bank = 50_000
            # На 1-м уровне доступна только базовая прочность корабля (req 1)
            self.assertEqual(storage.get_player_level(), 1)
            status, _ = storage.buy_station_upgrade("ship_speed")  # req 2
            self.assertEqual(status, "locked")
            status, _ = storage.buy_station_upgrade("dash_range")  # req 8
            self.assertEqual(status, "locked")

            # Прочность корабля открыта на 1-м уровне
            status, paid = storage.buy_station_upgrade("ship_hp")
            self.assertEqual(status, "ok")
            self.assertGreater(paid, 0)
            self.assertEqual(storage.get_stat_level("ship_hp"), 1)

            # Качемся до 2-го уровня — скорость корабля открывается
            lv1_need = xp_to_next(1)
            gained = storage.add_xp(lv1_need + 5)
            self.assertEqual(gained, [2])
            self.assertEqual(storage.get_player_level(), 2)
            self.assertEqual(storage.get_xp(), 5)
            status, _ = storage.buy_station_upgrade("ship_speed")
            self.assertEqual(status, "ok")

            # Цена растёт и от уровня прокачки стата, и от уровня игрока
            c_low = station_upgrade_cost("ship_hp", 1, player_level=1)
            c_lvl_up = station_upgrade_cost("ship_hp", 2, player_level=1)
            c_pl_up = station_upgrade_cost("ship_hp", 1, player_level=10)
            self.assertGreater(c_lvl_up, c_low)
            self.assertGreater(c_pl_up, c_low)

            # Не хватает кредитов -> poor, деньги не списываются
            storage.bank = 0
            status, _ = storage.buy_station_upgrade("ship_hp")
            self.assertEqual(status, "poor")

            # Максимум прокачки ограничен
            storage.bank = 10**9
            storage._data["stat_levels"]["dash_cooldown"] = 20
            storage._data["player_level"] = 50
            status, _ = storage.buy_station_upgrade("dash_cooldown")
            self.assertEqual(status, "max")

            # Сохранение переживает перезагрузку файла
            storage.save()
            fresh = BankStorage(storage.path)
            self.assertEqual(fresh.get_stat_level("ship_hp"), storage.get_stat_level("ship_hp"))
            self.assertEqual(fresh.get_player_level(), storage.get_player_level())

    def test_xp_rewards_for_kills_differ_by_enemy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                # Астероид даёт мало опыта (константа меньше, чем у истребителя)
                from floker.constants import XP_ASTEROID_KILL
                self.assertLess(XP_ASTEROID_KILL, XP_FIGHTER_KILL)
                self.assertLess(XP_FIGHTER_KILL, XP_FRIGATE_KILL)

                # Убиваем истребителя, фрегата и ракету — опыт начисляется разный
                e_f = EnemyFighter(300)
                e_f.hp = 0
                e_fr = EnemyFrigate(500)
                e_fr.hp = 0
                g.enemies.extend([e_f, e_fr])
                m = BaseMissile(100, 100, 100, 300, 0)
                m.hp = 0
                g.missiles.append(m)

                g._collect_enemy_deaths()
                g._collect_missile_deaths()
                expected = XP_FIGHTER_KILL + XP_FRIGATE_KILL + XP_MISSILE_KILL
                self.assertEqual(g.bank_storage.get_player_level(), 1)
                self.assertEqual(g.bank_storage.get_xp(), expected)
            finally:
                g.audio.pause_music()

    def test_station_purchases_apply_to_gameplay_ship(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(save_path=Path(tmp) / "s.json")
            try:
                g.bank_storage.bank = 500_000
                # Прочность корабля доступна с 1-го уровня игрока
                for _ in range(3):
                    status, _ = g.bank_storage.buy_station_upgrade("ship_hp")
                    self.assertEqual(status, "ok")
                # Открываем остальные статы уровнем игрока (8-й уровень открывает дальность дэша)
                need_to_8 = sum(xp_to_next(lv) for lv in range(1, 8))
                g.bank_storage.add_xp(need_to_8)
                self.assertGreaterEqual(g.bank_storage.get_player_level(), 8)
                for stat_id in ("ship_speed", "bullet_speed", "dash_cooldown", "dash_range"):
                    for _ in range(3):
                        status, _ = g.bank_storage.buy_station_upgrade(stat_id)
                        self.assertEqual(status, "ok")

                g._start_game(1)
                self.assertEqual(g.player.max_hp, PLAYER_MAX_HP + 3 * 20)
                self.assertEqual(g.player.hp, g.player.max_hp)
                self.assertGreater(g.player.station_speed_mult, 1.0)
                self.assertGreater(g.player.station_bullet_speed_mult, 1.0)
                self.assertLess(g.player.dash_cooldown_ms(), DASH_COOLDOWN_MS)
                self.assertGreater(g.player.dash_range_mult, 1.0)

                # Дальность рывка растёт от множителя дальности
                from collections import defaultdict
                p = g.player
                p.rect.center = (400, 400)
                p._fx, p._fy = float(p.rect.x), float(p.rect.y)
                p.try_dash(1000, (900, 400), keys=defaultdict(bool))
                for k in range(12):
                    p.move(defaultdict(bool), dt_s=1/75, now_ms=1000 + k * 13)
                dist_boosted = p.rect.centerx - 400

                from floker.entities import Player
                p_base = Player()
                p_base.rect.center = (400, 400)
                p_base._fx, p_base._fy = float(p_base.rect.x), float(p_base.rect.y)
                p_base.try_dash(1000, (900, 400), keys=defaultdict(bool))
                for k in range(12):
                    p_base.move(defaultdict(bool), dt_s=1/75, now_ms=1000 + k * 13)
                dist_base = p_base.rect.centerx - 400
                self.assertGreater(dist_boosted, dist_base)

                # Страница станции открывается с карты и рисуется на всех разрешениях
                g._open_station()
                self.assertEqual(g.state, STATION)
                for size in ((800, 600), (1280, 720), (1920, 1080)):
                    canvas = pygame.Surface(size)
                    canvas.fill((10, 16, 30))
                    g.station_ui.draw(canvas, g.bank_storage)
                # Корабль правее списка улучшений, а «Выбрано» ниже корабля
                ui = g.station_ui
                self.assertGreater(ui._ship_rect.centerx, ui._cards[0].right)
                self.assertGreater(ui._selected_label_pos[1], ui._ship_rect.bottom)
            finally:
                g.audio.pause_music()


class UiPolishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_xp_panel_label_bar_numbers_on_one_line_inside_box(self) -> None:
        from floker.ui import xp_bar as xpb

        panel_rect = pygame.Rect(40, 60, 292, 36)
        orig_draw_text = xpb.draw_text
        drawn = []

        def spy_draw_text(surface, text, pos, size, color=(255, 255, 255), anchor="topleft", **kw):
            r = orig_draw_text(surface, text, pos, size, color, anchor=anchor, **kw)
            drawn.append((text, r))
            return r

        surf = pygame.Surface((400, 200), pygame.SRCALPHA)
        surf.fill((30, 30, 40))
        with mock.patch.object(xpb, "draw_text", side_effect=spy_draw_text):
            xpb.draw_player_xp_panel(surf, 5, 120, 500, panel_rect)

        self.assertEqual(len(drawn), 2, "на строке уровня только подпись и числа опыта — ничего под полоской")
        for txt, r in drawn:
            self.assertTrue(panel_rect.contains(r), f"текст {txt} вылезает за таблицу: {r}")
            self.assertEqual(r.centery, panel_rect.centery, "текст не на одной горизонтали с центром панели")
        # Полоска тоже на той же линии cy — проверяем цвет заливки на уровне центра панели
        fill_px = surf.get_at((panel_rect.left + 12 + 95, panel_rect.centery))
        self.assertGreater(fill_px.r, 100)

    def test_new_skill_icons_saved_and_large_in_station(self) -> None:
        from floker.textures import TEXTURES_DIR, get_texture

        for key in ("st_hp", "st_speed", "st_bullet", "st_dash_cd", "st_dash_range"):
            path = TEXTURES_DIR / f"icons/{key}.png"
            self.assertTrue(path.exists(), f"нет иконки {key}")
            tex = get_texture(f"icons/{key}.png")
            self.assertIsNotNone(tex)
            self.assertEqual(tex.get_size(), (96, 96))
            self.assertGreater(tex.get_at((48, 48)).a, 150, f"иконка {key} должна иметь плотный центр")

        with tempfile.TemporaryDirectory() as tmp:
            st = BankStorage(Path(tmp) / "s.json")
            st.bank = 2000
            ui = SpaceStationUI_local()
            for size in ((800, 600), (1280, 720), (1920, 1080)):
                c = pygame.Surface(size)
                ui.draw(c, st)
                for a, b in zip(ui._cards, ui._cards[1:]):
                    self.assertLessEqual(a.bottom, b.top)
                if ui._detail_rect.height > 0:
                    self.assertGreaterEqual(ui._detail_rect.top, ui._cards[-1].bottom)

    def test_fonts_supersampled_antialiasing(self) -> None:
        from floker.ui.fonts import render_text

        img = render_text("Прочность корабля HP 15%", 14, (235, 242, 255), bold=True, shadow=True)
        alphas = [img.get_at((x, y)).a for y in range(img.get_height()) for x in range(img.get_width())]
        soft = [a for a in alphas if 25 < a < 225]
        self.assertGreater(len(soft), 40, "сглаживание FreeType + 2x суперсемплинг должно давать мягкие переходы альфы")


def SpaceStationUI_local():
    from floker.ui.station import SpaceStationUI
    return SpaceStationUI()


if __name__ == "__main__":
    unittest.main()
