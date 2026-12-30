@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Floker - Бой с боссом (15-я волна)

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "boss_fight.py" %*
) else (
    python "boss_fight.py" %*
)

if errorlevel 1 (
    echo.
    echo Запуск завершился с ошибкой. Проверьте установлен ли pygame ^(pip install pygame^).
    pause
)
