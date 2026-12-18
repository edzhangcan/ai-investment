@echo off
setlocal
title Prism Loop Mobile-Ready Backend (0.0.0.0:8000)
cd /d "%~dp0"

echo ==============================================================================
echo   Prism Loop Backend - Listening on ALL Interfaces (LAN / Tailscale :8000)
echo ==============================================================================
echo.
if not exist "backend\venv\Scripts\python.exe" (
    echo [X] Python virtual environment not found. Please run install.bat first.
    pause
    exit /b 1
)

echo [*] Detected local IPv4 addresses (use http://^<IP^>:8000 in Android Server Settings):
for /f "tokens=2 delims=:" %%i in ('ipconfig ^| findstr /i "IPv4"') do echo     - http://%%i:8000
echo.
echo [*] For outside-LAN 4G/5G access, install Tailscale on this PC + your Pixel
echo     and enter your Tailscale IP (http://100.x.y.z:8000) in the Android app.
echo.

set PYTHONPATH=.
backend\venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
