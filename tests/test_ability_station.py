"""Тесты дорогих улучшений активных способностей на Космической станции."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from floker.systems.bank import BankStorage
from floker.systems.progression import (
    ABILITY_STATION_STATS,
    BASE_STATION_STATS,
    STATION_UPGRADES,
    is_station_upgrade_maxed,
    station_effect_label,
    station_upgrade_cost,
)


class AbilityStationUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def test_all_seven_upgrades_present_expensive_and_respect_max_level(self) -> None:
        self.assertEqual(len(ABILITY_STATION_STATS), 7)
        self.assertEqual(len(BASE_STATION_STATS), 5)
        max_base_cost = max(station_upgrade_cost(k, 0, 1) for k in BASE_STATION_STATS)
        for k in ABILITY_STATION_STATS:
            self.assertIn(k, STATION_UPGRADES)
            self.assertIn("max_level", STATION_UPGRADES[k])
            c0 = station_upgrade_cost(k, 0, 1)
            self.assertGreater(c0, max_base_cost * 2, f"{k} должно стоить дорого: {c0} против {max_base_cost}")

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "s.json"
            st = BankStorage(p)
            st.bank = 100_000
            # Уровень игрока для открытия всех улучшений
            st.add_xp(50_000)
            ml = STATION_UPGRADES["striker_count"]["max_level"]
            self.assertEqual(ml, 3)
            for _ in range(ml):
                status, paid = st.buy_station_upgrade("striker_count")
                self.assertEqual(status, "ok")
            self.assertEqual(st.buy_station_upgrade("striker_count")[0], "max", "после max_level покупка должна быть закрыта")
            st2 = BankStorage(p)
            self.assertEqual(st2.get_stat_level("striker_count"), ml)
            self.assertTrue(is_station_upgrade_maxed("striker_count", st2.get_stat_level("striker_count")))

    def test_station_bonuses_apply_to_all_three_abilities_and_two_strikers_different_targets(self) -> None:
        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp:
            st = BankStorage(Path(tmp) / "s.json")
            st.bank = 10**9
            st.add_xp(60_000)
            st.set_difficulty("normal")
            # Прокачиваем все 7 улучшений на максимум
            for k in ABILITY_STATION_STATS:
                while True:
                    s, _ = st.buy_station_upgrade(k)
                    if s != "ok":
                        break

            g = Game(save_path=Path(tmp) / "s.json")
            try:
                # Базовые КД роя 14с, щита 22с, штурмовика 32с уменьшены на 5*8% = 40%
                self.assertAlmostEqual(g._ability_cd("swarm"), 14.0 * 0.6, delta=0.01)
                self.assertAlmostEqual(g._ability_cd("shield"), 22.0 * 0.6, delta=0.01)
                self.assertAlmostEqual(g._ability_cd("striker"), 32.0 * 0.6, delta=0.01)

                # Щит: длительность больше базовых 6 с
                g.selected_ability_key = "shield"
                g._start_game(1)
                self.assertAlmostEqual(g.ability.cooldown_s, 22.0 * 0.6, delta=0.01)
                g._try_activate_ability(pygame.time.get_ticks())
                self.assertAlmostEqual(g.shield_time_left, 6.0 + 4.0, delta=0.01)

                # РОЙ: урон мини-ракет выше базового 40
                g.selected_ability_key = "swarm"
                g._start_game(1)
                g._try_activate_ability(pygame.time.get_ticks())
                self.assertGreater(g.swarm_rockets[0].mini_damage, 40)

                # Штурмовик: при max striker_count призывает 1+3 = 4, проверим конкретно 1-й уровень -> 2 штурмовика
                g.bank_storage._data["stat_levels"]["striker_count"] = 1
                g.selected_ability_key = "striker"
                g._start_game(1)
                self.assertTrue(g._try_activate_ability(pygame.time.get_ticks()))
                self.assertEqual(len(g.ally_ships), 2, "после улучшения количества призываются 2 штурмовика")
                self.assertEqual(g.ally_ships[0].bolt_damage, 32, "16 * (1 + 0.2*5) = 32 урона синей пули")

                # Ставим двух вражеских кораблей — штурмовики атакуют РАЗНЫЕ цели
                from floker.entities import EnemyFighter
                e1 = EnemyFighter(300, wave=3)
                e2 = EnemyFighter(1000, wave=3)
                e1.rect.center = (e1.home_x if hasattr(e1, "home_x") else 300, 400)
                e1.rect.center = (int(g.ally_ships[0].home_x), 420)
                e2.rect.center = (int(g.ally_ships[1].home_x), 420)
                for e in (e1, e2):
                    e.y = float(e.rect.centery)
                    e.state = "combat"
                    g.enemies.append(e)

                sw, sh = g.screen.get_size()
                t = 50_000
                for _ in range(10):
                    t += 100
                    for s in g.ally_ships:
                        s.shot_cd = 0.0
                    g._update_abilities(t, sw, sh, 0.05)
                self.assertIsNotNone(g.ally_ships[0].current_target)
                self.assertIsNotNone(g.ally_ships[1].current_target)
                self.assertIsNot(
                    g.ally_ships[0].current_target, g.ally_ships[1].current_target,
                    "два штурмовика должны атаковать разные цели, когда целей несколько",
                )
            finally:
                g.audio.pause_music()
                pygame.mixer.music.stop()

    def test_station_tabs_render_cleanly_all_resolutions(self) -> None:
        from floker.ui.station import SpaceStationUI

        with tempfile.TemporaryDirectory() as tmp:
            st = BankStorage(Path(tmp) / "s.json")
            st.add_xp(60_000)
            ui = SpaceStationUI()
            ui.open()
            for tab in (0, 1):
                ui._switch_tab(tab)
                for w, h in ((800, 600), (1280, 720), (1920, 1080)):
                    pygame.display.set_mode((w, h))
                    surf = pygame.Surface((w, h))
                    ui.draw(surf, st)
                    self.assertEqual(len(ui._cards), 5 if tab == 0 else 7)
                    for a, b in zip(ui._cards, ui._cards[1:]):
                        self.assertLess(a.bottom, b.top, f"карточки налезают друг на друга (tab={tab}, {w}x{h})")
                    self.assertLess(ui._cards[-1].bottom, h - 50, f"карточки уходят за нижнюю панель ({w}x{h})")
            # Переключение вкладки клавишей Tab и мышью по вкладке
            ui._switch_tab(0)
            self.assertEqual(ui.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB), st), "ui")
            self.assertEqual(ui.tab, 1)
            pygame.display.set_mode((1280, 720))
            ui.draw(pygame.Surface((1280, 720)), st)
            ui.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=ui._tab_rects[0].center), st)
            self.assertEqual(ui.tab, 0)
            pygame.display.set_mode((1280, 720))


if __name__ == "__main__":
    unittest.main()
