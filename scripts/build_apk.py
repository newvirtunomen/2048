#!/usr/bin/env python3
"""
2048 Arena — Reproducible Android APK Builder (Capacitor + Gradle)
Auto-discovers JDK 21 and Android SDK, syncs web assets, writes android/local.properties,
runs Gradle assembleDebug, verifies APK structure, and copies the APK to the project root.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANDROID_DIR = os.path.join(ROOT, "android")
APK_SOURCE = os.path.join(ANDROID_DIR, "app", "build", "outputs", "apk", "debug", "app-debug.apk")
APK_OUTPUT = os.path.join(ROOT, "2048-Arena-v13.5-debug.apk")


def find_java_home():
    env_java = os.environ.get("JAVA_HOME", "").strip()
    if env_java and os.path.isfile(os.path.join(env_java, "bin", "java.exe" if os.name == "nt" else "java")):
        return env_java
    patterns = [
        r"C:\Program Files\Microsoft\jdk-21*",
        r"C:\Program Files\Eclipse Adoptium\jdk-21*",
        r"C:\Program Files\Java\jdk-21*",
        r"C:\Program Files\Android\Android Studio\jbr",
    ]
    for pat in patterns:
        matches = sorted(glob.glob(pat), reverse=True)
        for m in matches:
            if os.path.isfile(os.path.join(m, "bin", "java.exe")):
                return m
    return ""


def find_android_cli():
    candidates = [
        shutil.which("android"),
        os.path.join(os.path.expanduser("~"), "AppData", "AndroidCLI", "android.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "AndroidCLI", "android.exe"),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return ""


def find_android_sdk(android_cli):
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        val = os.environ.get(var, "").strip()
        if val and os.path.isdir(val):
            return val
    if android_cli:
        try:
            out = subprocess.check_output([android_cli, "info"], text=True, stderr=subprocess.STDOUT, timeout=20)
            for line in out.splitlines():
                m = re.search(r"(?:SDK|sdk)[^:]*:\s*(.+)", line)
                if m:
                    cand = m.group(1).strip().strip('"').strip("'")
                    if cand and os.path.isdir(cand):
                        return cand
        except Exception:
            pass
    default_win = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk")
    if default_win and os.path.isdir(default_win):
        return default_win
    return ""


def detect_proxy_jvm_args():
    """Read Windows/OS system proxy (e.g. WinINET / HTTP_PROXY) and return JVM/Gradle proxy flags."""
    proxies = urllib.request.getproxies()
    flags = []
    seen = set()
    for scheme in ("http", "https"):
        raw = proxies.get(scheme) or proxies.get("all") or proxies.get("http")
        if not raw:
            continue
        if "://" not in raw:
            raw = f"http://{raw}"
        parsed = urllib.parse.urlparse(raw)
        if parsed.hostname and parsed.port:
            key = (scheme, parsed.hostname, parsed.port)
            if key not in seen:
                seen.add(key)
                flags.append(f"-D{scheme}.proxyHost={parsed.hostname}")
                flags.append(f"-D{scheme}.proxyPort={parsed.port}")
    if not flags:
        flags.append("-Djava.net.useSystemProxies=true")
    return flags


def write_local_properties(sdk_dir):
    props_path = os.path.join(ANDROID_DIR, "local.properties")
    escaped = sdk_dir.replace("\\", "\\\\").replace(":", "\\:")
    with open(props_path, "w", encoding="utf-8") as f:
        f.write(f"sdk.dir={escaped}\n")
    print(f"[build_apk] Wrote {props_path} -> {sdk_dir}")


def run_step(cmd, cwd, env):
    print(f"[build_apk] Running: {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=cwd, env=env)
    if proc.returncode != 0:
        sys.exit(proc.returncode)


def main():
    java_home = find_java_home()
    if not java_home:
        print("[build_apk] ERROR: JDK 21 not found. Set JAVA_HOME or install Microsoft OpenJDK 21.", file=sys.stderr)
        sys.exit(1)

    android_cli = find_android_cli()
    sdk_dir = find_android_sdk(android_cli)
    if not sdk_dir:
        print("[build_apk] ERROR: Android SDK directory not found. Run `android sdk install platforms/android-35 build-tools/35.0.0 platform-tools` first.", file=sys.stderr)
        sys.exit(1)

    env = os.environ.copy()
    env["JAVA_HOME"] = java_home
    env["ANDROID_HOME"] = sdk_dir
    env["ANDROID_SDK_ROOT"] = sdk_dir
    env["PATH"] = os.path.join(java_home, "bin") + os.pathsep + env.get("PATH", "")

    print(f"[build_apk] JAVA_HOME   = {java_home}")
    print(f"[build_apk] ANDROID_SDK = {sdk_dir}")

    # 1. Rebuild clean web bundle + sync Capacitor assets
    run_step(["node", os.path.join(ROOT, "scripts", "build_android_assets.mjs")], cwd=ROOT, env=env)
    cap_bin = os.path.join(ROOT, "node_modules", ".bin", "cap.cmd" if os.name == "nt" else "cap")
    run_step([cap_bin, "sync", "android"], cwd=ROOT, env=env)

    # 2. Write android/local.properties
    write_local_properties(sdk_dir)

    # 3. Compile Debug APK with Gradle Wrapper (honoring Windows/OS proxy if configured)
    proxy_flags = detect_proxy_jvm_args()
    existing_opts = env.get("GRADLE_OPTS", "").strip()
    env["GRADLE_OPTS"] = (existing_opts + " " + " ".join(proxy_flags)).strip()
    print(f"[build_apk] GRADLE_OPTS = {env['GRADLE_OPTS']}")
    gradlew = os.path.join(ANDROID_DIR, "gradlew.bat" if os.name == "nt" else "gradlew")
    gradle_cmd = [gradlew, "assembleDebug", "--no-daemon"] + proxy_flags
    run_step(gradle_cmd, cwd=ANDROID_DIR, env=env)

    if not os.path.isfile(APK_SOURCE):
        print(f"[build_apk] ERROR: Expected APK not found at {APK_SOURCE}", file=sys.stderr)
        sys.exit(1)

    # 4. Copy & validate APK integrity
    shutil.copy2(APK_SOURCE, APK_OUTPUT)
    size_bytes = os.path.getsize(APK_OUTPUT)
    with zipfile.ZipFile(APK_OUTPUT, "r") as zf:
        names = set(zf.namelist())
        required = [
            "AndroidManifest.xml",
            "classes.dex",
            "assets/public/index.html",
            "assets/public/js/i18n.js",
            "assets/public/js/core.js",
        ]
        missing = [r for r in required if r not in names]
        if missing:
            print(f"[build_apk] ERROR: APK missing required entries: {missing}", file=sys.stderr)
            sys.exit(1)
        total_entries = len(names)

    print(f"[build_apk] SUCCESS! Built {APK_OUTPUT}")
    print(f"[build_apk] Size: {size_bytes:,} bytes ({size_bytes / (1024 * 1024):.2f} MB), Entries: {total_entries}")


if __name__ == "__main__":
    main()
