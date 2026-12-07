@echo off
title Law Firm Manager - Server & Public Link
echo ========================================================
echo   Starting Law Firm Manager Backend & Ngrok Tunnel...
echo ========================================================
echo.

cd /d "%~dp0backend"

echo [1/2] Starting Flask server on port 5000...
start "Law Firm Backend Server" ..\.venv\Scripts\python.exe app.py

timeout /t 3 /nobreak >nul

echo [2/2] Starting ngrok tunnel for public client access...
start "Ngrok Tunnel" ngrok http 5000

timeout /t 3 /nobreak >nul

powershell -NoProfile -Command ^
  "try { $t = (Invoke-RestMethod -Uri http://127.0.0.1:4040/api/tunnels).tunnels[0].public_url; Write-Host '`n========================================================' -ForegroundColor Green; Write-Host '  Client Testing Link: ' -NoNewline -ForegroundColor Cyan; Write-Host $t -ForegroundColor Yellow; Write-Host '  Local Link:          http://localhost:5000' -ForegroundColor Gray; Write-Host '========================================================`n' -ForegroundColor Green; } catch { Write-Host 'Ngrok tunnel is starting up...' }"

echo.
echo Leave this window and the opened windows open while the client is testing.
echo Press any key to stop all services...
pause >nul

echo Stopping services...
taskkill /f /im ngrok.exe >nul 2>&1
echo Done.  
