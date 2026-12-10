@echo off
title CarbonQ + CarbonLab Launcher
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.10+ is not installed or not in PATH.
    echo Download it from https://www.python.org/downloads/ and check "Add Python to PATH".
    pause
    exit /b 1
)

python scripts\setup_and_run.py %*
if errorlevel 1 (
    echo.
    echo [ERROR] Startup encountered an issue. See message above.
    pause
    exit /b 1
)
