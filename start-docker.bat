@echo off
title CarbonQ Docker Launcher
cd /d "%~dp0"

where docker >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Docker Desktop is not installed or not in PATH.
    echo Download it from https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
)

echo Starting CarbonQ full stack (PostgreSQL + Backend + CarbonLab Frontend)...
echo Frontend UI : http://localhost:3000
echo Backend API : http://localhost:8000/docs
echo.
docker compose up --build %*
if errorlevel 1 (
    echo.
    echo [ERROR] Docker Compose failed. Make sure Docker Desktop is running.
    pause
    exit /b 1
)
