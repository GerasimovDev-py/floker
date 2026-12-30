@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Сборка установщика Floker

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "tools\build_installer.py" %*
) else (
    python "tools\build_installer.py" %*
)

if errorlevel 1 (
    echo.
    echo Сборка завершилась с ошибкой.
    pause
) else (
    echo.
    echo Готово! Файл установщика лежит в папке installer_output.
    pause
)
