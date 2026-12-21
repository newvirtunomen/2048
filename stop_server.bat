@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo stop > "%~dp0watchdog.stop"
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*2048-ai-spectator*watchdog.pyw*' -or $_.CommandLine -like '*2048-ai-spectator*server.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo 2048 后台守护服务已暂停（如需恢复请运行 start_server.bat；如需彻底移除定时自启可执行：schtasks /Delete /F /TN Game2048Watchdog）
