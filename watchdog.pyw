#!/usr/bin/env python3
""" Cross-platform single-instance silent watchdog for the 2048 server.
Checks /api/health every 5s (bypassing any system proxy) and auto-restarts server.py on crash or hang.
"""

import datetime
import json
import os
import subprocess
import sys
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_SCRIPT = os.path.join(BASE_DIR, "server.py")
LOCK_PATH = os.path.join(BASE_DIR, "watchdog.lock")
STOP_FLAG = os.path.join(BASE_DIR, "watchdog.stop")
WD_LOG = os.path.join(BASE_DIR, "watchdog.log")
MAX_WD_LOG = 512 * 1024

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8248
BIND = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
HEALTH_URL = f"http://127.0.0.1:{PORT}/api/health"

# Bypass system HTTP proxies so local Clash/V2Ray never intercepts 127.0.0.1 health probes
DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def wd_log(msg):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}\n"
    try:
        if os.path.exists(WD_LOG) and os.path.getsize(WD_LOG) > MAX_WD_LOG:
            try:
                os.replace(WD_LOG, WD_LOG + ".1")
            except OSError:
                pass
        with open(WD_LOG, "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass


def acquire_single_instance_lock():
    fh = open(LOCK_PATH, "a+", encoding="utf-8")
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.seek(0)
        fh.truncate()
        fh.write(str(os.getpid()))
        fh.flush()
        return fh
    except OSError:
        fh.close()
        return None


def is_server_healthy():
    try:
        with DIRECT_OPENER.open(HEALTH_URL, timeout=3.0) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return bool(data and data.get("ok"))
    except Exception:
        return False


def resolve_python_exe():
    exe = sys.executable
    if os.name == "nt" and exe.lower().endswith("python.exe"):
        pw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pw):
            return pw
    return exe


def spawn_server():
    py_exe = resolve_python_exe()
    kwargs = {
        "cwd": BASE_DIR,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    proc = subprocess.Popen([py_exe, SERVER_SCRIPT, str(PORT), BIND], **kwargs)
    wd_log(f"Spawned server.py (pid={proc.pid}, bind={BIND}:{PORT})")
    return proc


def stop_proc(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def main():
    if os.path.exists(STOP_FLAG):
        return

    lock_fh = acquire_single_instance_lock()
    if lock_fh is None:
        # Another watchdog instance is already guarding server.py
        return

    wd_log(f"Watchdog started (pid={os.getpid()}, target=http://{BIND}:{PORT})")
    child = None
    fail_streak = 0

    try:
        while True:
            if os.path.exists(STOP_FLAG):
                wd_log("Stop flag detected; shutting down child and exiting watchdog.")
                stop_proc(child)
                break

            if is_server_healthy():
                fail_streak = 0
            else:
                fail_streak += 1
                # Spawn immediately if nothing running yet, or after 2 consecutive failed probes if hung
                if child is None or child.poll() is not None or fail_streak >= 2:
                    if child is not None and child.poll() is None:
                        wd_log("Server unresponsive for 2 health checks; restarting child.")
                        stop_proc(child)
                    child = spawn_server()
                    fail_streak = 0
                    # Give server up to 3s to bind before next check
                    for _ in range(6):
                        time.sleep(0.5)
                        if is_server_healthy():
                            break

            time.sleep(5.0)
    finally:
        try:
            lock_fh.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
