@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo The Chord Editor Python environment is missing.
    echo Run these commands in this folder first:
    echo   python -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -e .
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m chord_editor %*
if errorlevel 1 (
    echo.
    echo Chord Editor could not start or closed with an error.
    pause
    exit /b 1
)
