"""Проверки путей ресурсов/сохранения для установленной .exe-версии и штатного закрытия окна."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from floker.paths import (
    APP_USER_MODEL_ID,
    default_save_path,
    is_frozen,
    resource_dir,
)


class PackagingPathTests(unittest.TestCase):
    def test_source_mode_paths_point_to_repo(self) -> None:
        self.assertFalse(is_frozen())
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(resource_dir(), root)
        self.assertEqual(default_save_path(), root / "src" / "floker_save.json")

    def test_frozen_mode_uses_meipass_and_appdata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            appdata = Path(tmp) / "roaming"
            with mock.patch.object(sys, "frozen", True, create=True), \
                 mock.patch.object(sys, "_MEIPASS", tmp, create=True), \
                 mock.patch.dict(os.environ, {"APPDATA": str(appdata)}):
                self.assertTrue(is_frozen())
                self.assertEqual(resource_dir(), Path(tmp))
                save = default_save_path()
                self.assertEqual(save, appdata / "Floker" / "floker_save.json")
                self.assertTrue(save.parent.is_dir(), "папка сохранения должна создаваться автоматически")

    def test_appuser_model_id_and_icon_assets_exist(self) -> None:
        self.assertTrue(APP_USER_MODEL_ID.startswith("Floker"))
        root = Path(__file__).resolve().parents[1]
        self.assertTrue((root / "assets" / "icon.ico").exists())
        self.assertTrue((root / "assets" / "icon_256.png").exists())
        data = (root / "assets" / "icon.ico").read_bytes()
        self.assertEqual(data[:4], b"\x00\x00\x01\x00", "файл иконки должен быть корректным Windows .ico")


class CleanWindowCloseTests(unittest.TestCase):
    def test_quit_and_windowclose_events_stop_game(self) -> None:
        from floker.game import Game

        with tempfile.TemporaryDirectory() as tmp:
            for ev_type in (pygame.QUIT, pygame.WINDOWCLOSE):
                g = Game(save_path=Path(tmp) / f"save_{ev_type}.json")
                try:
                    pygame.event.clear()
                    pygame.event.post(pygame.event.Event(ev_type))
                    g._handle_events()
                    self.assertFalse(g.running, "событие закрытия окна должно сразу останавливать цикл игры")
                finally:
                    g.audio.pause_music()

    def test_full_run_loop_exits_cleanly_on_quit_in_subprocess(self) -> None:
        # Полный цикл run() + pygame.quit() проверяем в изолированном процессе — так же, как работает Floker.exe
        import subprocess

        code = (
            "import os; os.environ['SDL_VIDEODRIVER']='dummy'; os.environ['SDL_AUDIODRIVER']='dummy'\n"
            "import sys, pygame\n"
            "sys.path.insert(0, 'src')\n"
            "from pathlib import Path\n"
            "from floker.game import Game\n"
            "g = Game(save_path=Path(sys.argv[1]))\n"
            "pygame.event.post(pygame.event.Event(pygame.QUIT))\n"
            "g.run()\n"
            "sys.exit(0 if not pygame.get_init() and not g.running else 3)\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(__file__).resolve().parents[1]
            proc = subprocess.run(
                [sys.executable, "-c", code, str(Path(tmp) / "quit_save.json")],
                cwd=str(root), capture_output=True, timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout.decode("utf-8", errors="replace") +
                           proc.stderr.decode("utf-8", errors="replace"))


if __name__ == "__main__":
    unittest.main()
