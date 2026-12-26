#!/usr/bin/env python3
"""Stop local 2048 server.py (so Game2048Watchdog respawns it) and verify /api/health."""
import json
import subprocess
import sys
import time
import urllib.request

ps = (
    "Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" "
    "| Where-Object { $_.CommandLine -like '*2048-ai-spectator*server.py*' } "
    "| ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
)
subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
for _ in range(15):
    time.sleep(0.8)
    try:
        with urllib.request.urlopen("http://127.0.0.1:8248/api/health", timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("ok"):
                print(json.dumps(data))
                sys.exit(0)
    except Exception:
        pass
print("Local server health check failed", file=sys.stderr)
sys.exit(1)
