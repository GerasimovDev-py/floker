"""Полная сборка установщика Floker для Windows одной командой:

    .venv\\Scripts\\python.exe tools\\build_installer.py

Шаги:
1. Генерирует иконку `assets/icon.ico` и `assets/icon_256.png` (если нужно).
2. Собирает оконное приложение PyInstaller (`dist/Floker/Floker.exe`, без консоли, с иконкой и ресурсами).
3. Собирает установочный файл Inno Setup (`installer_output/FlokerSetup_<версия>.exe`, версия берётся из `installer/floker_setup.iss`).

Перед сборкой можно пропустить Inno Setup флагом `--only-app` (соберёт только папку dist/Floker).
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST_APP_DIR = ROOT / "dist" / "Floker"
EXE_PATH = DIST_APP_DIR / "Floker.exe"
ISS_PATH = ROOT / "installer" / "floker_setup.iss"


def find_iscc() -> Path | None:
    candidates = [
        ROOT / ".tools" / "inno6" / "ISCC.exe",
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ]
    for c in candidates:
        if c.exists():
            return c
    found = shutil.which("iscc") or shutil.which("ISCC")
    return Path(found) if found else None


def build_app() -> None:
    import PyInstaller.__main__

    add_data_sep = ";" if sys.platform == "win32" else ":"
    args = [
        str(ROOT / "packaging" / "floker_entry.py"),
        "--noconfirm",
        "--clean",
        "--windowed",                 # без чёрного консольного окна — закрывается штатно по крестику
        "--onedir",                   # быстрый старт и чистое завершение (без распаковки onefile во временную папку)
        "--name", "Floker",
        "--icon", str(ROOT / "assets" / "icon.ico"),
        "--version-file", str(ROOT / "packaging" / "version_info.txt"),
        "--paths", str(ROOT / "src"),
        "--add-data", f"{ROOT / 'textures'}{add_data_sep}textures",
        "--add-data", f"{ROOT / 'assets'}{add_data_sep}assets",
        "--add-data", f"{ROOT / 'example'}{add_data_sep}example",
        "--exclude-module", "tkinter",
        "--exclude-module", "PIL",
        "--exclude-module", "numpy",
        "--exclude-module", "matplotlib",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build" / "pyinstaller"),
        "--specpath", str(ROOT / "build"),
    ]
    print("[1/3] Сборка Floker.exe через PyInstaller...")
    PyInstaller.__main__.run(args)
    if not EXE_PATH.exists():
        raise RuntimeError(f"PyInstaller не создал {EXE_PATH}")
    manifest = DIST_APP_DIR / "_internal" / "textures" / "manifest.json"
    if not manifest.exists():
        raise RuntimeError("В сборку не попали текстуры (manifest.json не найден в _internal/textures)")
    print(f"Приложение собрано: {EXE_PATH}")


def build_setup() -> Path | None:
    iscc = find_iscc()
    if iscc is None:
        print("ВНИМАНИЕ: ISCC.exe не найден. Установите Inno Setup 6 и повторите сборку установщика.")
        return None
    m = re.search(r'#define\s+MyAppVersion\s+"([^"]+)"', ISS_PATH.read_text(encoding="utf-8"))
    if not m:
        raise RuntimeError(f"Не удалось прочитать MyAppVersion из {ISS_PATH}")
    version = m.group(1)

    print(f"[2/3] Сборка мастера установки FlokerSetup {version} через Inno Setup...")
    # Антивирус иногда на долю секунды блокирует свежесозданный Setup.exe (EndUpdateResource failed) —
    # при такой ошибке повторяем компиляцию до 3 раз с короткой паузой.
    import time

    last_error: subprocess.CalledProcessError | None = None
    for attempt in range(3):
        try:
            subprocess.run([str(iscc), str(ISS_PATH)], cwd=str(ROOT), check=True)
            last_error = None
            break
        except subprocess.CalledProcessError as exc:
            last_error = exc
            if attempt < 2:
                print(f"  Inno Setup вернул ошибку (попытка {attempt + 1}/3) — повтор через 3 с...")
                time.sleep(3)
    if last_error is not None:
        raise last_error
    out = ROOT / "installer_output" / f"FlokerSetup_{version}.exe"
    if not out.exists():
        raise RuntimeError(f"Inno Setup не создал ожидаемый файл {out}")
    print(f"[3/3] Установщик готов: {out} ({out.stat().st_size / (1024 * 1024):.1f} МБ)")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Сборка .exe игры Floker и установщика Inno Setup.")
    parser.add_argument("--only-app", action="store_true", help="Собрать только приложение (без мастера установки)")
    parser.add_argument("--skip-icon", action="store_true", help="Не перегенерировать иконку")
    args = parser.parse_args()

    if not args.skip_icon or not (ROOT / "assets" / "icon.ico").exists():
        print("Обновление иконки приложения...")
        subprocess.run([sys.executable, str(ROOT / "tools" / "make_icon.py")], cwd=str(ROOT), check=True)

    build_app()
    if not args.only_app:
        build_setup()


if __name__ == "__main__":
    main()
