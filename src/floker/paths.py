"""Единые пути к ресурсам и пользовательским данным для исходного кода и упакованного .exe (PyInstaller)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

APP_NAME = "Floker"
APP_USER_MODEL_ID = "Floker.FlokerGame"


def is_frozen() -> bool:
    """True, когда игра запущена как собранный PyInstaller исполняемый файл."""
    return bool(getattr(sys, "frozen", False))


def resource_dir() -> Path:
    """Каталог с ресурсами игры (textures/, assets/, example/): _internal в сборке или корень проекта."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent / "_internal"
    return Path(__file__).resolve().parents[2]


def app_data_dir() -> Path:
    """Папка пользовательских данных профиля (%APPDATA%\\Floker на Windows)."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home()
    folder = base / APP_NAME
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return folder


def audio_cache_dir() -> Path:
    """Папка звукового кэша установленной игры (%LOCALAPPDATA%\\Floker\\audio_cache) — доступна на запись."""
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if local else Path(tempfile.gettempdir())
    folder = base / APP_NAME / "audio_cache"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def default_save_path() -> Path:
    """Путь сохранения профиля: в исходниках — рядом с src, у установленной .exe — в %APPDATA%\\Floker."""
    if is_frozen():
        return app_data_dir() / "floker_save.json"
    # paths.py лежит в src/floker/ — сохраняем прежний путь исходной версии src/floker_save.json
    return Path(__file__).resolve().parents[1] / "floker_save.json"


def apply_windows_app_identity() -> None:
    """Задаёт AppUserModelID, чтобы Windows группировала окно и показывала наш значок в панели задач/диспетчере задач."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except (OSError, AttributeError):
        pass
