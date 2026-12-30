"""Точка входа PyInstaller для оконного приложения Floker.exe (без консольного окна)."""

import sys

from floker.paths import apply_windows_app_identity

apply_windows_app_identity()

from floker import main

if __name__ == "__main__":
    main()
    # Гарантированный выход процесса после закрытия окна, если в интерпретаторе остались хвосты цикла
    sys.exit(0)
