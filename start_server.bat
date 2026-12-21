@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "watchdog.stop" del /f /q "watchdog.stop"
schtasks /Run /TN Game2048Watchdog >nul 2>&1
if errorlevel 1 (
  start "" "C:\Users\sheny\AppData\Local\Programs\Python\Python312\pythonw.exe" "%~dp0watchdog.pyw" 8248 127.0.0.1
)
echo 2048 后台自愈守护服务已启动（http://127.0.0.1:8248/）
