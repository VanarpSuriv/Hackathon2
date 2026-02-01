@echo off
echo ============================================================
echo   EcoTrack Face Recognition System - Quick Start
echo ============================================================
echo.

echo [1/2] Starting Backend Server...
echo.

cd /d "%~dp0"
start "EcoTrack Backend" cmd /k python server.py

timeout /t 3 /nobreak >nul

echo [2/2] Opening Web Interface...
echo.

start "" "http://localhost:5001"

echo.
echo ============================================================
echo   System Started Successfully!
echo ============================================================
echo.
echo   Backend Server: http://localhost:5001
echo   Web Interface: http://localhost:5001 (opened in browser)
echo.
echo   Press any key to keep this window open...
pause >nul
