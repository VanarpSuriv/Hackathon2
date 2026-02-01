@echo off
echo ============================================================
echo   EcoTrack Face Recognition System - Quick Start
echo ============================================================
echo.

echo [1/2] Starting Backend Server...
echo.

cd /d "%~dp0"
start "EcoTrack Backend" cmd /k python server.py

timeout /t 10 /nobreak >nul

echo [2/2] Opening Web Interface...
echo.

start "" "http://localhost:5001"

echo.
echo ============================================================
echo   System is Warming Up!
echo ============================================================
echo.
echo   1. The Backend is loading AI models (takes ~10-15 seconds).
echo   2. If you see a "Backend is Running" message, it means
echo      the Frontend needs to be built on GitHub.
echo.
echo   Press any key to keep this window open...
pause >nul

