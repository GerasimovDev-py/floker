"""Проверки отдельного лаунчера boss_fight.py (мгновенный старт 15-й волны и боя с линкором)."""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame

from boss_fight import BossSandboxGame, _make_sandbox_save_path
from floker.constants import BOSS_MAX_HP, TOTAL_WAVES
from floker.game import PLAYING


class BossFightLauncherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def _run_frame(self, g: BossSandboxGame) -> None:
        g._update()
        g._draw()

    def test_launcher_jumps_straight_to_wave15_boss_and_restarts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "save.json"
            g = BossSandboxGame(save_path=save_path, weapon="minigun", gear=True)
            try:
                g.restart_boss()
                self.assertEqual(g.state, PLAYING)
                self.assertEqual(g.waves.wave, TOTAL_WAVES)
                self.assertTrue(g.waves.is_final_wave)
                self.assertFalse(g.waves.in_break)
                self.assertIsNotNone(g.boss, "линкор должен появиться сразу при запуске лаунчера")
                self.assertEqual(g.boss.hp, BOSS_MAX_HP)
                self.assertEqual(g.asteroids, [])
                self.assertEqual(g.enemies, [])
                self.assertGreater(len(g.turrets), 0)
                self.assertGreater(len(g.soldiers), 0)
                self.assertEqual(g.build.weapon, "minigun")

                # Кадр кат-сцены и кадр боя рисуются без ошибок
                self._run_frame(g)
                pygame.image.save(g.screen, str(Path(tmp) / "cutscene.png"))
                self.assertTrue((Path(tmp) / "cutscene.png").exists())

                # Перезапуск (как по F5) сразу в бой без кат-сцены
                g.skip_cutscene = True
                g.boss.take_damage(999999, pygame.time.get_ticks())  # даже после «гибели» перезапуск поднимает нового
                g.restart_boss()
                self.assertIsNotNone(g.boss)
                self.assertEqual(g.boss.hp, BOSS_MAX_HP)
                self.assertEqual(g.boss.state, "combat")
                self.assertFalse(g.player.is_dead)
                self._run_frame(g)
            finally:
                g.audio.pause_music()

    def test_launcher_sandbox_save_does_not_touch_real_profile(self) -> None:
        real_save = ROOT / "src" / "floker_save.json"
        before = real_save.read_bytes() if real_save.exists() else None
        sandbox_path = _make_sandbox_save_path()
        try:
            self.assertNotEqual(sandbox_path.resolve(), real_save.resolve())
            g = BossSandboxGame(save_path=sandbox_path, skip_cutscene=True)
            try:
                g.restart_boss()
                g.bank_storage.deposit(500)
                g.bank_storage.save()
                self.assertTrue(sandbox_path.exists())
            finally:
                g.audio.pause_music()
            after = real_save.read_bytes() if real_save.exists() else None
            self.assertEqual(before, after, "лаунчер не должен менять основной файл сохранения игрока")
        finally:
            shutil.rmtree(sandbox_path.parent, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
