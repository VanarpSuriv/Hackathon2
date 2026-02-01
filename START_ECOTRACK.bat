@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   ECOTRACK PRO - HIGH PERFORMANCE SURVEILLANCE
echo ============================================================
echo.
echo [1/2] Launching AI Processing Engine...
echo (Webcam capture and Neural Link starting in background)
start "EcoTrack Processing" /high cmd /k ".venv\Scripts\python server.py"

echo [2/2] Opening Live Dashboard...
timeout /t 5 /nobreak >nul
start "" "http://127.0.0.1:5001"

echo.
echo   System is Online.
echo   - Local Stream: http://127.0.0.1:5001
echo   - AI status: Always-On Multi-threaded
echo.
echo Press any key to shutdown the engine.
pause >nul
taskkill /F /IM python.exe
exit
