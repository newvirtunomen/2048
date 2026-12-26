#!/usr/bin/env python3
"""Lightweight static + JSON leaderboard & PIN-sync server for 2048 (Python stdlib only)."""

import datetime
import gzip
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from db import GameDatabase
import moderation
import bots

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = GameDatabase(os.path.join(BASE_DIR, "game2048.db"))
BOT_ARENA = bots.BotArenaManager()
LB_FILE = os.path.join(BASE_DIR, "leaderboard.json")
LB_SPEEDDEATH_FILE = os.path.join(BASE_DIR, "leaderboard_speeddeath.json")
LB_DAILY_FILE = os.path.join(BASE_DIR, "leaderboard_daily.json")
LB_WEEKLY_FILE = os.path.join(BASE_DIR, "leaderboard_weekly.json")
LB_BLITZ_FILE = os.path.join(BASE_DIR, "leaderboard_blitz.json")
PROFILE_FILE = os.path.join(BASE_DIR, "profiles.json")
FEEDBACK_FILE = os.path.join(BASE_DIR, "feedback.json")
FRIEND_MSG_FILE = os.path.join(BASE_DIR, "friend_messages.json")
PLAZA_FILE = os.path.join(BASE_DIR, "plaza_messages.json")
SUPPORT_FILE = os.path.join(BASE_DIR, "support_sessions.json")
ENV_FILE = os.path.join(BASE_DIR, ".env")
LOG_FILE = os.path.join(BASE_DIR, "server.log")
MAX_LOG_BYTES = 2 * 1024 * 1024
MAX_ENTRIES = 50
MILESTONE_KEYS = ["256", "512", "1024", "2048", "4096", "8192"]
LOCK = threading.Lock()
LOG_LOCK = threading.Lock()
CHAT_RATE = {}
API_RATE = {}
CACHED_TG_CHAT_ID = ""
LIVE_GAMES = {}
LIVE_ROOM_TTL = 40.0
LIVE_VIEWER_TTL = 12.0
MAX_LIVE_ROOMS = 120
PVP_ROOMS = {}
PVP_ROOM_TTL = 120.0
MAX_PVP_ROOMS = 80
APP_VERSION = "v16.0"
APP_VERSION_NAME = "16.0.0"
APP_VERSION_CODE = 160
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
APK_LATEST_FILE = os.path.join(DOWNLOADS_DIR, "2048-Arena-latest.apk")
APK_RELEASE_META_FILE = os.path.join(DOWNLOADS_DIR, "app_release.json")
APK_HASH_CACHE = {"key": None, "sha256": ""}
AUTH_LOCKOUT = {}
AUTH_MAX_FAILS = 5
AUTH_LOCKOUT_SEC = 900
RECENT_LB_NONCES = {}
PVP_DISCONNECT_TIMEOUT = 25.0
STARTED_AT = time.time()

DEFAULT_APP_RELEASE_NOTES = {
    "zh": "v14.0 正式发行版：五模块全新大厅、独立 Web Worker AI 实验室（固定种子评测/UCB1 MCTS）、PBKDF2+会话令牌安全加固、UGC 举报屏蔽与安卓返回键适配。",
    "zh-TW": "v14.0 正式發行版：五模組全新大廳、獨立 Web Worker AI 實驗室、PBKDF2+會話權杖安全加固、UGC 檢舉封鎖與安卓返回鍵適配。",
    "en": "v14.0 Release: 5-module UI, Web Worker AI Lab (seeded benchmarks & UCB1 MCTS), PBKDF2 + session tokens, UGC report/block, colorblind & instant animation modes, Android back-button support.",
    "ja": "v14.0 正式版：5モジュールUI、Web Worker AIラボ、PBKDF2＋セッショントークン認証、通報・ブロック機能、色覚補助、Android戻るボタン対応。",
    "ko": "v14.0 정식판: 5모듈 UI, Web Worker AI 랩, PBKDF2+세션 토큰 보안 강화, 신고/차단 기능, 색각 보조 및 Android 뒤로가기 지원.",
    "es": "v14.0 Oficial: UI de 5 módulos, Laboratorio IA en Web Worker, seguridad PBKDF2 + tokens de sesión, reportes/bloqueos UGC, modo daltónico y botón Atrás en Android.",
}


def get_app_release_info():
    """Return signed Android APK release metadata for in-app automatic update checks."""
    meta = load_json(APK_RELEASE_META_FILE, {})
    if not isinstance(meta, dict):
        meta = {}
    apk_exists = os.path.isfile(APK_LATEST_FILE)
    apk_size = 0
    apk_sha256 = str(meta.get("apkSha256") or "")
    if apk_exists:
        try:
            st = os.stat(APK_LATEST_FILE)
            apk_size = int(st.st_size)
            cache_key = (st.st_mtime_ns, apk_size)
            with LOCK:
                if APK_HASH_CACHE["key"] == cache_key and APK_HASH_CACHE["sha256"]:
                    apk_sha256 = APK_HASH_CACHE["sha256"]
                else:
                    h = hashlib.sha256()
                    with open(APK_LATEST_FILE, "rb") as f:
                        for chunk in iter(lambda: f.read(65536), b""):
                            h.update(chunk)
                    apk_sha256 = h.hexdigest()
                    APK_HASH_CACHE["key"] = cache_key
                    APK_HASH_CACHE["sha256"] = apk_sha256
        except OSError:
            apk_exists = False
            apk_size = 0
            apk_sha256 = ""
    else:
        apk_sha256 = ""

    raw_notes = meta.get("releaseNotes")
    notes = raw_notes if isinstance(raw_notes, dict) and raw_notes else DEFAULT_APP_RELEASE_NOTES
    try:
        ver_code = int(meta.get("versionCode") or APP_VERSION_CODE)
    except (TypeError, ValueError):
        ver_code = APP_VERSION_CODE
    return {
        "ok": True,
        "appId": str(meta.get("appId") or "net.terrieradder.game2048"),
        "version": str(meta.get("version") or APP_VERSION),
        "versionName": str(meta.get("versionName") or APP_VERSION_NAME),
        "versionCode": ver_code,
        "apkAvailable": apk_exists,
        "apkFile": "2048-Arena-latest.apk",
        "downloadUrl": "/downloads/2048-Arena-latest.apk",
        "apkSize": apk_size,
        "apkSha256": apk_sha256,
        "builtAt": str(meta.get("builtAt") or ""),
        "releaseNotes": notes,
    }

BLOCKED_HTTP_FILES = {
    "server.py", "db.py", "moderation.py", "bots.py", "sensitive_words.txt",
    "watchdog.pyw", "watchdog.py", "test_telegram.py",
    "start_server.bat", "stop_server.bat",
    ".env", ".env.example", "profiles.json", "feedback.json",
    "leaderboard.json", "leaderboard_speeddeath.json", "leaderboard_daily.json", "leaderboard_weekly.json", "leaderboard_blitz.json", "friend_messages.json", "plaza_messages.json",
    "support_sessions.json", "game2048.db", "game2048.db-wal", "game2048.db-shm",
    "server.log", "server.log.1", "watchdog.log", "watchdog.lock", "watchdog.stop",
}

GLM_ENDPOINT = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
SUPPORT_SYSTEM_PROMPT = (
    "你是「2048 Arena」游戏平台的官方智能客服，语气友好简洁、回答准确（尽量控制在 150 字以内）。"
    "你熟悉本游戏的全部功能：\n"
    "1. 模式：经典模式（4×4，开局可选关闭辅助纯手打冲榜，或开启辅助自由畅玩）、每日同种子挑战（14天打卡日历与30天历史日榜）、限时冲刺（60s独立限时榜/180s）、极速死局（最少步数死局榜）、大师模式（3×3/5×5/6×6）、障碍模式、残局模式（8大官方关卡含黑洞与百搭残局+社区工坊）、自定义模式，以及创意工坊 18 大扩展玩法（万能百搭、磁力聚合、量子跃迁、幸运金块、连锁充能、引力黑洞、Roguelike 24遗物、道具模式 12大道具、双棋盘、重力、目标、AI/真人1v1联机对战、Fibonacci斐波那契、三维3×3×3、迷雾盲棋、狂热连击、镜像反转、冰霜裂变）。\n"
    "2. 账号与安全：支持游客零门槛直接游玩，或使用「昵称 + 4~16 位口令/密码」登录（PBKDF2-SHA256 慢哈希 + 会话令牌保护），跨设备同步最高分、头像、称号与统计，支持数据一键导出与永久注销；支持 6 国语言（简中/繁中/英/日/韩/西）切换。\n"
    "3. 排行榜与 AI 实验室：五大榜单仅纯手打对局可提交，经服务端防作弊校验；内置独立 Web Worker AI 实验室，支持 Expectimax、MCTS(UCB1)、Greedy、Random 固定种子可复现评测与残局概率分析。\n"
    "4. 社区与无障碍：支持 15 套皮肤、色觉障碍辅助配色、高对比度、无动画/快慢速动画、5 套音效包与主音量调节；社区广场、残局工坊与私聊内置「举报」与「拉黑」安全机制。\n"
    "5. 隐私与联系：隐私政策见 /privacy，服务条款见 /terms；如需联系作者本人、反馈 Bug 或申诉，请引导玩家切换到顶部「真人客服 / 反馈」标签直接发消息，或联系 newvirtunomen@gmail.com。\n"
)


def is_public_plaza_enabled():
    file_cfg = load_env_config()
    raw = os.environ.get("ENABLE_PUBLIC_PLAZA")
    if raw is None:
        raw = file_cfg.get("ENABLE_PUBLIC_PLAZA", "1")
    return str(raw).strip().lower() not in ("0", "false", "no", "off")


def load_env_config():
    cfg = {}
    if os.path.exists(ENV_FILE):
        try:
            with open(ENV_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip().strip('"').strip("'")
        except Exception:
            pass
    return cfg


def get_glm_config():
    file_cfg = load_env_config()
    api_key = os.environ.get("GLM_API_KEY") or file_cfg.get("GLM_API_KEY") or ""
    model = os.environ.get("GLM_MODEL") or file_cfg.get("GLM_MODEL") or "glm-4-flash"
    return api_key.strip(), model.strip()


def get_telegram_config():
    file_cfg = load_env_config()
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN") or file_cfg.get("TELEGRAM_BOT_TOKEN") or ""
    chat_id = os.environ.get("TELEGRAM_CHAT_ID") or file_cfg.get("TELEGRAM_CHAT_ID") or ""
    proxy = os.environ.get("TELEGRAM_PROXY") or file_cfg.get("TELEGRAM_PROXY") or ""
    return bot_token.strip(), chat_id.strip(), proxy.strip()


def get_support_upstream_url():
    file_cfg = load_env_config()
    url = (os.environ.get("SUPPORT_UPSTREAM_URL") or file_cfg.get("SUPPORT_UPSTREAM_URL") or "").strip().rstrip("/")
    return url


def proxy_support_upstream(method, path_with_query, body_obj=None):
    upstream = get_support_upstream_url()
    if not upstream:
        return None
    target_url = f"{upstream}{path_with_query}"
    data = json.dumps(body_obj, ensure_ascii=False).encode("utf-8") if body_obj is not None else None
    headers = {"Accept": "application/json", "Origin": upstream}
    if data is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(target_url, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener()
    with opener.open(req, timeout=10) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return resp.status, json.loads(raw)


def get_telegram_poll_enabled():
    file_cfg = load_env_config()
    raw = os.environ.get("TELEGRAM_POLL_REPLIES")
    if raw is None:
        raw = file_cfg.get("TELEGRAM_POLL_REPLIES", "1")
    return str(raw).strip().lower() not in ("0", "false", "no", "off")


def get_or_init_admin_token():
    file_cfg = load_env_config()
    tok = (os.environ.get("ADMIN_TOKEN") or file_cfg.get("ADMIN_TOKEN") or "").strip()
    if tok:
        return tok
    tok = secrets.token_hex(16)
    try:
        with open(ENV_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n# 管理后台鉴权令牌（仅限服务端保存，切勿泄露给客户端）\nADMIN_TOKEN={tok}\n")
    except OSError:
        pass
    return tok


def load_support_store_locked():
    raw = load_json(SUPPORT_FILE, {})
    if not isinstance(raw, dict):
        raw = {}
    return {
        "sessions": raw.get("sessions") if isinstance(raw.get("sessions"), dict) else {},
        "tgMsgMap": raw.get("tgMsgMap") if isinstance(raw.get("tgMsgMap"), dict) else {},
        "lastSessionId": str(raw.get("lastSessionId") or ""),
        "tgUpdateOffset": int(raw.get("tgUpdateOffset") or 0),
    }


def save_support_store_locked(store):
    # Cap sessions & tgMsgMap so file stays compact
    sessions = store.get("sessions") or {}
    if len(sessions) > 80:
        ordered = sorted(sessions.items(), key=lambda kv: kv[1].get("updatedTs", 0))
        for sid, _ in ordered[:len(sessions) - 80]:
            sessions.pop(sid, None)
    tg_map = store.get("tgMsgMap") or {}
    if len(tg_map) > 200:
        keys = list(tg_map.keys())
        for k in keys[:len(keys) - 200]:
            tg_map.pop(k, None)
    save_json(SUPPORT_FILE, store)


def tg_send_message(bot_token, opener, chat_id, text, reply_to_message_id=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }
    if reply_to_message_id:
        payload["reply_to_message_id"] = reply_to_message_id
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def push_support_to_telegram(session_id, name, category, text, msg_time):
    bot_token, chat_id, proxy_url = get_telegram_config()
    if not bot_token or bot_token.startswith("你的"):
        return
    opener = build_tg_opener(proxy_url)
    try:
        target_chat_id = chat_id if (chat_id and not chat_id.startswith("你的")) else discover_telegram_chat_id(bot_token, opener)
        if not target_chat_id:
            write_log("[Telegram] Missing TELEGRAM_CHAT_ID for human support message.")
            return
        body_text = (
            f"💬 2048 真人客服 / 反馈 [#{session_id}]\n"
            f"━━━━━━━━━━━━━━\n"
            f"• 玩家：{name}\n"
            f"• 类型：{category}\n"
            f"• 时间：{msg_time}\n\n"
            f"{text}\n\n"
            f"↩️ 在 Telegram 直接「回复」本条消息即可实时发给该玩家"
        )
        res_data = tg_send_message(bot_token, opener, target_chat_id, body_text)
        if res_data.get("ok"):
            tg_mid = (res_data.get("result") or {}).get("message_id")
            if tg_mid is not None:
                with LOCK:
                    store = load_support_store_locked()
                    store["tgMsgMap"][str(tg_mid)] = session_id
                    store["lastSessionId"] = session_id
                    save_support_store_locked(store)
            write_log(f"[Telegram] Forwarded support #{session_id} (tg_mid={tg_mid})")
    except Exception as exc:
        safe_err = str(exc).replace(bot_token, "***")
        write_log(f"[Telegram] Failed to forward support #{session_id}: {safe_err}")


def telegram_reply_poller():
    write_log("[Telegram] Human support reply poller thread started.")
    while True:
        try:
            if not get_telegram_poll_enabled():
                time.sleep(10.0)
                continue
            bot_token, chat_id, proxy_url = get_telegram_config()
            if not bot_token or bot_token.startswith("你的") or not chat_id or chat_id.startswith("你的"):
                time.sleep(10.0)
                continue
            opener = build_tg_opener(proxy_url)
            with LOCK:
                store = load_support_store_locked()
                offset = store["tgUpdateOffset"]
            url = f"https://api.telegram.org/bot{bot_token}/getUpdates?timeout=5&offset={offset}&allowed_updates=%5B%22message%22%5D"
            req = urllib.request.Request(url, method="GET")
            with opener.open(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if not data.get("ok"):
                time.sleep(5.0)
                continue
            updates = data.get("result") or []
            if not updates:
                time.sleep(1.5)
                continue

            max_uid = offset
            for upd in updates:
                uid = int(upd.get("update_id", 0))
                if uid + 1 > max_uid:
                    max_uid = uid + 1
                msg = upd.get("message")
                if not isinstance(msg, dict):
                    continue
                sender_chat_id = str((msg.get("chat") or {}).get("id") or "")
                if sender_chat_id != str(chat_id):
                    continue
                reply_text = str(msg.get("text") or msg.get("caption") or "").strip()
                if not reply_text or reply_text.startswith("/"):
                    continue

                target_sid = ""
                replied = msg.get("reply_to_message")
                with LOCK:
                    store = load_support_store_locked()
                    if isinstance(replied, dict):
                        rmid = str(replied.get("message_id") or "")
                        target_sid = store["tgMsgMap"].get(rmid, "")
                        if not target_sid:
                            rtxt = str(replied.get("text") or replied.get("caption") or "")
                            if "[#" in rtxt and "]" in rtxt:
                                cand = rtxt.split("[#", 1)[1].split("]", 1)[0].strip()[:24]
                                if cand:
                                    target_sid = cand
                                    if cand not in store["sessions"]:
                                        store["sessions"][cand] = {
                                            "name": "玩家",
                                            "messages": [],
                                            "updatedTs": time.time(),
                                        }
                    if not target_sid:
                        target_sid = store.get("lastSessionId", "")

                    if target_sid and target_sid in store["sessions"]:
                        sess = store["sessions"][target_sid]
                        now_str = datetime.datetime.now().strftime("%m-%d %H:%M")
                        sess.setdefault("messages", []).append({
                            "id": uuid.uuid4().hex[:10],
                            "from": "agent",
                            "senderName": "作者（真人客服）",
                            "text": reply_text[:600],
                            "time": now_str,
                        })
                        sess["messages"] = sess["messages"][-50:]
                        sess["updatedTs"] = time.time()
                        store["tgUpdateOffset"] = max_uid
                        save_support_store_locked(store)
                        player_name = sess.get("name", "玩家")
                    else:
                        store["tgUpdateOffset"] = max_uid
                        save_support_store_locked(store)
                        player_name = ""

                if target_sid and player_name:
                    try:
                        tg_send_message(
                            bot_token,
                            opener,
                            chat_id,
                            f"✅ 已回复给玩家「{player_name}」[#{target_sid}]",
                            reply_to_message_id=msg.get("message_id"),
                        )
                    except Exception:
                        pass
                else:
                    try:
                        tg_send_message(
                            bot_token,
                            opener,
                            chat_id,
                            "ℹ️ 当前暂无待回复的玩家客服会话，等玩家在游戏内发来消息后直接回复即可。",
                            reply_to_message_id=msg.get("message_id"),
                        )
                    except Exception:
                        pass

            with LOCK:
                store = load_support_store_locked()
                if max_uid > store["tgUpdateOffset"]:
                    store["tgUpdateOffset"] = max_uid
                    save_support_store_locked(store)
        except Exception as exc:
            tok = get_telegram_config()[0]
            safe_err = str(exc).replace(tok, "***") if tok else str(exc)
            write_log(f"[Telegram] Reply poller error: {safe_err}")
            time.sleep(6.0)


def build_tg_opener(proxy_url):
    if proxy_url:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
        )
    # Default opener respects system/OS proxy settings automatically on Windows
    return urllib.request.build_opener()


def discover_telegram_chat_id(bot_token, opener):
    global CACHED_TG_CHAT_ID
    if CACHED_TG_CHAT_ID:
        return CACHED_TG_CHAT_ID
    url = f"https://api.telegram.org/bot{bot_token}/getUpdates?limit=10"
    req = urllib.request.Request(url, method="GET")
    with opener.open(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    results = data.get("result") or []
    for upd in reversed(results):
        for key in ("message", "edited_message", "channel_post", "my_chat_member"):
            obj = upd.get(key)
            if isinstance(obj, dict) and isinstance(obj.get("chat"), dict):
                cid = obj["chat"].get("id")
                if cid is not None:
                    CACHED_TG_CHAT_ID = str(cid)
                    write_log(f"[Telegram] Auto-discovered TELEGRAM_CHAT_ID={CACHED_TG_CHAT_ID}")
                    return CACHED_TG_CHAT_ID
    return ""


def push_feedback_to_telegram(item):
    bot_token, chat_id, proxy_url = get_telegram_config()
    if not bot_token or bot_token.startswith("你的"):
        return
    opener = build_tg_opener(proxy_url)
    try:
        target_chat_id = chat_id if (chat_id and not chat_id.startswith("你的")) else discover_telegram_chat_id(bot_token, opener)
        if not target_chat_id:
            write_log("[Telegram] TELEGRAM_CHAT_ID is empty and no recent /start message found in getUpdates.")
            return

        contact_str = item.get("contact") or "未填写"
        text = (
            f"📩 2048 收到新玩家反馈\n"
            f"━━━━━━━━━━━━━━\n"
            f"• 类型：{item.get('category', '建议')}\n"
            f"• 称呼/联系：{contact_str}\n"
            f"• 时间：{item.get('date', '')}\n"
            f"• 编号：#{item.get('id', '')}\n\n"
            f"💬 内容：\n{item.get('message', '')}"
        )
        body = json.dumps({
            "chat_id": target_chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }, ensure_ascii=False).encode("utf-8")
        send_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        req = urllib.request.Request(
            send_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=12) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
        if res_data.get("ok"):
            write_log(f"[Telegram] Pushed feedback #{item.get('id')} to chat {target_chat_id}")
        else:
            write_log(f"[Telegram] API returned ok=false for feedback #{item.get('id')}")
    except Exception as exc:
        safe_err = str(exc).replace(bot_token, "***")
        write_log(f"[Telegram] Failed to push feedback #{item.get('id')}: {safe_err}")


def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_log(line):
    msg = f"{line}\n"
    with LOG_LOCK:
        try:
            if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > MAX_LOG_BYTES:
                bak = LOG_FILE + ".1"
                try:
                    os.replace(LOG_FILE, bak)
                except OSError:
                    pass
            with open(LOG_FILE, "a", encoding="utf-8") as lf:
                lf.write(msg)
        except OSError:
            pass
        try:
            if sys.stdout is not None:
                sys.stdout.write(msg)
                sys.stdout.flush()
        except OSError:
            pass


def save_json(path, data):
    tmp = f"{path}.{uuid.uuid4().hex[:6]}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        last_err = None
        for attempt in range(4):
            try:
                os.replace(tmp, path)
                return
            except PermissionError as e:
                last_err = e
                time.sleep(0.03 * (attempt + 1))
        if last_err:
            raise last_err
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def hash_pin_legacy(pin, salt):
    return hashlib.sha256(f"{salt}:{pin}".encode("utf-8")).hexdigest()


def hash_pin(pin, salt, iterations=120000):
    dk = hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), str(salt).encode("utf-8"), iterations)
    return f"pbkdf2${iterations}${dk.hex()}"


def verify_profile_pin(prof, pin):
    """Constant-time PIN/passphrase verification with transparent PBKDF2 upgrade flag."""
    if not isinstance(prof, dict) or not pin:
        return False, False
    stored = str(prof.get("pinHash") or "")
    salt = str(prof.get("salt") or "")
    if not stored:
        return False, False
    if stored.startswith("pbkdf2$"):
        parts = stored.split("$")
        if len(parts) != 3:
            return False, False
        try:
            iters = max(10000, min(600000, int(parts[1])))
        except ValueError:
            return False, False
        cand = hash_pin(pin, salt, iterations=iters)
        return hmac.compare_digest(cand, stored), False
    # Legacy single-round SHA-256 fallback (marks profile for immediate transparent PBKDF2 rehash)
    cand_legacy = hash_pin_legacy(pin, salt)
    if hmac.compare_digest(cand_legacy, stored):
        return True, True
    return False, False


RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_recovery_code():
    raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def normalize_recovery_code(code):
    return re.sub(r"[^A-Z0-9]", "", str(code or "").upper())


def set_profile_recovery_code(prof):
    code = generate_recovery_code()
    salt = secrets.token_hex(12)
    prof["recoverySalt"] = salt
    prof["recoveryHash"] = hash_pin(normalize_recovery_code(code), salt)
    return code


def verify_profile_recovery_code(prof, code):
    if not isinstance(prof, dict):
        return False
    stored = str(prof.get("recoveryHash") or "")
    salt = str(prof.get("recoverySalt") or "")
    norm = normalize_recovery_code(code)
    if not stored or not salt or len(norm) != 8:
        return False
    if not stored.startswith("pbkdf2$"):
        return False
    parts = stored.split("$")
    if len(parts) != 3:
        return False
    try:
        iters = max(10000, min(600000, int(parts[1])))
    except ValueError:
        return False
    cand = hash_pin(norm, salt, iterations=iters)
    return hmac.compare_digest(cand, stored)


def is_valid_passphrase(pin):
    s = str(pin or "").strip()
    return 4 <= len(s) <= 16 and not any(ch.isspace() or ord(ch) < 32 for ch in s)


def hash_session_token(raw_token):
    return hashlib.sha256(str(raw_token or "").encode("utf-8")).hexdigest()


def check_account_lockout_locked(user_key):
    now = time.time()
    rec = AUTH_LOCKOUT.get(user_key)
    if not rec:
        return False, 0
    locked_until = float(rec.get("until", 0))
    if locked_until > now:
        return True, int(locked_until - now)
    if now - float(rec.get("lastFail", 0)) > AUTH_LOCKOUT_SEC:
        AUTH_LOCKOUT.pop(user_key, None)
    return False, 0


def record_auth_failure_locked(user_key, ip=""):
    now = time.time()
    rec = AUTH_LOCKOUT.get(user_key)
    if not rec or now - float(rec.get("lastFail", 0)) > AUTH_LOCKOUT_SEC:
        rec = {"fails": 0, "until": 0.0, "lastFail": now}
    rec["fails"] = int(rec.get("fails", 0)) + 1
    rec["lastFail"] = now
    if rec["fails"] >= AUTH_MAX_FAILS:
        rec["until"] = now + AUTH_LOCKOUT_SEC
        DB.record_security_event("auth_lockout", actor=user_key, ip=ip, detail=f"{rec['fails']} failed attempts; locked {AUTH_LOCKOUT_SEC}s")
    AUTH_LOCKOUT[user_key] = rec
    return rec["fails"], max(0, int(rec["until"] - now))


def clear_auth_failures_locked(user_key):
    AUTH_LOCKOUT.pop(user_key, None)


def issue_session_token_for_user(user_key):
    raw_tok = secrets.token_urlsafe(32)
    DB.create_session(hash_session_token(raw_tok), user_key)
    return raw_tok


def validate_leaderboard_plausibility(board, score, max_tile, moves):
    """Server-side mathematical plausibility guard against forged leaderboard submissions."""
    if max_tile < 2 or max_tile > 131072 or (max_tile & (max_tile - 1)) != 0:
        return False, "最高方块数值不合法（必须为 2 至 131072 之间的 2 的幂次）"
    if board == "speeddeath":
        if moves < 14 or moves > 200 or score < 0 or score > 4000:
            return False, "极速死局数据超出合理范围"
        return True, ""
    if score <= 0 or score > 4000000 or moves < 0 or moves > 200000:
        return False, "分数或步数超出合法范围"
    # Theoretical minimum moves to forge high tiles on 4x4 (very generous lower bound to avoid false positives)
    min_moves_map = {512: 40, 1024: 100, 2048: 220, 4096: 500, 8192: 1100, 16384: 2400, 32768: 5000}
    for tile_thr, min_mv in min_moves_map.items():
        if max_tile >= tile_thr and moves < min_mv:
            return False, f"达成 {max_tile} 的步数 ({moves}) 低于数学合理下限"
    # Upper bound on score vs moves & max_tile
    if moves > 0 and score > max(8000, moves * max_tile * 2):
        return False, "得分与步数/最大方块比例异常"
    if board == "blitz" and (moves > 650 or score > 150000):
        return False, "60 秒限时冲刺成绩超出物理操作上限"
    return True, ""


def update_all_leaderboards_locked(old_key, action="rename", new_name=None, avatar=None, title=None):
    """Keep all 5 leaderboards (normal, speeddeath, blitz, daily, weekly) atomically synchronized."""
    for lb_file in (LB_FILE, LB_SPEEDDEATH_FILE, LB_BLITZ_FILE):
        entries = load_json(lb_file, [])
        if not isinstance(entries, list):
            continue
        changed = False
        if action == "delete":
            kept = [e for e in entries if not (isinstance(e, dict) and str(e.get("name", "")).lower() == old_key)]
            if len(kept) != len(entries):
                save_json(lb_file, kept)
        else:
            for e in entries:
                if isinstance(e, dict) and str(e.get("name", "")).lower() == old_key:
                    if new_name is not None:
                        e["name"] = new_name
                        changed = True
                    if avatar is not None:
                        e["avatar"] = avatar
                        changed = True
                    if title is not None:
                        e["title"] = title
                        changed = True
            if changed:
                save_json(lb_file, entries)
    for map_file in (LB_DAILY_FILE, LB_WEEKLY_FILE):
        bucket_map = load_json(map_file, {})
        if not isinstance(bucket_map, dict):
            continue
        m_changed = False
        for bk, b_entries in list(bucket_map.items()):
            if not isinstance(b_entries, list):
                continue
            if action == "delete":
                kept = [e for e in b_entries if not (isinstance(e, dict) and str(e.get("name", "")).lower() == old_key)]
                if len(kept) != len(b_entries):
                    bucket_map[bk] = kept
                    m_changed = True
            else:
                for e in b_entries:
                    if isinstance(e, dict) and str(e.get("name", "")).lower() == old_key:
                        if new_name is not None:
                            e["name"] = new_name
                            m_changed = True
                        if avatar is not None:
                            e["avatar"] = avatar
                            m_changed = True
                        if title is not None:
                            e["title"] = title
                            m_changed = True
        if m_changed:
            save_json(map_file, bucket_map)


def update_pvp_elo_locked(p1_name, p2_name, winner_slot):
    """Update lightweight Elo rating (base 1200, K=24) for signed-in PvP players."""
    profiles = load_json(PROFILE_FILE, {})
    if not isinstance(profiles, dict):
        return None
    k1 = str(p1_name or "").strip().lower()
    k2 = str(p2_name or "").strip().lower()
    if not k1 or not k2 or k1 == k2:
        return None
    prof1 = profiles.get(k1)
    prof2 = profiles.get(k2)
    r1 = int((prof1 or {}).get("elo", 1200))
    r2 = int((prof2 or {}).get("elo", 1200))
    e1 = 1.0 / (1.0 + 10.0 ** ((r2 - r1) / 400.0))
    e2 = 1.0 - e1
    s1 = 1.0 if winner_slot == "p1" else (0.5 if winner_slot == "draw" else 0.0)
    s2 = 1.0 - s1
    n1 = max(100, round(r1 + 24 * (s1 - e1)))
    n2 = max(100, round(r2 + 24 * (s2 - e2)))
    changed = False
    if isinstance(prof1, dict):
        prof1["elo"] = n1
        if winner_slot == "p1":
            prof1["pvpWins"] = int(prof1.get("pvpWins", 0)) + 1
        elif winner_slot == "p2":
            prof1["pvpLosses"] = int(prof1.get("pvpLosses", 0)) + 1
        else:
            prof1["pvpDraws"] = int(prof1.get("pvpDraws", 0)) + 1
        profiles[k1] = prof1
        changed = True
    if isinstance(prof2, dict):
        prof2["elo"] = n2
        if winner_slot == "p2":
            prof2["pvpWins"] = int(prof2.get("pvpWins", 0)) + 1
        elif winner_slot == "p1":
            prof2["pvpLosses"] = int(prof2.get("pvpLosses", 0)) + 1
        else:
            prof2["pvpDraws"] = int(prof2.get("pvpDraws", 0)) + 1
        profiles[k2] = prof2
        changed = True
    if changed:
        save_json(PROFILE_FILE, profiles)
    return {"p1": n1, "p2": n2, "delta1": n1 - r1, "delta2": n2 - r2}


def normalize_analytics(raw):
    raw = raw if isinstance(raw, dict) else {}
    ms_raw = raw.get("milestones") if isinstance(raw.get("milestones"), dict) else {}
    milestones = {}
    for k in MILESTONE_KEYS:
        try:
            milestones[k] = max(0, int(ms_raw.get(k, 0)))
        except (TypeError, ValueError):
            milestones[k] = 0
    def safe_int(v):
        try:
            return max(0, int(v))
        except (TypeError, ValueError):
            return 0
    return {
        "games": safe_int(raw.get("games", 0)),
        "totalScore": safe_int(raw.get("totalScore", 0)),
        "totalMoves": safe_int(raw.get("totalMoves", 0)),
        "milestones": milestones,
    }


def merge_profile_data(cloud, incoming):
    c_an = normalize_analytics(cloud.get("analytics"))
    i_an = normalize_analytics(incoming.get("analytics"))
    merged_ms = {k: max(c_an["milestones"][k], i_an["milestones"][k]) for k in MILESTONE_KEYS}
    return {
        "bestScore": max(int(cloud.get("bestScore", 0)), int(incoming.get("bestScore", 0))),
        "bestTile": max(int(cloud.get("bestTile", 2)), int(incoming.get("bestTile", 2))),
        "analytics": {
            "games": max(c_an["games"], i_an["games"]),
            "totalScore": max(c_an["totalScore"], i_an["totalScore"]),
            "totalMoves": max(c_an["totalMoves"], i_an["totalMoves"]),
            "milestones": merged_ms,
        },
        "updatedAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


class GameHandler(SimpleHTTPRequestHandler):
    timeout = 15

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def _get_trusted_cors_origin(self):
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return ""
        low = origin.lower()
        if low in ("https://localhost", "http://localhost", "capacitor://localhost", "ionic://localhost"):
            return origin
        try:
            u = urlparse(origin)
            host = (u.hostname or "").lower()
            if host in ("localhost", "127.0.0.1") and u.scheme in ("http", "https", "capacitor"):
                return origin
        except Exception:
            pass
        return ""

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        cors_origin = self._get_trusted_cors_origin()
        if cors_origin:
            self.send_header("Access-Control-Allow-Origin", cors_origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, HEAD, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Admin-Token, X-Session-Token")
            self.send_header("Vary", "Origin")
        super().end_headers()

    def get_client_ip(self):
        return self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]

    def check_rate_limit(self, bucket, limit_per_min):
        ip = self.get_client_ip()
        key = f"{bucket}:{ip}"
        now = time.time()
        with LOCK:
            if len(API_RATE) > 500:
                stale = [k for k, arr in API_RATE.items() if not arr or now - arr[-1] >= 60]
                for k in stale:
                    API_RATE.pop(k, None)
            recent = [t for t in API_RATE.get(key, []) if now - t < 60]
            if len(recent) >= limit_per_min:
                return False
            recent.append(now)
            API_RATE[key] = recent
            return True

    def is_csrf_origin_valid(self):
        origin = (self.headers.get("Origin") or "").strip()
        if not origin or origin == "null":
            return True
        try:
            o_host = (urlparse(origin).netloc or "").lower()
            req_host = (self.headers.get("Host") or "").lower()
            if not o_host or not req_host:
                return True
            if o_host == req_host:
                return True
            # Allow Capacitor/Android WebView native shell trusted origins
            if self._get_trusted_cors_origin():
                return True
            # Allow localhost/127.0.0.1 equivalence in local development
            o_name = o_host.split(":")[0]
            r_name = req_host.split(":")[0]
            if o_name in ("127.0.0.1", "localhost") and r_name in ("127.0.0.1", "localhost"):
                return True
            return False
        except Exception:
            return False

    def send_json(self, code, payload):
        try:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            ae = (self.headers.get("Accept-Encoding") or "").lower()
            use_gz = "gzip" in ae and len(body) > 1024
            if use_gz:
                body = gzip.compress(body, compresslevel=5)
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            if use_gz:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, socket.timeout, OSError):
            pass

    _STATIC_CACHE = {}
    _STATIC_CACHE_LOCK = threading.Lock()

    def send_gzip_static(self, file_path, content_type, cache_control="no-cache", head_only=False):
        try:
            st = os.stat(file_path)
            sig = (st.st_mtime_ns, st.st_size)
            with self._STATIC_CACHE_LOCK:
                entry = self._STATIC_CACHE.get(file_path)
                if entry is None or entry[0] != sig:
                    with open(file_path, "rb") as f:
                        raw = f.read()
                    etag = f'W/"{st.st_mtime_ns:x}-{st.st_size:x}"'
                    gz = gzip.compress(raw, compresslevel=6) if len(raw) > 512 else None
                    entry = (sig, etag, raw, gz)
                    self._STATIC_CACHE[file_path] = entry
            _, etag, raw, gz = entry
            inm = (self.headers.get("If-None-Match") or "").strip()
            inm_tags = [t.strip() for t in inm.split(",")] if inm else []
            etag_strong = etag[2:] if etag.startswith("W/") else etag
            inm_strong = [(t[2:] if t.startswith("W/") else t) for t in inm_tags]
            if inm == "*" or etag in inm_tags or etag_strong in inm_strong:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", cache_control)
                self.end_headers()
                return
            ae = (self.headers.get("Accept-Encoding") or "").lower()
            use_gz = "gzip" in ae and gz is not None
            body = gz if use_gz else raw
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("ETag", etag)
            if use_gz:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache_control)
            self.end_headers()
            if not head_only:
                self.wfile.write(body)
        except FileNotFoundError:
            self.send_error(404, "Not Found")
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, socket.timeout, OSError):
            pass

    def send_gzip_html(self, file_path, head_only=False):
        self.send_gzip_static(file_path, "text/html; charset=utf-8", "no-cache", head_only=head_only)

    def read_json_body(self, max_bytes=16384):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > max_bytes:
            return None
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _is_blocked_http_path(self, parsed_path):
        clean_path = parsed_path.lstrip("/")
        basename = os.path.basename(parsed_path.rstrip("/"))
        return (
            basename in BLOCKED_HTTP_FILES
            or basename in ("package.json", "package-lock.json", "capacitor.config.json", "keystore.properties")
            or basename.startswith(".")
            or basename.endswith(".tmp")
            or basename.endswith(".py")
            or basename.endswith(".pyw")
            or basename.endswith(".db")
            or basename.endswith(".keystore")
            or basename.endswith(".jks")
            or basename.endswith(".aab")
            or basename.endswith(".apk")
            or clean_path.startswith("tests/")
            or clean_path.startswith("android/")
            or clean_path.startswith("dist/")
            or clean_path.startswith("node_modules/")
            or clean_path.startswith("scripts/")
            or clean_path.startswith("downloads/")
            or clean_path.startswith("backups/")
            or clean_path.startswith("docs/")
            or clean_path.startswith("store_assets/")
            or clean_path.startswith("__pycache__/")
        )

    def _get_request_session_token(self, payload=None):
        hdr = (self.headers.get("X-Session-Token") or "").strip()
        if hdr:
            return hdr
        if isinstance(payload, dict):
            return str(payload.get("sessionToken") or "").strip()
        return ""

    def _authenticate_account_locked(self, profiles, payload, name_field="name"):
        """Authenticate via Session Token (preferred) OR legacy/new passphrase with PBKDF2 & lockout guard.
        Returns (ok, status_code, error_msg, user_key, prof).
        """
        raw_tok = self._get_request_session_token(payload)
        if raw_tok:
            tok_user = DB.lookup_session(hash_session_token(raw_tok))
            if tok_user and tok_user in profiles:
                req_name = str((payload or {}).get(name_field, "")).strip().lower()
                if not req_name or req_name == tok_user:
                    return True, 200, "", tok_user, profiles[tok_user]
            return False, 401, "登录会话已过期，请重新登录", "", None

        raw_name = str((payload or {}).get(name_field, "")).strip()[:16]
        pin = str((payload or {}).get("pin", "")).strip()
        if not raw_name or not is_valid_passphrase(pin):
            return False, 401, "请先使用「昵称 + 4~16 位口令」登录", "", None

        key = raw_name.lower()
        locked, wait_sec = check_account_lockout_locked(key)
        if locked:
            return False, 429, f"口令错误次数过多，该账号已临时锁定（请 {max(1, wait_sec // 60)} 分钟后再试）", key, None

        prof = profiles.get(key)
        if not prof:
            return False, 403, "账号不存在或口令校验失败", key, None

        ok, needs_upgrade = verify_profile_pin(prof, pin)
        if not ok:
            record_auth_failure_locked(key, self.get_client_ip())
            return False, 403, "账号口令校验失败，请重新登录", key, None

        clear_auth_failures_locked(key)
        if needs_upgrade:
            new_salt = secrets.token_hex(12)
            prof["salt"] = new_salt
            prof["pinHash"] = hash_pin(pin, new_salt)
            profiles[key] = prof
            save_json(PROFILE_FILE, profiles)
        return True, 200, "", key, prof

    def _serve_apk_download(self, head_only=False):
        if not os.path.isfile(APK_LATEST_FILE):
            self.send_error(404, "Android APK release not published yet")
            return
        try:
            st = os.stat(APK_LATEST_FILE)
            etag = f'W/"{st.st_size:x}-{st.st_mtime_ns:x}"'
            inm = (self.headers.get("If-None-Match") or "").strip()
            inm_tags = [t.strip() for t in inm.split(",")] if inm else []
            etag_strong = etag[2:] if etag.startswith("W/") else etag
            inm_strong = [(t[2:] if t.startswith("W/") else t) for t in inm_tags]
            if inm == "*" or etag in inm_tags or etag_strong in inm_strong:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/vnd.android.package-archive")
            self.send_header("Content-Disposition", 'attachment; filename="2048-Arena-latest.apk"')
            self.send_header("Content-Length", str(st.st_size))
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            if not head_only:
                with open(APK_LATEST_FILE, "rb") as f:
                    while True:
                        chunk = f.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, socket.timeout, OSError):
            pass

    def _serve_static_or_guard(self, parsed, head_only=False):
        if parsed.path == "/downloads/2048-Arena-latest.apk":
            self._serve_apk_download(head_only=head_only)
            return True
        if parsed.path in ("/", "/index.html"):
            self.send_gzip_html(os.path.join(BASE_DIR, "index.html"), head_only=head_only)
            return True
        if parsed.path in ("/admin", "/admin.html"):
            admin_path = os.path.join(BASE_DIR, "admin.html")
            if os.path.exists(admin_path):
                self.send_gzip_html(admin_path, head_only=head_only)
            else:
                self.send_error(404, "Admin dashboard not found")
            return True
        if parsed.path in ("/privacy", "/privacy.html"):
            p_path = os.path.join(BASE_DIR, "privacy.html")
            if os.path.isfile(p_path):
                self.send_gzip_html(p_path, head_only=head_only)
                return True
        if parsed.path in ("/terms", "/terms.html"):
            t_path = os.path.join(BASE_DIR, "terms.html")
            if os.path.isfile(t_path):
                self.send_gzip_html(t_path, head_only=head_only)
                return True
        if parsed.path in ("/license", "/LICENSE"):
            lic_path = os.path.join(BASE_DIR, "LICENSE")
            if os.path.isfile(lic_path):
                self.send_gzip_static(lic_path, "text/plain; charset=utf-8", "public, max-age=86400", head_only=head_only)
                return True
        if parsed.path.startswith("/css/") and parsed.path.endswith(".css"):
            css_name = os.path.basename(parsed.path)
            css_path = os.path.join(BASE_DIR, "css", css_name)
            if os.path.isfile(css_path) and parsed.path == f"/css/{css_name}":
                cc = "public, max-age=31536000, immutable" if "v=" in parsed.query else "no-cache"
                self.send_gzip_static(css_path, "text/css; charset=utf-8", cc, head_only=head_only)
                return True
        if parsed.path.startswith("/js/") and parsed.path.endswith(".js"):
            js_name = os.path.basename(parsed.path)
            js_path = os.path.join(BASE_DIR, "js", js_name)
            if os.path.isfile(js_path) and parsed.path == f"/js/{js_name}":
                cc = "public, max-age=31536000, immutable" if "v=" in parsed.query else "no-cache"
                self.send_gzip_static(js_path, "application/javascript; charset=utf-8", cc, head_only=head_only)
                return True
        if parsed.path == "/sw.js":
            sw_path = os.path.join(BASE_DIR, "sw.js")
            if os.path.isfile(sw_path):
                self.send_gzip_static(sw_path, "application/javascript; charset=utf-8", "no-cache", head_only=head_only)
                return True
        if parsed.path == "/manifest.json":
            mf_path = os.path.join(BASE_DIR, "manifest.json")
            if os.path.isfile(mf_path):
                self.send_gzip_static(mf_path, "application/manifest+json; charset=utf-8", "public, max-age=3600", head_only=head_only)
                return True
        if parsed.path in ("/icon-192.png", "/icon-512.png"):
            png_path = os.path.join(BASE_DIR, parsed.path.lstrip("/"))
            if os.path.isfile(png_path):
                self.send_gzip_static(png_path, "image/png", "public, max-age=86400", head_only=head_only)
                return True
        if parsed.path == "/wechat-tip.jpg":
            qr_path = os.path.join(BASE_DIR, "wechat-tip.jpg")
            if os.path.isfile(qr_path):
                self.send_gzip_static(qr_path, "image/jpeg", "public, max-age=86400", head_only=head_only)
                return True
        if parsed.path == "/icon.svg":
            ic_path = os.path.join(BASE_DIR, "icon.svg")
            if os.path.isfile(ic_path):
                self.send_gzip_static(ic_path, "image/svg+xml", "public, max-age=86400", head_only=head_only)
                return True
        if self._is_blocked_http_path(parsed.path):
            self.send_error(403, "Forbidden")
            return True
        return False

    def do_OPTIONS(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/") and self._get_trusted_cors_origin():
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_error(403, "Forbidden")

    def do_HEAD(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if parsed.path.startswith("/api/"):
            self.send_response(405)
            self.send_header("Allow", "GET, POST")
            self.end_headers()
            return
        if self._serve_static_or_guard(parsed, head_only=True):
            return
        try:
            super().do_HEAD()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, socket.timeout, OSError):
            pass

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self.send_json(200, {
                "ok": True,
                "version": APP_VERSION,
                "uptimeSec": int(time.time() - STARTED_AT),
            })
            return

        if parsed.path == "/api/app/version":
            self.send_json(200, get_app_release_info())
            return

        if parsed.path == "/api/leaderboard":
            qs = parse_qs(parsed.query)
            board = (qs.get("board", ["normal"])[0] or "normal").strip()
            if board == "daily":
                today_key = datetime.datetime.now().strftime("%Y-%m-%d")
                req_day = (qs.get("day", [""])[0] or "").strip()
                day_key = req_day if re.fullmatch(r"\d{4}-\d{2}-\d{2}", req_day) else today_key
                with LOCK:
                    daily_map = load_json(LB_DAILY_FILE, {})
                    if not isinstance(daily_map, dict):
                        daily_map = {}
                    entries = daily_map.get(day_key, [])
                    if not isinstance(entries, list):
                        entries = []
                    avail = sorted(set(list(daily_map.keys()) + [today_key]), reverse=True)[:30]
                self.send_json(200, {
                    "ok": True,
                    "mode": "online",
                    "board": "daily",
                    "dayKey": day_key,
                    "todayKey": today_key,
                    "availableDays": avail,
                    "entries": entries,
                })
                return
            if board == "weekly":
                iso = datetime.datetime.now().isocalendar()
                cur_week = f"{iso[0]}-W{iso[1]:02d}"
                req_week = (qs.get("week", [""])[0] or "").strip()[:10]
                week_key = req_week if re.fullmatch(r"\d{4}-W\d{2}", req_week) else cur_week
                with LOCK:
                    wk_map = load_json(LB_WEEKLY_FILE, {})
                    if not isinstance(wk_map, dict):
                        wk_map = {}
                    entries = wk_map.get(week_key, [])
                    if not isinstance(entries, list):
                        entries = []
                    avail = sorted(set(list(wk_map.keys()) + [cur_week]), reverse=True)[:12]
                self.send_json(200, {
                    "ok": True,
                    "mode": "online",
                    "board": "weekly",
                    "weekKey": week_key,
                    "currentWeek": cur_week,
                    "availableWeeks": avail,
                    "entries": entries,
                })
                return
            target_file = LB_SPEEDDEATH_FILE if board == "speeddeath" else (LB_BLITZ_FILE if board == "blitz" else LB_FILE)
            with LOCK:
                entries = load_json(target_file, [])
                if not isinstance(entries, list):
                    entries = []
            self.send_json(200, {"ok": True, "mode": "online", "board": board, "entries": entries})
            return

        if parsed.path == "/api/live/rooms":
            self.handle_live_rooms_get()
            return

        if parsed.path == "/api/live/room":
            qs = parse_qs(parsed.query)
            room_id = (qs.get("roomId", [""])[0] or "").strip()[:32]
            viewer_id = (qs.get("viewerId", [""])[0] or "").strip()[:32]
            self.handle_live_room_get(room_id, viewer_id)
            return

        if parsed.path == "/api/support/messages":
            qs = parse_qs(parsed.query)
            sid = (qs.get("sessionId", [""])[0] or "").strip()[:24]
            self.handle_support_messages_get(sid)
            return

        if parsed.path == "/api/avatars":
            self.handle_avatars_get()
            return

        if parsed.path == "/api/profile/public":
            qs = parse_qs(parsed.query)
            req_name = (qs.get("name", [""])[0] or "").strip()[:16]
            self.handle_profile_public_get(req_name)
            return

        if parsed.path == "/api/players/search":
            qs = parse_qs(parsed.query)
            q = (qs.get("q", [""])[0] or "").strip()[:16]
            self.handle_players_search_get(q)
            return

        if parsed.path == "/api/workshop":
            qs = parse_qs(parsed.query)
            sort_by = (qs.get("sort", ["new"])[0] or "new").strip().lower()
            self.send_json(200, {"ok": True, "levels": DB.list_workshop_levels(40, sort=sort_by)})
            return

        if parsed.path == "/api/plaza":
            self.handle_plaza_get(parsed)
            return

        if parsed.path == "/api/pvp/rankings":
            self.handle_pvp_rankings_get()
            return

        if parsed.path == "/api/admin/analytics":
            self.handle_admin_analytics_get(parsed)
            return

        if parsed.path == "/api/admin/moderation":
            self.handle_admin_moderation_get(parsed)
            return

        if parsed.path == "/api/admin/reports":
            self.handle_admin_reports_get(parsed)
            return

        if parsed.path == "/api/admin/health":
            self.handle_admin_health_get(parsed)
            return

        if self._serve_static_or_guard(parsed, head_only=False):
            return
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, socket.timeout, OSError):
            pass

    def do_POST(self):
        if not self.is_csrf_origin_valid():
            self.send_json(403, {"ok": False, "error": "Invalid Origin"})
            return
        path = self.path.split("?", 1)[0]
        if path == "/api/leaderboard":
            if not self.check_rate_limit("lb", 20):
                self.send_json(429, {"ok": False, "error": "请求过于频繁，请稍后再试"})
                return
            self.handle_leaderboard_post()
        elif path == "/api/sync":
            if not self.check_rate_limit("sync", 40):
                self.send_json(429, {"ok": False, "error": "同步过于频繁，请稍后再试"})
                return
            self.handle_sync_post()
        elif path == "/api/profile/rename":
            if not self.check_rate_limit("rename", 10):
                self.send_json(429, {"ok": False, "error": "改名过于频繁，请稍后再试"})
                return
            self.handle_profile_rename_post()
        elif path == "/api/profile/avatar":
            if not self.check_rate_limit("avatar", 20):
                self.send_json(429, {"ok": False, "error": "更换头像过于频繁，请稍后再试"})
                return
            self.handle_profile_avatar_post()
        elif path == "/api/profile/title":
            if not self.check_rate_limit("title", 20):
                self.send_json(429, {"ok": False, "error": "更换称号过于频繁，请稍后再试"})
                return
            self.handle_profile_title_post()
        elif path == "/api/profile/delete":
            if not self.check_rate_limit("delete_acct", 6):
                self.send_json(429, {"ok": False, "error": "操作过于频繁，请稍后再试"})
                return
            self.handle_profile_delete_post()
        elif path == "/api/profile/export":
            if not self.check_rate_limit("export_acct", 6):
                self.send_json(429, {"ok": False, "error": "导出过于频繁，请稍后再试"})
                return
            self.handle_profile_export_post()
        elif path == "/api/profile/change_pin":
            if not self.check_rate_limit("change_pin", 8):
                self.send_json(429, {"ok": False, "error": "修改口令过于频繁，请稍后再试"})
                return
            self.handle_profile_change_pin_post()
        elif path == "/api/profile/recovery_code":
            if not self.check_rate_limit("recovery_gen", 8):
                self.send_json(429, {"ok": False, "error": "生成恢复码过于频繁，请稍后再试"})
                return
            self.handle_profile_recovery_code_post()
        elif path == "/api/profile/recover_pin":
            if not self.check_rate_limit("recover_pin", 8):
                self.send_json(429, {"ok": False, "error": "找回尝试过于频繁，请稍后再试"})
                return
            self.handle_profile_recover_pin_post()
        elif path == "/api/auth/logout":
            self.handle_auth_logout_post()
        elif path == "/api/ugc/report":
            if not self.check_rate_limit("ugc_report", 12):
                self.send_json(429, {"ok": False, "error": "举报过于频繁，请稍后再试"})
                return
            self.handle_ugc_report_post()
        elif path == "/api/user/block":
            if not self.check_rate_limit("user_block", 30):
                self.send_json(429, {"ok": False, "error": "操作过于频繁，请稍后再试"})
                return
            self.handle_user_block_post()
        elif path == "/api/feedback":
            if not self.check_rate_limit("fb", 12):
                self.send_json(429, {"ok": False, "error": "提交过于频繁，请稍后再试"})
                return
            self.handle_feedback_post()
        elif path == "/api/chat":
            self.handle_chat_post()
        elif path == "/api/friends":
            if not self.check_rate_limit("friends", 60):
                self.send_json(429, {"ok": False, "error": "操作过于频繁，请稍后再试"})
                return
            self.handle_friends_post()
        elif path == "/api/friend_chat":
            if not self.check_rate_limit("fchat", 80):
                self.send_json(429, {"ok": False, "error": "消息太快啦，请稍后再试"})
                return
            self.handle_friend_chat_post()
        elif path == "/api/live/push":
            self.handle_live_push_post()
        elif path == "/api/live/cheer":
            if not self.check_rate_limit("cheer", 40):
                self.send_json(429, {"ok": False, "error": "喝彩太快啦，请稍后再试"})
                return
            self.handle_live_cheer_post()
        elif path == "/api/support/send":
            if not self.check_rate_limit("support", 20):
                self.send_json(429, {"ok": False, "error": "发送太快啦，请稍后再试"})
                return
            self.handle_support_send_post()
        elif path == "/api/telemetry/event":
            if not self.check_rate_limit("telemetry", 180):
                self.send_json(429, {"ok": False, "error": "Rate limited"})
                return
            self.handle_telemetry_event_post()
        elif path == "/api/telemetry/error":
            if not self.check_rate_limit("errlog", 30):
                self.send_json(429, {"ok": False, "error": "Rate limited"})
                return
            self.handle_telemetry_error_post()
        elif path == "/api/workshop":
            if not self.check_rate_limit("workshop", 10):
                self.send_json(429, {"ok": False, "error": "发布过于频繁，请稍后再试"})
                return
            self.handle_workshop_create_post()
        elif path == "/api/workshop/stat":
            if not self.check_rate_limit("ws_stat", 60):
                self.send_json(429, {"ok": False, "error": "Rate limited"})
                return
            self.handle_workshop_stat_post()
        elif path == "/api/workshop/like":
            if not self.check_rate_limit("ws_like", 30):
                self.send_json(429, {"ok": False, "error": "点赞过于频繁，请稍后再试"})
                return
            self.handle_workshop_like_post()
        elif path == "/api/plaza":
            if not self.check_rate_limit("plaza", 12):
                self.send_json(429, {"ok": False, "error": "发言过于频繁，请稍后再试"})
                return
            self.handle_plaza_post()
        elif path == "/api/plaza/like":
            if not self.check_rate_limit("plaza_like", 30):
                self.send_json(429, {"ok": False, "error": "点赞过于频繁，请稍后再试"})
                return
            self.handle_plaza_like_post()
        elif path == "/api/pvp/create":
            if not self.check_rate_limit("pvp_create", 25):
                self.send_json(429, {"ok": False, "error": "创建房间太频繁，请稍后再试"})
                return
            self.handle_pvp_create_post()
        elif path == "/api/pvp/join":
            if not self.check_rate_limit("pvp_join", 30):
                self.send_json(429, {"ok": False, "error": "加入太频繁，请稍后再试"})
                return
            self.handle_pvp_join_post()
        elif path == "/api/pvp/sync":
            self.handle_pvp_sync_post()
        elif path == "/api/admin/moderation":
            self.handle_admin_moderation_post()
        elif path == "/api/admin/reports/resolve":
            self.handle_admin_report_resolve_post()
        elif path == "/api/admin/prune":
            self.handle_admin_prune_post()
        else:
            self.send_json(404, {"ok": False, "error": "Not found"})

    def handle_leaderboard_post(self):
        try:
            payload = self.read_json_body(max_bytes=98304)
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return

        if payload.get("manual") is not True:
            self.send_json(403, {"ok": False, "error": "仅限纯手动对局可上榜"})
            return

        board = str(payload.get("board", "normal")).strip()
        is_speeddeath = board == "speeddeath"
        is_daily = board == "daily"
        is_weekly = board == "weekly"
        is_blitz = board == "blitz"
        raw_name = str(payload.get("name", "")).strip() or "匿名玩家"
        ok_name, name, err_name = moderation.validate_nickname(raw_name)
        if not ok_name:
            self.send_json(400, {"ok": False, "error": err_name})
            return
        raw_avatar = str(payload.get("avatar", "")).strip()
        ok_av, avatar_val, _ = moderation.validate_avatar(raw_avatar)
        if not ok_av:
            avatar_val = "tile2048"
        ok_ti, title_val, _ = moderation.validate_title_id(str(payload.get("title", "")))
        if not ok_ti:
            title_val = ""
        try:
            score = int(payload.get("score", 0))
            max_tile = int(payload.get("maxTile", 2))
            moves = int(payload.get("moves", 0))
        except (TypeError, ValueError):
            self.send_json(400, {"ok": False, "error": "Invalid numeric fields"})
            return

        if is_speeddeath:
            if payload.get("gameOver") is not True:
                self.send_json(400, {"ok": False, "error": "极速死局需真正走入死局后方可提交"})
                return
            if moves < 14 or score < 0 or max_tile < 2:
                self.send_json(400, {"ok": False, "error": "步数数据异常（4x4 棋盘死局至少 14 步）"})
                return
        else:
            if score <= 0 or max_tile < 2 or moves < 0:
                self.send_json(400, {"ok": False, "error": "Score must be positive"})
                return

        ok_plaus, err_plaus = validate_leaderboard_plausibility(board, score, max_tile, moves)
        if not ok_plaus:
            DB.record_security_event("lb_anomaly", actor=name, ip=self.get_client_ip(), detail=f"board={board} score={score} max={max_tile} moves={moves}: {err_plaus}")
            self.send_json(400, {"ok": False, "error": err_plaus})
            return

        run_nonce = str(payload.get("runNonce", "")).strip()[:40]
        if run_nonce:
            now_ts = time.time()
            with LOCK:
                if len(RECENT_LB_NONCES) > 1000:
                    stale_n = [k for k, ts in RECENT_LB_NONCES.items() if now_ts - ts > 1800]
                    for k in stale_n:
                        RECENT_LB_NONCES.pop(k, None)
                nonce_key = f"{board}:{run_nonce}"
                if nonce_key in RECENT_LB_NONCES:
                    self.send_json(409, {"ok": False, "error": "该对局成绩已提交过，请勿重复提交"})
                    return
                RECENT_LB_NONCES[nonce_key] = now_ts

        entry = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "avatar": avatar_val,
            "title": title_val,
            "score": score,
            "maxTile": max_tile,
            "moves": moves,
            "date": datetime.datetime.now().strftime("%m-%d %H:%M"),
        }

        def _upsert_daily_locked(day_key, item):
            daily_map = load_json(LB_DAILY_FILE, {})
            if not isinstance(daily_map, dict):
                daily_map = {}
            d_entries = daily_map.get(day_key, [])
            if not isinstance(d_entries, list):
                d_entries = []
            nm_lower = str(item.get("name", "")).strip().lower()
            replaced = False
            kept = []
            best_item = item
            for old in d_entries:
                if isinstance(old, dict) and str(old.get("name", "")).strip().lower() == nm_lower:
                    old_key = (int(old.get("score", 0)), int(old.get("maxTile", 0)))
                    new_key = (int(item.get("score", 0)), int(item.get("maxTile", 0)))
                    if old_key >= new_key:
                        best_item = old
                    replaced = True
                else:
                    kept.append(old)
            kept.append(best_item)
            kept.sort(key=lambda e: (-int(e.get("score", 0)), -int(e.get("maxTile", 0))))
            kept = kept[:MAX_ENTRIES]
            daily_map[day_key] = kept
            for old_k in sorted(daily_map.keys())[:-30]:
                daily_map.pop(old_k, None)
            save_json(LB_DAILY_FILE, daily_map)
            d_rank = next((i + 1 for i, e in enumerate(kept) if str(e.get("name", "")).strip().lower() == nm_lower), None)
            return kept, d_rank, best_item

        def _upsert_weekly_locked(week_key, item):
            wk_map = load_json(LB_WEEKLY_FILE, {})
            if not isinstance(wk_map, dict):
                wk_map = {}
            w_entries = wk_map.get(week_key, [])
            if not isinstance(w_entries, list):
                w_entries = []
            nm_lower = str(item.get("name", "")).strip().lower()
            kept = []
            best_item = item
            for old in w_entries:
                if isinstance(old, dict) and str(old.get("name", "")).strip().lower() == nm_lower:
                    if (int(old.get("score", 0)), int(old.get("maxTile", 0))) >= (int(item.get("score", 0)), int(item.get("maxTile", 0))):
                        best_item = old
                else:
                    kept.append(old)
            kept.append(best_item)
            kept.sort(key=lambda e: (-int(e.get("score", 0)), -int(e.get("maxTile", 0))))
            kept = kept[:MAX_ENTRIES]
            wk_map[week_key] = kept
            for old_k in sorted(wk_map.keys())[:-12]:
                wk_map.pop(old_k, None)
            save_json(LB_WEEKLY_FILE, wk_map)
            w_rank = next((i + 1 for i, e in enumerate(kept) if str(e.get("name", "")).strip().lower() == nm_lower), None)
            return kept, w_rank, best_item

        today_key = datetime.datetime.now().strftime("%Y-%m-%d")
        iso_now = datetime.datetime.now().isocalendar()
        week_key = f"{iso_now[0]}-W{iso_now[1]:02d}"

        if is_daily:
            with LOCK:
                entries, rank, saved_entry = _upsert_daily_locked(today_key, entry)
                _upsert_weekly_locked(week_key, dict(entry))
            self.send_json(200, {"ok": True, "mode": "online", "board": "daily", "dayKey": today_key, "rank": rank, "entry": saved_entry, "entries": entries})
            return

        if is_weekly:
            with LOCK:
                entries, rank, saved_entry = _upsert_weekly_locked(week_key, entry)
            self.send_json(200, {"ok": True, "mode": "online", "board": "weekly", "weekKey": week_key, "rank": rank, "entry": saved_entry, "entries": entries})
            return

        target_file = LB_SPEEDDEATH_FILE if is_speeddeath else (LB_BLITZ_FILE if is_blitz else LB_FILE)
        with LOCK:
            entries = load_json(target_file, [])
            if not isinstance(entries, list):
                entries = []
            entries.append(entry)
            if is_speeddeath:
                entries.sort(key=lambda e: (int(e.get("moves", 999999)), int(e.get("score", 999999))))
            else:
                entries.sort(key=lambda e: (-int(e.get("score", 0)), -int(e.get("maxTile", 0))))
            entries = entries[:MAX_ENTRIES]
            save_json(target_file, entries)
            rank = next((i + 1 for i, e in enumerate(entries) if e["id"] == entry["id"]), None)
            # Also auto-sync today's classic/normal match into today's daily & weekly season boards!
            if not is_speeddeath and not is_blitz:
                _upsert_daily_locked(today_key, dict(entry))
                _upsert_weekly_locked(week_key, dict(entry))

        self.send_json(200, {"ok": True, "mode": "online", "board": board, "rank": rank, "entry": entry, "entries": entries})

    def handle_sync_post(self):
        try:
            payload = self.read_json_body(max_bytes=98304)
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        raw_name = str(payload.get("name", "")).strip()
        pin = str(payload.get("pin", "")).strip()
        raw_tok = self._get_request_session_token(payload)
        auth_mode = str(payload.get("authMode", "auto")).strip().lower()
        if auth_mode not in ("auto", "login", "register"):
            auth_mode = "auto"

        req_avatar = payload.get("avatar")
        avatar_to_set = None
        if req_avatar is not None and str(req_avatar).strip():
            ok_av, clean_av, err_av = moderation.validate_avatar(str(req_avatar))
            if not ok_av:
                self.send_json(400, {"ok": False, "error": err_av})
                return
            avatar_to_set = clean_av

        try:
            incoming = {
                "bestScore": max(0, int(payload.get("bestScore", 0))),
                "bestTile": max(2, int(payload.get("bestTile", 2))),
                "analytics": normalize_analytics(payload.get("analytics")),
            }
        except (TypeError, ValueError):
            self.send_json(400, {"ok": False, "error": "数据格式无效"})
            return

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}

            # Session-token sync path (preferred: no raw PIN needed)
            if raw_tok and not pin:
                tok_user = DB.lookup_session(hash_session_token(raw_tok))
                if not tok_user or tok_user not in profiles:
                    self.send_json(401, {"ok": False, "error": "登录会话已过期，请重新登录"})
                    return
                existing = profiles[tok_user]
                merged = merge_profile_data(existing.get("data", {}), incoming)
                existing["data"] = merged
                if not existing.get("avatar"):
                    existing["avatar"] = avatar_to_set or "tile2048"
                elif avatar_to_set and avatar_to_set != "tile2048" and existing.get("avatar") == "tile2048":
                    existing["avatar"] = avatar_to_set
                profiles[tok_user] = existing
                save_json(PROFILE_FILE, profiles)
                self.send_json(200, {
                    "ok": True,
                    "created": False,
                    "name": existing.get("name", tok_user),
                    "avatar": existing.get("avatar", "tile2048"),
                    "title": existing.get("title", ""),
                    "elo": int(existing.get("elo", 1200)),
                    "hasRecoveryCode": bool(existing.get("recoveryHash")),
                    "data": merged,
                    "blockedUsers": DB.list_blocked_users(tok_user),
                })
                return

            ok_name, name, err_name = moderation.validate_nickname(raw_name)
            if not ok_name:
                self.send_json(400, {"ok": False, "error": err_name})
                return
            if not is_valid_passphrase(pin):
                self.send_json(400, {"ok": False, "error": "请输入 4~16 位口令或密码（不含空格）"})
                return

            key = name.lower()
            locked, wait_sec = check_account_lockout_locked(key)
            if locked:
                self.send_json(429, {"ok": False, "error": f"口令错误次数过多，账号已临时锁定（请 {max(1, wait_sec // 60)} 分钟后再试）"})
                return

            existing = profiles.get(key)
            if existing is None:
                if auth_mode == "login":
                    self.send_json(404, {"ok": False, "code": "NOT_FOUND", "error": "该昵称尚未注册，请检查拼写或切换到「注册新账号」"})
                    return
                salt = secrets.token_hex(12)
                merged = merge_profile_data({}, incoming)
                new_prof = {
                    "name": name,
                    "avatar": avatar_to_set or "tile2048",
                    "salt": salt,
                    "pinHash": hash_pin(pin, salt),
                    "elo": 1200,
                    "data": merged,
                }
                rec_code = set_profile_recovery_code(new_prof)
                profiles[key] = new_prof
                save_json(PROFILE_FILE, profiles)
                sess_tok = issue_session_token_for_user(key)
                DB.record_security_event("account_registered", actor=name, ip=self.get_client_ip(), detail=f"len={len(pin)}")
                self.send_json(200, {
                    "ok": True,
                    "created": True,
                    "name": name,
                    "avatar": profiles[key]["avatar"],
                    "elo": 1200,
                    "hasRecoveryCode": True,
                    "recoveryCode": rec_code,
                    "sessionToken": sess_tok,
                    "data": merged,
                    "blockedUsers": [],
                })
                return

            if auth_mode == "register":
                self.send_json(409, {"ok": False, "code": "EXISTS", "error": "该昵称已被注册，请更换昵称或切换到「登录已有账号」"})
                return

            ok_pin, needs_upgrade = verify_profile_pin(existing, pin)
            if not ok_pin:
                fails, lock_s = record_auth_failure_locked(key, self.get_client_ip())
                msg = f"口令错误过多，账号已锁定 {max(1, lock_s // 60)} 分钟" if lock_s > 0 else "该昵称已存在且口令不匹配"
                self.send_json(429 if lock_s > 0 else 403, {"ok": False, "error": msg})
                return

            clear_auth_failures_locked(key)
            if needs_upgrade:
                new_salt = secrets.token_hex(12)
                existing["salt"] = new_salt
                existing["pinHash"] = hash_pin(pin, new_salt)

            merged = merge_profile_data(existing.get("data", {}), incoming)
            existing["data"] = merged
            if not existing.get("avatar"):
                existing["avatar"] = avatar_to_set or "tile2048"
            elif avatar_to_set and avatar_to_set != "tile2048" and existing.get("avatar") == "tile2048":
                existing["avatar"] = avatar_to_set
            profiles[key] = existing
            save_json(PROFILE_FILE, profiles)
            sess_tok = issue_session_token_for_user(key)
            self.send_json(200, {
                "ok": True,
                "created": False,
                "name": existing.get("name", name),
                "avatar": existing.get("avatar", "tile2048"),
                "title": existing.get("title", ""),
                "elo": int(existing.get("elo", 1200)),
                "hasRecoveryCode": bool(existing.get("recoveryHash")),
                "sessionToken": sess_tok,
                "data": merged,
                "blockedUsers": DB.list_blocked_users(key),
            })

    def handle_avatars_get(self):
        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            avatar_map = {}
            for k, prof in profiles.items():
                if isinstance(prof, dict) and prof.get("avatar"):
                    avatar_map[k] = prof["avatar"]
        self.send_json(200, {"ok": True, "avatars": avatar_map})

    def handle_profile_public_get(self, req_name):
        if not req_name:
            self.send_json(400, {"ok": False, "error": "缺少玩家昵称"})
            return
        key = req_name.lower()
        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            prof = profiles.get(key)
            lb_norm = load_json(LB_FILE, [])
            lb_spd = load_json(LB_SPEEDDEATH_FILE, [])

            best_score = 0
            best_tile = 2
            games = 0
            total_moves = 0
            daily_days = 0
            avatar = "tile2048"
            title_id = ""
            display_name = req_name
            has_account = False
            elo = 1200
            pvp_wins = 0
            pvp_losses = 0
            pvp_draws = 0

            if isinstance(prof, dict):
                has_account = True
                display_name = prof.get("name") or req_name
                avatar = prof.get("avatar") or "tile2048"
                title_id = prof.get("title") or ""
                elo = int(prof.get("elo", 1200))
                pvp_wins = int(prof.get("pvpWins", 0))
                pvp_losses = int(prof.get("pvpLosses", 0))
                pvp_draws = int(prof.get("pvpDraws", 0))
                pdata = prof.get("data") or {}
                best_score = max(best_score, int(pdata.get("bestScore", 0)))
                best_tile = max(best_tile, int(pdata.get("bestTile", 2)))
                an = pdata.get("analytics") or {}
                games = int(an.get("games", 0))
                total_moves = int(an.get("totalMoves", 0))
                dh = an.get("dailyHistory")
                if isinstance(dh, dict):
                    daily_days = len(dh)

            found_lb = False
            if isinstance(lb_norm, list):
                for e in lb_norm:
                    if isinstance(e, dict) and str(e.get("name", "")).strip().lower() == key:
                        found_lb = True
                        if not has_account:
                            display_name = e.get("name") or display_name
                            if e.get("avatar"):
                                avatar = e["avatar"]
                        best_score = max(best_score, int(e.get("score", 0)))
                        best_tile = max(best_tile, int(e.get("maxTile", 2)))

            best_speed_moves = None
            if isinstance(lb_spd, list):
                for e in lb_spd:
                    if isinstance(e, dict) and str(e.get("name", "")).strip().lower() == key:
                        found_lb = True
                        mv = int(e.get("moves", 999999))
                        if best_speed_moves is None or mv < best_speed_moves:
                            best_speed_moves = mv

        if not has_account and not found_lb:
            self.send_json(404, {"ok": False, "error": "未找到该玩家档案"})
            return

        self.send_json(200, {
            "ok": True,
            "profile": {
                "name": display_name,
                "avatar": avatar,
                "title": title_id,
                "bestScore": best_score,
                "bestTile": best_tile,
                "games": games,
                "totalMoves": total_moves,
                "bestSpeedMoves": best_speed_moves,
                "dailyDays": daily_days,
                "elo": elo,
                "pvpWins": pvp_wins,
                "pvpLosses": pvp_losses,
                "pvpDraws": pvp_draws,
                "hasAccount": has_account,
            },
        })

    def handle_profile_avatar_post(self):
        try:
            payload = self.read_json_body(max_bytes=98304)
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        name = str(payload.get("name", "")).strip()[:16]
        pin = str(payload.get("pin", "")).strip()
        raw_avatar = str(payload.get("avatar", "")).strip()
        ok_av, clean_av, err_av = moderation.validate_avatar(raw_avatar)
        if not ok_av:
            self.send_json(400, {"ok": False, "error": err_av})
            return

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            ok_a, code_a, err_a, key, prof = self._authenticate_account_locked(profiles, payload, "name")
            if not ok_a:
                self.send_json(code_a, {"ok": False, "error": err_a})
                return
            prof["avatar"] = clean_av
            profiles[key] = prof
            save_json(PROFILE_FILE, profiles)
            update_all_leaderboards_locked(key, action="update", avatar=clean_av)
        self.send_json(200, {"ok": True, "name": prof.get("name", name), "avatar": clean_av})

    def handle_profile_title_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        name = str(payload.get("name", "")).strip()[:16]
        ok_t, clean_t, err_t = moderation.validate_title_id(str(payload.get("title", "")))
        if not ok_t:
            self.send_json(400, {"ok": False, "error": err_t})
            return

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            ok_a, code_a, err_a, key, prof = self._authenticate_account_locked(profiles, payload, "name")
            if not ok_a:
                self.send_json(code_a, {"ok": False, "error": err_a})
                return
            prof["title"] = clean_t
            profiles[key] = prof
            save_json(PROFILE_FILE, profiles)
            update_all_leaderboards_locked(key, action="update", title=clean_t)
        self.send_json(200, {"ok": True, "name": prof.get("name", name), "title": clean_t})

    def handle_profile_rename_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        raw_new = str(payload.get("newName", "")).strip()
        ok_name, new_name, err_name = moderation.validate_nickname(raw_new)
        if not ok_name:
            self.send_json(400, {"ok": False, "error": err_name})
            return

        new_key = new_name.lower()

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            ok_a, code_a, err_a, old_key, prof = self._authenticate_account_locked(profiles, payload, "oldName")
            if not ok_a:
                self.send_json(code_a, {"ok": False, "error": err_a})
                return

            if new_key != old_key and new_key in profiles:
                self.send_json(409, {"ok": False, "error": "该昵称已被其他玩家使用，请换一个"})
                return

            actual_old = prof.get("name", old_key)
            prof["name"] = new_name
            prof["renamedAt"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            if new_key != old_key:
                profiles.pop(old_key, None)
            profiles[new_key] = prof

            for pk, pdata in profiles.items():
                if not isinstance(pdata, dict):
                    continue
                fl = pdata.get("friends")
                if isinstance(fl, list):
                    updated_fl = []
                    seen_fl = set()
                    for fn in fl:
                        mapped = new_name if str(fn).lower() == old_key else fn
                        if str(mapped).lower() not in seen_fl:
                            seen_fl.add(str(mapped).lower())
                            updated_fl.append(mapped)
                    pdata["friends"] = updated_fl
            save_json(PROFILE_FILE, profiles)

            update_all_leaderboards_locked(old_key, action="rename", new_name=new_name)
            if old_key != new_key:
                DB.rename_session_user(old_key, new_key)

            # Migrate friend chat threads & sender names
            all_threads = load_json(FRIEND_MSG_FILE, {})
            if isinstance(all_threads, dict) and old_key != new_key:
                new_threads = {}
                t_changed = False
                for tk, msgs in all_threads.items():
                    parts = str(tk).split("::")
                    if len(parts) == 2 and old_key in parts:
                        other = parts[1] if parts[0] == old_key else parts[0]
                        ntk = "::".join(sorted([new_key, other]))
                        t_changed = True
                    else:
                        ntk = tk
                    if isinstance(msgs, list):
                        for m in msgs:
                            if isinstance(m, dict) and str(m.get("from", "")).lower() == old_key:
                                m["from"] = new_name
                                t_changed = True
                        existing_msgs = new_threads.get(ntk, [])
                        new_threads[ntk] = (existing_msgs + msgs)[-80:]
                if t_changed:
                    save_json(FRIEND_MSG_FILE, new_threads)

        self.send_json(200, {
            "ok": True,
            "oldName": actual_old,
            "newName": new_name,
            "avatar": prof.get("avatar", "tile2048"),
        })

    def handle_profile_delete_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        confirm = str(payload.get("confirm", "")).strip().upper()
        if confirm != "DELETE":
            self.send_json(400, {"ok": False, "error": "缺少注销确认标记"})
            return

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            ok_a, code_a, err_a, key, prof = self._authenticate_account_locked(profiles, payload, "name")
            if not ok_a:
                self.send_json(code_a, {"ok": False, "error": err_a})
                return

            deleted_name = prof.get("name", key)
            profiles.pop(key, None)
            for pk, pdata in profiles.items():
                if isinstance(pdata, dict) and isinstance(pdata.get("friends"), list):
                    pdata["friends"] = [fn for fn in pdata["friends"] if str(fn).lower() != key]
            save_json(PROFILE_FILE, profiles)

            update_all_leaderboards_locked(key, action="delete")
            DB.revoke_session(user_key=key)
            DB.delete_user_blocks(key)
            DB.record_security_event("account_deleted", actor=deleted_name, ip=self.get_client_ip(), detail="User-initiated permanent deletion")

            all_threads = load_json(FRIEND_MSG_FILE, {})
            if isinstance(all_threads, dict):
                kept_threads = {
                    tk: msgs for tk, msgs in all_threads.items()
                    if key not in str(tk).split("::")
                }
                if len(kept_threads) != len(all_threads):
                    save_json(FRIEND_MSG_FILE, kept_threads)

        self.send_json(200, {"ok": True, "deletedName": deleted_name})

    def handle_profile_export_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                payload = {}
        except Exception:
            payload = {}

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            ok_a, code_a, err_a, key, prof = self._authenticate_account_locked(profiles, payload, "name")
            if not ok_a:
                self.send_json(code_a, {"ok": False, "error": err_a})
                return
            export_prof = {
                "name": prof.get("name", key),
                "avatar": prof.get("avatar", "tile2048"),
                "title": prof.get("title", ""),
                "elo": int(prof.get("elo", 1200)),
                "friends": prof.get("friends", []),
                "data": prof.get("data", {}),
            }
            my_dms = {}
            all_threads = load_json(FRIEND_MSG_FILE, {})
            if isinstance(all_threads, dict):
                for tk, msgs in all_threads.items():
                    if key in str(tk).split("::"):
                        my_dms[tk] = msgs
            my_lbs = {}
            for label, lbf in (("normal", LB_FILE), ("speeddeath", LB_SPEEDDEATH_FILE), ("blitz", LB_BLITZ_FILE)):
                arr = load_json(lbf, [])
                if isinstance(arr, list):
                    my_lbs[label] = [e for e in arr if isinstance(e, dict) and str(e.get("name", "")).lower() == key]
            blocks = DB.list_blocked_users(key)
        self.send_json(200, {
            "ok": True,
            "exportedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "account": export_prof,
            "blockedUsers": blocks,
            "leaderboards": my_lbs,
            "directMessages": my_dms,
        })

    def handle_profile_change_pin_post(self):
        """Upgrade/change passphrase with current-passphrase verification, full session revocation & fresh token."""
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        name = str(payload.get("name", "")).strip()[:16]
        old_pin = str(payload.get("oldPin", "")).strip()
        new_pin = str(payload.get("newPin", "")).strip()
        if not name or not old_pin:
            self.send_json(400, {"ok": False, "error": "请提供当前昵称与原口令"})
            return
        if not is_valid_passphrase(new_pin):
            self.send_json(400, {"ok": False, "error": "新口令需为 4~16 位不含空格的字符"})
            return
        if old_pin == new_pin:
            self.send_json(400, {"ok": False, "error": "新口令不能与原口令相同"})
            return

        key = name.lower()
        with LOCK:
            locked, retry_after = check_account_lockout_locked(key)
            if locked:
                self.send_json(429, {"ok": False, "error": f"密码尝试过多，请在 {max(1, retry_after // 60)} 分钟后重试"})
                return
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict) or key not in profiles or not isinstance(profiles.get(key), dict):
                self.send_json(404, {"ok": False, "error": "账号不存在"})
                return
            prof = profiles[key]
            ok_v, _ = verify_profile_pin(prof, old_pin)
            if not ok_v:
                record_auth_failure_locked(key, self.get_client_ip())
                self.send_json(403, {"ok": False, "error": "原口令校验失败"})
                return
            clear_auth_failures_locked(key)
            new_salt = secrets.token_hex(12)
            prof["salt"] = new_salt
            prof["pinHash"] = hash_pin(new_pin, new_salt)
            profiles[key] = prof
            save_json(PROFILE_FILE, profiles)
            DB.revoke_session(user_key=key)
            fresh_tok = secrets.token_urlsafe(32)
            DB.create_session(hash_session_token(fresh_tok), key)
            DB.record_security_event("passphrase_changed", actor=prof.get("name", name), ip=self.get_client_ip(), detail=f"len={len(new_pin)}")

        self.send_json(200, {"ok": True, "name": prof.get("name", name), "sessionToken": fresh_tok})

    def handle_pvp_rankings_get(self):
        """Return top 30 human registered accounts ranked by 1v1 PvP Elo (strictly excluding bots)."""
        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            rows = []
            for p in profiles.values():
                if not isinstance(p, dict):
                    continue
                nm = str(p.get("name", "")).strip()
                if not nm:
                    continue
                wins = int(p.get("pvpWins", 0))
                losses = int(p.get("pvpLosses", 0))
                draws = int(p.get("pvpDraws", 0))
                elo = int(p.get("elo", 1200))
                played = wins + losses + draws
                if played <= 0 and elo == 1200:
                    continue
                rows.append({
                    "name": nm,
                    "avatar": p.get("avatar") or "tile2048",
                    "title": p.get("title") or "",
                    "elo": elo,
                    "wins": wins,
                    "losses": losses,
                    "draws": draws,
                    "played": played,
                })
        rows.sort(key=lambda r: (-r["elo"], -r["wins"], r["losses"]))
        self.send_json(200, {"ok": True, "entries": rows[:30]})

    def handle_profile_recovery_code_post(self):
        """Generate or rotate a one-time 8-char recovery code (hashed at rest with PBKDF2-SHA256)."""
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        raw_name = str(payload.get("name", "")).strip()[:16]
        pin = str(payload.get("pin", "")).strip()
        raw_tok = self._get_request_session_token(payload)

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            key = None
            if raw_tok:
                tok_user = DB.lookup_session(hash_session_token(raw_tok))
                if tok_user and tok_user in profiles:
                    key = tok_user
            if not key and raw_name and pin:
                cand_k = raw_name.lower()
                prof_c = profiles.get(cand_k)
                ok_v, _ = verify_profile_pin(prof_c, pin)
                if ok_v:
                    key = cand_k
            if not key or key not in profiles:
                self.send_json(401, {"ok": False, "error": "身份校验失败，请重新登录"})
                return
            prof = profiles[key]
            code = set_profile_recovery_code(prof)
            profiles[key] = prof
            save_json(PROFILE_FILE, profiles)
            DB.record_security_event("recovery_code_rotated", actor=prof.get("name", key), ip=self.get_client_ip())

        self.send_json(200, {"ok": True, "name": prof.get("name", key), "recoveryCode": code})

    def handle_profile_recover_pin_post(self):
        """Reset a forgotten passphrase using the one-time 8-char recovery code (revokes all old sessions)."""
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        name = str(payload.get("name", "")).strip()[:16]
        rec_code = str(payload.get("recoveryCode", "")).strip()
        new_pin = str(payload.get("newPin", "")).strip()
        if not name or not rec_code:
            self.send_json(400, {"ok": False, "error": "请输入昵称与 8 位恢复码"})
            return
        if not is_valid_passphrase(new_pin):
            self.send_json(400, {"ok": False, "error": "新口令需为 4~16 位不含空格的字符"})
            return

        key = name.lower()
        with LOCK:
            locked, retry_after = check_account_lockout_locked(key)
            if locked:
                self.send_json(429, {"ok": False, "error": f"校验错误过多，请在 {max(1, retry_after // 60)} 分钟后重试"})
                return
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict) or key not in profiles or not isinstance(profiles.get(key), dict):
                self.send_json(404, {"ok": False, "error": "账号不存在"})
                return
            prof = profiles[key]
            if not prof.get("recoveryHash"):
                self.send_json(400, {"ok": False, "error": "该旧账号尚未生成恢复码，请使用原口令登录后在「账号管理」生成"})
                return
            if not verify_profile_recovery_code(prof, rec_code):
                record_auth_failure_locked(key, self.get_client_ip())
                self.send_json(403, {"ok": False, "error": "恢复码错误，请核对后重试"})
                return
            clear_auth_failures_locked(key)
            new_salt = secrets.token_hex(12)
            prof["salt"] = new_salt
            prof["pinHash"] = hash_pin(new_pin, new_salt)
            next_code = set_profile_recovery_code(prof)
            profiles[key] = prof
            save_json(PROFILE_FILE, profiles)
            DB.revoke_session(user_key=key)
            fresh_tok = issue_session_token_for_user(key)
            DB.record_security_event("passphrase_recovered", actor=prof.get("name", name), ip=self.get_client_ip(), detail=f"len={len(new_pin)}")

        self.send_json(200, {
            "ok": True,
            "name": prof.get("name", name),
            "avatar": prof.get("avatar", "tile2048"),
            "sessionToken": fresh_tok,
            "recoveryCode": next_code,
            "data": prof.get("data", {}),
        })

    def handle_auth_logout_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                payload = {}
        except Exception:
            payload = {}
        raw_tok = self._get_request_session_token(payload)
        all_devices = bool(payload.get("allDevices"))
        if raw_tok:
            tok_hash = hash_session_token(raw_tok)
            if all_devices:
                u = DB.lookup_session(tok_hash)
                if u:
                    DB.revoke_session(user_key=u)
                    DB.record_security_event("logout_all_devices", actor=u, ip=self.get_client_ip())
            else:
                DB.revoke_session(token_hash=tok_hash)
        self.send_json(200, {"ok": True})

    def handle_ugc_report_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        rep = DB.create_ugc_report(
            payload.get("targetType", ""),
            payload.get("targetId", ""),
            payload.get("targetAuthor", ""),
            payload.get("reason", "inappropriate"),
            payload.get("reporter", "guest"),
            payload.get("snippet", ""),
        )
        if not rep:
            self.send_json(400, {"ok": False, "error": "举报类型无效"})
            return
        DB.record_security_event("ugc_report", actor=str(payload.get("reporter", "guest"))[:32], ip=self.get_client_ip(), detail=f"{rep['targetType']}:{rep['targetId']} ({rep['reason']})")
        self.send_json(200, {"ok": True, "report": rep})

    def handle_user_block_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        action = str(payload.get("action", "block")).strip().lower()
        target = str(payload.get("target", "")).strip()[:16]
        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            ok_a, code_a, err_a, key, _ = self._authenticate_account_locked(profiles, payload, "name")
            if not ok_a:
                self.send_json(code_a, {"ok": False, "error": err_a})
                return
        if action in ("block", "unblock"):
            if not target or target.lower() == key:
                self.send_json(400, {"ok": False, "error": "屏蔽目标无效"})
                return
            DB.set_user_block(key, target.lower(), blocked=(action == "block"))
        self.send_json(200, {"ok": True, "blockedUsers": DB.list_blocked_users(key)})

    def handle_feedback_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        category = str(payload.get("category", "建议")).strip()[:16] or "建议"
        message = str(payload.get("message", "")).strip()[:600]
        contact = str(payload.get("contact", "")).strip()[:80]
        if not message:
            self.send_json(400, {"ok": False, "error": "请填写反馈内容"})
            return
        ok_m, err_m = moderation.check_text(message + " " + contact)
        if not ok_m:
            self.send_json(400, {"ok": False, "error": "反馈内容" + err_m})
            return

        item = {
            "id": uuid.uuid4().hex[:10],
            "category": category,
            "message": message,
            "contact": contact,
            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }

        with LOCK:
            items = load_json(FEEDBACK_FILE, [])
            if not isinstance(items, list):
                items = []
            items.insert(0, item)
            save_json(FEEDBACK_FILE, items[:200])

        threading.Thread(target=push_feedback_to_telegram, args=(item,), daemon=True).start()
        self.send_json(200, {"ok": True, "id": item["id"]})

    def handle_chat_post(self):
        client_ip = self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]
        now = time.time()
        with LOCK:
            if len(CHAT_RATE) > 200:
                stale_ips = [ip for ip, ts_list in CHAT_RATE.items() if not ts_list or now - ts_list[-1] >= 60]
                for ip in stale_ips:
                    CHAT_RATE.pop(ip, None)
            recent = [t for t in CHAT_RATE.get(client_ip, []) if now - t < 60]
            if len(recent) >= 15:
                self.send_json(429, {"ok": False, "error": "提问太快啦，请稍等一分钟再试~"})
                return
            recent.append(now)
            CHAT_RATE[client_ip] = recent

        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        raw_msgs = payload.get("messages")
        if not isinstance(raw_msgs, list) or not raw_msgs:
            self.send_json(400, {"ok": False, "error": "消息不能为空"})
            return

        cleaned = [{"role": "system", "content": SUPPORT_SYSTEM_PROMPT}]
        for m in raw_msgs[-8:]:
            if not isinstance(m, dict):
                continue
            role = m.get("role")
            if role not in ("user", "assistant"):
                continue
            content = str(m.get("content", "")).strip()[:500]
            if content:
                cleaned.append({"role": role, "content": content})

        if len(cleaned) <= 1:
            self.send_json(400, {"ok": False, "error": "消息不能为空"})
            return

        api_key, model = get_glm_config()
        if not api_key:
            self.send_json(200, {
                "ok": True,
                "configured": False,
                "reply": "AI 客服尚未配置 GLM_API_KEY（请作者在服务器 .env 中填入智谱 API Key）。你也可以直接点击「意见反馈」或发邮件至 newvirtunomen@gmail.com 联系作者！"
            })
            return

        req_body = json.dumps({
            "model": model,
            "messages": cleaned,
            "temperature": 0.6,
            "max_tokens": 350,
        }, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(
            GLM_ENDPOINT,
            data=req_body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            reply = (
                data.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
                .strip()
            )
            if not reply:
                reply = "抱歉，我暂时没组织好语言，请换个方式问我或通过意见反馈联系作者~"
            self.send_json(200, {"ok": True, "configured": True, "reply": reply})
        except urllib.error.HTTPError as e:
            err_msg = f"智谱接口返回错误 ({e.code})，请稍后再试。"
            self.send_json(502, {"ok": False, "error": err_msg})
        except Exception:
            self.send_json(502, {"ok": False, "error": "连接 AI 客服超时，请稍后再试或使用意见反馈。"})

    def enrich_friends_list(self, friend_names, profiles, lb_entries):
        lb_best = {}
        for e in lb_entries:
            k = str(e.get("name", "")).strip().lower()
            if not k:
                continue
            sc = int(e.get("score", 0))
            mt = int(e.get("maxTile", 2))
            if k not in lb_best or sc > lb_best[k]["bestScore"]:
                lb_best[k] = {"name": e.get("name", ""), "bestScore": sc, "bestTile": mt}

        result = []
        seen = set()
        for raw_name in friend_names:
            fname = str(raw_name).strip()[:16]
            key = fname.lower()
            if not key or key in seen:
                continue
            seen.add(key)
            prof = profiles.get(key)
            lb = lb_best.get(key)
            best_score = 0
            best_tile = 2
            display_name = fname
            games = 0
            if prof:
                display_name = prof.get("name", fname)
                pdata = prof.get("data", {})
                best_score = max(best_score, int(pdata.get("bestScore", 0)))
                best_tile = max(best_tile, int(pdata.get("bestTile", 2)))
                games = int(pdata.get("analytics", {}).get("games", 0))
            if lb:
                if not prof:
                    display_name = lb["name"] or fname
                best_score = max(best_score, lb["bestScore"])
                best_tile = max(best_tile, lb["bestTile"])
            result.append({
                "name": display_name,
                "bestScore": best_score,
                "bestTile": best_tile,
                "games": games,
            })
        result.sort(key=lambda x: (-x["bestScore"], -x["bestTile"]))
        return result

    def handle_friends_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        action = str(payload.get("action", "list")).strip()
        name = str(payload.get("name", "")).strip()[:16]
        pin = str(payload.get("pin", "")).strip()
        target = str(payload.get("target", "")).strip()[:16]

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            lb_entries = load_json(LB_FILE, [])
            if not isinstance(lb_entries, list):
                lb_entries = []

            # Guest lookup mode: enrich a client-supplied local friend list
            raw_tok = self._get_request_session_token(payload)
            if not raw_tok and (not name or not pin):
                local_list = payload.get("localFriends")
                if not isinstance(local_list, list):
                    local_list = []
                enriched = self.enrich_friends_list(local_list[:50], profiles, lb_entries)
                self.send_json(200, {"ok": True, "mode": "guest", "friends": enriched})
                return

            ok_a, code_a, err_a, key, prof = self._authenticate_account_locked(profiles, payload, "name")
            if not ok_a:
                self.send_json(code_a, {"ok": False, "error": err_a})
                return

            friends = prof.get("friends")
            if not isinstance(friends, list):
                friends = []

            if action == "add":
                if not target:
                    self.send_json(400, {"ok": False, "error": "请输入好友昵称"})
                    return
                if target.lower() == key:
                    self.send_json(400, {"ok": False, "error": "不能添加自己为好友哦"})
                    return
                if all(str(f).lower() != target.lower() for f in friends):
                    friends.append(target)
                    prof["friends"] = friends[:50]
                    profiles[key] = prof
                    save_json(PROFILE_FILE, profiles)
            elif action == "remove":
                friends = [f for f in friends if str(f).lower() != target.lower()]
                prof["friends"] = friends
                profiles[key] = prof
                save_json(PROFILE_FILE, profiles)

            enriched = self.enrich_friends_list(friends, profiles, lb_entries)
            self.send_json(200, {"ok": True, "mode": "account", "friends": enriched})

    def handle_friend_chat_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        action = str(payload.get("action", "fetch")).strip()
        name = str(payload.get("name", "")).strip()[:16]
        pin = str(payload.get("pin", "")).strip()
        peer = str(payload.get("peer", "")).strip()[:16]
        if not peer:
            self.send_json(400, {"ok": False, "error": "缺少好友昵称"})
            return

        peer_key = peer.lower()

        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            ok_a, code_a, err_a, key, prof = self._authenticate_account_locked(profiles, payload, "name")
            if not ok_a:
                self.send_json(code_a, {"ok": False, "error": err_a})
                return
            thread_key = "::".join(sorted([key, peer_key]))

            all_threads = load_json(FRIEND_MSG_FILE, {})
            if not isinstance(all_threads, dict):
                all_threads = {}
            msgs = all_threads.get(thread_key, [])
            if not isinstance(msgs, list):
                msgs = []

            if action == "send":
                if DB.is_blocked_between(key, peer_key):
                    self.send_json(403, {"ok": False, "error": "双方存在屏蔽关系，无法发送私聊消息"})
                    return
                text = str(payload.get("text", "")).strip()[:300]
                if not text:
                    self.send_json(400, {"ok": False, "error": "消息不能为空"})
                    return
                ok_t, err_t = moderation.check_text(text)
                if not ok_t:
                    self.send_json(400, {"ok": False, "error": "消息" + err_t})
                    return
                msg = {
                    "id": uuid.uuid4().hex[:10],
                    "from": prof.get("name", name),
                    "text": text,
                    "time": datetime.datetime.now().strftime("%m-%d %H:%M"),
                }
                msgs.append(msg)
                msgs = msgs[-100:]
                all_threads[thread_key] = msgs
                save_json(FRIEND_MSG_FILE, all_threads)

            self.send_json(200, {"ok": True, "peer": peer, "messages": msgs[-80:]})

    def prune_live_games_locked(self, now):
        expired = [rid for rid, r in LIVE_GAMES.items() if now - r["updatedAt"] > LIVE_ROOM_TTL]
        for rid in expired:
            LIVE_GAMES.pop(rid, None)
        for room in LIVE_GAMES.values():
            viewers = room.get("viewers") or {}
            stale_v = [vid for vid, ts in viewers.items() if now - ts > LIVE_VIEWER_TTL]
            for vid in stale_v:
                viewers.pop(vid, None)
        if len(LIVE_GAMES) > MAX_LIVE_ROOMS:
            oldest = sorted(LIVE_GAMES.items(), key=lambda kv: kv[1]["updatedAt"])
            for rid, _ in oldest[:len(LIVE_GAMES) - MAX_LIVE_ROOMS]:
                LIVE_GAMES.pop(rid, None)

    def handle_live_rooms_get(self):
        now = time.time()
        with LOCK:
            self.prune_live_games_locked(now)
            rooms = []
            for r in LIVE_GAMES.values():
                rooms.append({
                    "roomId": r["roomId"],
                    "name": r["name"],
                    "mode": r["mode"],
                    "isEndgame": r["isEndgame"],
                    "isBot": False,
                    "score": r["score"],
                    "maxTile": r["maxTile"],
                    "moves": r["moves"],
                    "gameOver": r["gameOver"],
                    "viewersCount": len(r["viewers"]),
                    "agoSec": max(0, int(now - r["updatedAt"])),
                })
        rooms.extend(BOT_ARENA.get_room_summaries(now))
        rooms.sort(key=lambda x: (bool(x.get("isBot", False)), -x["viewersCount"], -x["score"], x["agoSec"]))
        self.send_json(200, {"ok": True, "rooms": rooms})

    def handle_live_room_get(self, room_id, viewer_id):
        if not room_id:
            self.send_json(400, {"ok": False, "error": "缺少房间号"})
            return
        now = time.time()
        if BOT_ARENA.has_room(room_id):
            snap = BOT_ARENA.get_room_snapshot(room_id, viewer_id, now)
            if snap:
                self.send_json(200, {"ok": True, "room": snap})
                return
        with LOCK:
            self.prune_live_games_locked(now)
            room = LIVE_GAMES.get(room_id)
            if not room:
                self.send_json(404, {"ok": False, "error": "该对局已结束或主播已关闭观战"})
                return
            if viewer_id and viewer_id != room_id:
                room["viewers"][viewer_id] = now
            snapshot = {
                "roomId": room["roomId"],
                "name": room["name"],
                "mode": room["mode"],
                "isEndgame": room["isEndgame"],
                "isBot": False,
                "score": room["score"],
                "maxTile": room["maxTile"],
                "moves": room["moves"],
                "grid": room["grid"],
                "gameOver": room["gameOver"],
                "viewersCount": len(room["viewers"]),
                "cheers": room["cheers"][-10:],
                "agoSec": max(0, int(now - room["updatedAt"])),
            }
        self.send_json(200, {"ok": True, "room": snapshot})

    def handle_live_push_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return

        room_id = str(payload.get("roomId", "")).strip()[:32]
        if not room_id:
            self.send_json(400, {"ok": False, "error": "Missing roomId"})
            return

        allow = payload.get("allowSpectate", True)
        now = time.time()
        with LOCK:
            self.prune_live_games_locked(now)
            if not allow:
                LIVE_GAMES.pop(room_id, None)
                self.send_json(200, {"ok": True, "live": False, "viewersCount": 0, "cheers": []})
                return

            raw_grid = payload.get("grid")
            if not isinstance(raw_grid, list) or not (3 <= len(raw_grid) <= 6):
                self.send_json(400, {"ok": False, "error": "Invalid grid"})
                return
            gsize = len(raw_grid)
            clean_grid = []
            for row in raw_grid:
                if not isinstance(row, list) or len(row) != gsize:
                    self.send_json(400, {"ok": False, "error": "Invalid grid row"})
                    return
                clean_row = []
                for v in row:
                    try:
                        iv = max(-3, min(514229, int(v)))
                    except (TypeError, ValueError):
                        iv = 0
                    clean_row.append(iv)
                clean_grid.append(clean_row)

            name = str(payload.get("name", "")).strip()[:16] or "匿名玩家"
            mode = str(payload.get("mode", "normal")).strip()[:16]
            if mode not in (
                "normal", "ranked", "speeddeath", "master", "obstacle", "endgame", "custom", "daily", "blitz",
                "roguelike", "items", "gravity", "goal", "fibonacci", "fog", "fever", "mirror", "icemelt",
                "blackhole", "chainsurge", "goldenrush", "quantum", "magnet", "wildcard", "dual", "battle", "pvp", "cube3d"
            ):
                mode = "normal"
            try:
                score = max(0, int(payload.get("score", 0)))
                max_tile = max(2, int(payload.get("maxTile", 2)))
                moves = max(0, int(payload.get("moves", 0)))
            except (TypeError, ValueError):
                score, max_tile, moves = 0, 2, 0

            existing = LIVE_GAMES.get(room_id)
            viewers = existing["viewers"] if existing else {}
            cheers = existing["cheers"] if existing else []

            LIVE_GAMES[room_id] = {
                "roomId": room_id,
                "name": name,
                "mode": mode,
                "isEndgame": bool(payload.get("isEndgame", False)),
                "score": score,
                "maxTile": max_tile,
                "moves": moves,
                "grid": clean_grid,
                "gameOver": bool(payload.get("gameOver", False)),
                "updatedAt": now,
                "viewers": viewers,
                "cheers": cheers,
            }
            v_count = len(viewers)
            recent_cheers = cheers[-5:]

        self.send_json(200, {"ok": True, "live": True, "viewersCount": v_count, "cheers": recent_cheers})

    def handle_live_cheer_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return

        room_id = str(payload.get("roomId", "")).strip()[:32]
        sender = str(payload.get("from", "")).strip()[:16] or "观战观众"
        text = str(payload.get("text", "")).strip()[:24]
        if not room_id or not text:
            self.send_json(400, {"ok": False, "error": "内容不能为空"})
            return
        ok_c, err_c = moderation.check_text(sender + " " + text)
        if not ok_c:
            self.send_json(400, {"ok": False, "error": err_c})
            return

        now = time.time()
        if BOT_ARENA.has_room(room_id):
            cheers = BOT_ARENA.add_cheer(room_id, sender, text, now)
            if cheers is not None:
                self.send_json(200, {"ok": True, "cheers": cheers})
                return
        with LOCK:
            self.prune_live_games_locked(now)
            room = LIVE_GAMES.get(room_id)
            if not room:
                self.send_json(404, {"ok": False, "error": "该对局已结束"})
                return
            room["cheers"].append({
                "id": uuid.uuid4().hex[:8],
                "from": sender,
                "text": text,
                "time": datetime.datetime.now().strftime("%H:%M:%S"),
            })
            room["cheers"] = room["cheers"][-12:]
            cheers = list(room["cheers"][-10:])

        self.send_json(200, {"ok": True, "cheers": cheers})

    def handle_support_messages_get(self, session_id):
        if not session_id:
            self.send_json(200, {"ok": True, "sessionId": "", "messages": []})
            return
        if get_support_upstream_url() and not get_telegram_poll_enabled():
            try:
                st, data = proxy_support_upstream("GET", f"/api/support/messages?sessionId={urllib.request.quote(session_id)}")
                self.send_json(st, data)
                return
            except Exception as exc:
                write_log(f"[Support] Upstream GET fallback: {exc}")
        with LOCK:
            store = load_support_store_locked()
            sess = store["sessions"].get(session_id)
            msgs = list(sess.get("messages", [])) if isinstance(sess, dict) else []
        self.send_json(200, {"ok": True, "sessionId": session_id, "messages": msgs[-50:]})

    def handle_support_send_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "请求格式无效"})
            return

        if get_support_upstream_url() and not get_telegram_poll_enabled():
            try:
                st, data = proxy_support_upstream("POST", "/api/support/send", payload)
                self.send_json(st, data)
                return
            except Exception as exc:
                write_log(f"[Support] Upstream POST fallback: {exc}")

        session_id = str(payload.get("sessionId", "")).strip()[:24]
        if not session_id:
            session_id = uuid.uuid4().hex[:8]
        name = str(payload.get("name", "")).strip()[:24] or "匿名玩家"
        category = str(payload.get("category", "在线咨询")).strip()[:16] or "在线咨询"
        text = str(payload.get("text", "")).strip()[:600]
        if not text:
            self.send_json(400, {"ok": False, "error": "请输入消息或反馈内容"})
            return
        ok_s, err_s = moderation.check_text(name + " " + text)
        if not ok_s:
            self.send_json(400, {"ok": False, "error": err_s})
            return

        now_str = datetime.datetime.now().strftime("%m-%d %H:%M")
        msg = {
            "id": uuid.uuid4().hex[:10],
            "from": "user",
            "senderName": name,
            "category": category,
            "text": text,
            "time": now_str,
        }

        with LOCK:
            store = load_support_store_locked()
            sess = store["sessions"].get(session_id)
            if not isinstance(sess, dict):
                sess = {"name": name, "category": category, "messages": [], "updatedTs": time.time()}
            sess["name"] = name
            sess["category"] = category
            sess["updatedTs"] = time.time()
            sess.setdefault("messages", []).append(msg)
            sess["messages"] = sess["messages"][-50:]
            store["sessions"][session_id] = sess
            store["lastSessionId"] = session_id
            save_support_store_locked(store)

            # Also mirror into feedback.json so all player reports stay archived together
            fb_items = load_json(FEEDBACK_FILE, [])
            if not isinstance(fb_items, list):
                fb_items = []
            fb_items.insert(0, {
                "id": msg["id"],
                "sessionId": session_id,
                "category": category,
                "message": text,
                "contact": name,
                "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            })
            save_json(FEEDBACK_FILE, fb_items[:200])
            msgs_out = list(sess["messages"])

        threading.Thread(
            target=push_support_to_telegram,
            args=(session_id, name, category, text, now_str),
            daemon=True,
        ).start()
        self.send_json(200, {"ok": True, "sessionId": session_id, "messages": msgs_out})

    def handle_telemetry_event_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        host_hdr = (self.headers.get("Host") or "").lower()
        raw_env = str(payload.get("env", "")).strip().lower()
        inferred_env = raw_env if raw_env in ("prod", "dev", "test") else ("dev" if ("127.0.0.1" in host_hdr or "localhost" in host_hdr) else "prod")
        ok = DB.record_telemetry(
            payload.get("eventType", ""),
            payload.get("category", ""),
            payload.get("label", ""),
            payload.get("value", 0),
            payload.get("sessionId", ""),
            env=inferred_env,
        )
        self.send_json(200 if ok else 400, {"ok": ok})

    def handle_telemetry_error_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        ua = self.headers.get("User-Agent", "")
        ok = DB.record_client_error(
            payload.get("message", ""),
            payload.get("source", ""),
            payload.get("line", 0),
            payload.get("col", 0),
            ua,
        )
        self.send_json(200 if ok else 400, {"ok": ok})

    def handle_workshop_create_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        raw_grid = payload.get("matrix")
        if not isinstance(raw_grid, list) or not (3 <= len(raw_grid) <= 6):
            self.send_json(400, {"ok": False, "error": "棋盘尺寸需在 3x3 至 6x6 之间"})
            return
        n = len(raw_grid)
        clean_mat = []
        for row in raw_grid:
            if not isinstance(row, list) or len(row) != n:
                self.send_json(400, {"ok": False, "error": "棋盘行数据格式无效"})
                return
            clean_row = []
            for v in row:
                try:
                    iv = int(v)
                except (TypeError, ValueError):
                    iv = 0
                if iv < -3 or iv > 131072:
                    iv = 0
                clean_row.append(iv)
            clean_mat.append(clean_row)
        ws_author = str(payload.get("author", "")).strip() or "匿名创作者"
        ws_title = str(payload.get("title", "")).strip() or "自定义残局"
        ok_w, err_w = moderation.check_text(ws_author + " " + ws_title)
        if not ok_w:
            self.send_json(400, {"ok": False, "error": "关卡标题或作者名" + err_w})
            return
        lvl = DB.create_workshop_level(
            ws_author,
            ws_title,
            n,
            payload.get("spawn4Prob", 0.1),
            payload.get("goalTile", 2048),
            clean_mat,
        )
        self.send_json(200, {"ok": True, "level": lvl})

    def handle_workshop_stat_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        ok = DB.increment_workshop_stat(payload.get("id", ""), bool(payload.get("cleared", False)))
        self.send_json(200, {"ok": ok})

    def handle_workshop_like_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        ok, likes = DB.like_workshop_level(payload.get("id", ""))
        self.send_json(200 if ok else 404, {"ok": ok, "likes": likes})

    def prune_pvp_rooms_locked(self, now):
        expired = [code for code, rm in PVP_ROOMS.items() if now - rm["updatedAt"] > PVP_ROOM_TTL]
        for code in expired:
            PVP_ROOMS.pop(code, None)
        if len(PVP_ROOMS) > MAX_PVP_ROOMS:
            oldest = sorted(PVP_ROOMS.items(), key=lambda kv: kv[1]["updatedAt"])
            for code, _ in oldest[:len(PVP_ROOMS) - MAX_PVP_ROOMS]:
                PVP_ROOMS.pop(code, None)

    def _clean_4x4_grid(self, raw_grid):
        if not isinstance(raw_grid, list) or len(raw_grid) != 4:
            return [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
        out = []
        for row in raw_grid:
            if not isinstance(row, list) or len(row) != 4:
                return [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
            clean_row = []
            for v in row:
                try:
                    clean_row.append(max(-1, min(131072, int(v))))
                except (TypeError, ValueError):
                    clean_row.append(0)
            out.append(clean_row)
        return out

    def _make_pvp_player(self, pid, name, grid=None):
        return {
            "playerId": pid,
            "name": name,
            "grid": self._clean_4x4_grid(grid),
            "score": 0,
            "maxTile": 2,
            "moves": 0,
            "gameOver": False,
            "pendingObstacles": [],
            "lastAttackAt": 0.0,
            "updatedAt": time.time(),
        }

    def _pvp_public_view(self, rm, my_slot):
        opp_slot = "p2" if my_slot == "p1" else "p1"
        opp = rm.get(opp_slot)
        now = time.time()
        return {
            "code": rm["code"],
            "seed": rm.get("seed", ""),
            "ranked": bool(rm.get("ranked", False)),
            "status": rm["status"],
            "winner": rm["winner"],
            "eloResult": rm.get("eloResult"),
            "mySlot": my_slot,
            "opponent": {
                "name": opp["name"],
                "grid": opp["grid"],
                "score": opp["score"],
                "maxTile": opp["maxTile"],
                "moves": opp["moves"],
                "gameOver": opp["gameOver"],
                "offlineSec": max(0, int(now - float(opp.get("updatedAt", now)))),
            } if opp else None,
            "events": rm["events"][-8:],
        }

    def handle_pvp_create_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return

        pid = str(payload.get("playerId", "")).strip()[:32] or ("p_" + uuid.uuid4().hex[:8])
        ok_pn, name, err_pn = moderation.validate_nickname(str(payload.get("name", "")).strip() or "玩家")
        if not ok_pn:
            self.send_json(400, {"ok": False, "error": err_pn})
            return
        quick = bool(payload.get("quickMatch", False))
        ranked = bool(payload.get("ranked", True))
        grid = payload.get("grid")
        now = time.time()

        with LOCK:
            self.prune_pvp_rooms_locked(now)
            if quick:
                for rm in PVP_ROOMS.values():
                    if rm["status"] == "waiting" and rm.get("quickMatch") and bool(rm.get("ranked", True)) == ranked and rm["p1"]["playerId"] != pid:
                        rm["p2"] = self._make_pvp_player(pid, name, grid)
                        rm["status"] = "playing"
                        rm["updatedAt"] = now
                        rm["events"].append(f"{name} 加入了{'排位' if ranked else '休闲'}快速匹配，对战开始！")
                        self.send_json(200, {"ok": True, "room": self._pvp_public_view(rm, "p2")})
                        return

            alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
            code = ""
            for _ in range(20):
                cand = "".join(secrets.choice(alphabet) for _ in range(4))
                if cand not in PVP_ROOMS:
                    code = cand
                    break
            if not code:
                self.send_json(503, {"ok": False, "error": "房间已满，请稍后再试"})
                return

            rm = {
                "code": code,
                "seed": "pvp-" + secrets.token_hex(4),
                "ranked": ranked,
                "status": "waiting",
                "winner": "",
                "eloResult": None,
                "quickMatch": quick,
                "p1": self._make_pvp_player(pid, name, grid),
                "p2": None,
                "events": [f"{name} 创建了对战房间 {code}，等待对手加入..."],
                "updatedAt": now,
            }
            PVP_ROOMS[code] = rm
            view = self._pvp_public_view(rm, "p1")

        self.send_json(200, {"ok": True, "room": view})

    def handle_pvp_join_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return

        code = str(payload.get("code", "")).strip().upper()[:8]
        pid = str(payload.get("playerId", "")).strip()[:32] or ("p_" + uuid.uuid4().hex[:8])
        ok_pn, name, err_pn = moderation.validate_nickname(str(payload.get("name", "")).strip() or "玩家")
        if not ok_pn:
            self.send_json(400, {"ok": False, "error": err_pn})
            return
        grid = payload.get("grid")
        now = time.time()

        with LOCK:
            self.prune_pvp_rooms_locked(now)
            rm = PVP_ROOMS.get(code)
            if not rm:
                self.send_json(404, {"ok": False, "error": f"房间 {code} 不存在或已过期"})
                return
            if rm["p1"]["playerId"] == pid:
                self.send_json(200, {"ok": True, "room": self._pvp_public_view(rm, "p1")})
                return
            if rm["p2"] is not None and rm["p2"]["playerId"] != pid:
                self.send_json(409, {"ok": False, "error": "该房间已满员（2/2）"})
                return
            if rm["p2"] is None:
                rm["p2"] = self._make_pvp_player(pid, name, grid)
                rm["status"] = "playing"
                rm["events"].append(f"{name} 加入了房间，1v1 对战开始！")
            rm["updatedAt"] = now
            view = self._pvp_public_view(rm, "p2")

        self.send_json(200, {"ok": True, "room": view})

    def handle_pvp_sync_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return

        code = str(payload.get("code", "")).strip().upper()[:8]
        pid = str(payload.get("playerId", "")).strip()[:32]
        now = time.time()

        with LOCK:
            self.prune_pvp_rooms_locked(now)
            rm = PVP_ROOMS.get(code)
            if not rm:
                self.send_json(404, {"ok": False, "error": "对战房间已过期或已关闭"})
                return
            if rm["p1"] and rm["p1"]["playerId"] == pid:
                my_slot, opp_slot = "p1", "p2"
            elif rm["p2"] and rm["p2"]["playerId"] == pid:
                my_slot, opp_slot = "p2", "p1"
            else:
                self.send_json(403, {"ok": False, "error": "你不在该对战房间内"})
                return

            me = rm[my_slot]
            opp = rm.get(opp_slot)
            if "grid" in payload:
                me["grid"] = self._clean_4x4_grid(payload.get("grid"))
            try:
                me["score"] = max(0, int(payload.get("score", me["score"])))
                me["maxTile"] = max(2, int(payload.get("maxTile", me["maxTile"])))
                me["moves"] = max(0, int(payload.get("moves", me["moves"])))
            except (TypeError, ValueError):
                pass
            if payload.get("gameOver"):
                me["gameOver"] = True
            me["updatedAt"] = now
            rm["updatedAt"] = now

            # Queue obstacle attack onto opponent when merging >= 64 (valid power-of-2, cooldown guarded & blocked after game over)
            try:
                atk = int(payload.get("attackPower", 0))
            except (TypeError, ValueError):
                atk = 0
            valid_atk = atk >= 64 and atk <= 65536 and (atk & (atk - 1)) == 0
            if valid_atk and not me["gameOver"] and opp and rm["status"] == "playing" and len(opp["pendingObstacles"]) < 20 and (now - float(me.get("lastAttackAt", 0.0))) >= 0.8:
                me["lastAttackAt"] = now
                perm = atk >= 256
                opp["pendingObstacles"].append({"permanent": perm, "power": atk, "from": me["name"]})
                rm["events"].append(f"{me['name']} 合成 {atk} → 向 {opp['name']} 发射 1 块{'永久' if perm else '临时'}障碍！")
                rm["events"] = rm["events"][-12:]

            # Check disconnect forfeit (>25s silence while opponent is active) & standard victory / double-KO tie-breaker
            if rm["status"] == "playing" and opp:
                opp_silence = now - float(opp.get("updatedAt", now))
                if opp_silence >= PVP_DISCONNECT_TIMEOUT and not me["gameOver"]:
                    rm["status"] = "finished"
                    rm["winner"] = my_slot
                    rm["events"].append(f"{opp['name']} 断线超时，{me['name']} 自动获胜！")
                elif me["gameOver"] and not opp["gameOver"]:
                    rm["status"] = "finished"
                    rm["winner"] = opp_slot
                    rm["events"].append(f"{me['name']} 已无路可走，{opp['name']} 赢得胜利！")
                elif opp["gameOver"] and not me["gameOver"]:
                    rm["status"] = "finished"
                    rm["winner"] = my_slot
                    rm["events"].append(f"{opp['name']} 已无路可走，{me['name']} 赢得胜利！")
                elif me["gameOver"] and opp["gameOver"]:
                    rm["status"] = "finished"
                    if me["score"] > opp["score"]:
                        rm["winner"] = my_slot
                        rm["events"].append(f"双方同回合死局，{me['name']} 凭更高分获胜！")
                    elif opp["score"] > me["score"]:
                        rm["winner"] = opp_slot
                        rm["events"].append(f"双方同回合死局，{opp['name']} 凭更高分获胜！")
                    else:
                        rm["winner"] = "draw"
                        rm["events"].append("双方同回合死局且分数相同，本局平局！")
                if rm["status"] == "finished" and rm.get("eloResult") is None and rm.get("ranked", True):
                    rm["eloResult"] = update_pvp_elo_locked(rm["p1"]["name"], rm["p2"]["name"], rm["winner"])

            # Atomically drain incoming obstacles for this player
            incoming = list(me["pendingObstacles"])
            me["pendingObstacles"] = []
            view = self._pvp_public_view(rm, my_slot)

        self.send_json(200, {"ok": True, "room": view, "incomingObstacles": incoming})

    def handle_admin_analytics_get(self, parsed):
        expected = get_or_init_admin_token()
        qs = parse_qs(parsed.query)
        provided = (self.headers.get("X-Admin-Token") or (qs.get("token", [""])[0] or "")).strip()
        if not provided or not hmac.compare_digest(provided, expected):
            self.send_json(401, {"ok": False, "error": "Unauthorized: invalid admin token"})
            return
        try:
            days = max(1, min(365, int((qs.get("days", ["30"])[0] or "30"))))
        except (TypeError, ValueError):
            days = 30
        env_filter = (qs.get("env", ["all"])[0] or "all").strip().lower()
        summary = DB.get_admin_analytics_summary(days, env_filter=env_filter)
        with LOCK:
            lb_n = load_json(LB_FILE, [])
            lb_s = load_json(LB_SPEEDDEATH_FILE, [])
            profs = load_json(PROFILE_FILE, {})
            fbs = load_json(FEEDBACK_FILE, [])
            supp = load_support_store_locked()
            self.prune_live_games_locked(time.time())
            live_rooms = len(LIVE_GAMES)
            self.prune_pvp_rooms_locked(time.time())
            pvp_rooms = len(PVP_ROOMS)
            lb_daily = load_json(LB_DAILY_FILE, {})
        summary["platformTotals"] = {
            "profilesCount": len(profs) if isinstance(profs, dict) else 0,
            "leaderboardNormalCount": len(lb_n) if isinstance(lb_n, list) else 0,
            "leaderboardSpeedCount": len(lb_s) if isinstance(lb_s, list) else 0,
            "dailyDaysCount": len(lb_daily) if isinstance(lb_daily, dict) else 0,
            "feedbackCount": len(fbs) if isinstance(fbs, list) else 0,
            "supportSessionsCount": len(supp.get("sessions") or {}),
            "activeLiveRooms": live_rooms,
            "activeBotRooms": BOT_ARENA.count(),
            "activePvpRooms": pvp_rooms,
            "uptimeSec": int(time.time() - STARTED_AT),
        }
        self.send_json(200, {"ok": True, "analytics": summary})

    def _is_admin_authed(self, parsed=None):
        expected = get_or_init_admin_token()
        qs = parse_qs(parsed.query) if parsed is not None else {}
        provided = (self.headers.get("X-Admin-Token") or (qs.get("token", [""])[0] or "")).strip()
        return bool(provided and hmac.compare_digest(provided, expected))

    def _read_custom_words_locked(self):
        path = moderation.CUSTOM_WORDS_FILE
        if not os.path.exists(path):
            return []
        out = []
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    w = line.strip()
                    if w and not w.startswith("#") and w not in out:
                        out.append(w)
        except Exception:
            pass
        return out

    def _write_custom_words_locked(self, words):
        path = moderation.CUSTOM_WORDS_FILE
        with open(path, "w", encoding="utf-8") as f:
            for w in words:
                f.write(w + "\n")
        moderation._WORDS_CACHE = None

    def handle_admin_moderation_get(self, parsed):
        if not self._is_admin_authed(parsed):
            self.send_json(401, {"ok": False, "error": "Unauthorized: invalid admin token"})
            return
        with LOCK:
            custom = self._read_custom_words_locked()
        self.send_json(200, {
            "ok": True,
            "builtinCount": len(moderation.BUILTIN_WORDS),
            "totalActive": len(moderation.get_words()),
            "customWords": custom,
        })

    def handle_players_search_get(self, q):
        q_low = q.lower()
        now = time.time()
        with LOCK:
            online_names = set()
            for r in LIVE_GAMES.values():
                if now - r.get("updatedAt", 0) <= LIVE_ROOM_TTL:
                    nm = str(r.get("name", "")).strip().lower()
                    if nm:
                        online_names.add(nm)
            profiles = load_json(PROFILE_FILE, {})
            if not isinstance(profiles, dict):
                profiles = {}
            lb_norm = load_json(LB_FILE, [])
            if not isinstance(lb_norm, list):
                lb_norm = []
            lb_spd = load_json(LB_SPEEDDEATH_FILE, [])
            if not isinstance(lb_spd, list):
                lb_spd = []

            merged = {}
            for k, prof in profiles.items():
                if not isinstance(prof, dict):
                    continue
                name = str(prof.get("name") or k).strip()
                if not name:
                    continue
                pdata = prof.get("data") or {}
                merged[name.lower()] = {
                    "name": name,
                    "avatar": prof.get("avatar") or "tile2048",
                    "title": prof.get("title") or "",
                    "bestScore": int(pdata.get("bestScore", 0)),
                    "bestTile": int(pdata.get("bestTile", 2)),
                    "hasAccount": True,
                    "online": name.lower() in online_names,
                }
            for e in lb_norm:
                if not isinstance(e, dict):
                    continue
                name = str(e.get("name", "")).strip()
                if not name:
                    continue
                lk = name.lower()
                sc = int(e.get("score", 0))
                mt = int(e.get("maxTile", 2))
                if lk in merged:
                    merged[lk]["bestScore"] = max(merged[lk]["bestScore"], sc)
                    merged[lk]["bestTile"] = max(merged[lk]["bestTile"], mt)
                else:
                    merged[lk] = {
                        "name": name,
                        "avatar": e.get("avatar") or "tile2048",
                        "title": "",
                        "bestScore": sc,
                        "bestTile": mt,
                        "hasAccount": False,
                        "online": lk in online_names,
                    }
            for e in lb_spd:
                if not isinstance(e, dict):
                    continue
                name = str(e.get("name", "")).strip()
                if not name:
                    continue
                lk = name.lower()
                if lk not in merged:
                    merged[lk] = {
                        "name": name,
                        "avatar": e.get("avatar") or "tile2048",
                        "title": "",
                        "bestScore": int(e.get("score", 0)),
                        "bestTile": int(e.get("maxTile", 2)),
                        "hasAccount": False,
                        "online": lk in online_names,
                    }

        items = []
        for lk, item in merged.items():
            if not q_low or q_low in lk:
                items.append(item)
        items.sort(key=lambda x: (1 if x["online"] else 0, 1 if x["hasAccount"] else 0, x["bestScore"]), reverse=True)
        self.send_json(200, {"ok": True, "players": items[:12], "totalMatched": len(items)})

    def handle_admin_health_get(self, parsed):
        if not self._is_admin_authed(parsed):
            self.send_json(401, {"ok": False, "error": "Unauthorized: invalid admin token"})
            return
        now = time.time()
        db_path = getattr(DB, "db_path", os.path.join(BASE_DIR, "game2048.db"))
        db_size_kb = round(os.path.getsize(db_path) / 1024.0, 1) if os.path.exists(db_path) else 0.0
        with LOCK:
            profiles = load_json(PROFILE_FILE, {})
            acc_cnt = len(profiles) if isinstance(profiles, dict) else 0
            live_cnt = sum(1 for r in LIVE_GAMES.values() if now - r.get("updatedAt", 0) <= LIVE_ROOM_TTL)
            pvp_cnt = sum(1 for r in PVP_ROOMS.values() if now - r.get("updatedAt", 0) <= PVP_ROOM_TTL)
            lb_n = load_json(LB_FILE, [])
            lb_s = load_json(LB_SPEEDDEATH_FILE, [])
            lb_d = load_json(LB_DAILY_FILE, {})
            lb_w = load_json(LB_WEEKLY_FILE, {})
            lb_b = load_json(LB_BLITZ_FILE, [])
            daily_cnt = sum(len(v) for v in lb_d.values() if isinstance(v, list)) if isinstance(lb_d, dict) else 0
            weekly_cnt = sum(len(v) for v in lb_w.values() if isinstance(v, list)) if isinstance(lb_w, dict) else 0
        self.send_json(200, {
            "ok": True,
            "version": APP_VERSION,
            "uptimeSec": int(max(0, now - STARTED_AT)),
            "dbSizeKb": db_size_kb,
            "staticCacheEntries": len(self._STATIC_CACHE),
            "accountsCount": acc_cnt,
            "liveRoomsCount": live_cnt,
            "pvpRoomsCount": pvp_cnt,
            "activeSensitiveWords": len(moderation.get_words()),
            "botRooms": BOT_ARENA.get_room_summaries(now),
            "leaderboardCounts": {
                "normal": len(lb_n) if isinstance(lb_n, list) else 0,
                "speeddeath": len(lb_s) if isinstance(lb_s, list) else 0,
                "daily": daily_cnt,
                "weekly": weekly_cnt,
                "blitz": len(lb_b) if isinstance(lb_b, list) else 0,
            },
        })

    def handle_admin_prune_post(self):
        if not self._is_admin_authed():
            self.send_json(401, {"ok": False, "error": "Unauthorized: invalid admin token"})
            return
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                payload = {}
        except Exception:
            payload = {}
        try:
            days = int(payload.get("days", 90))
        except Exception:
            days = 90
        days = max(7, min(365, days))
        deleted = DB.prune_old_records(retention_days=days)
        db_path = getattr(DB, "db_path", os.path.join(BASE_DIR, "game2048.db"))
        db_size_kb = round(os.path.getsize(db_path) / 1024.0, 1) if os.path.exists(db_path) else 0.0
        self.send_json(200, {"ok": True, "retentionDays": days, "deleted": int(deleted), "dbSizeKb": db_size_kb})

    def handle_admin_moderation_post(self):
        if not self._is_admin_authed():
            self.send_json(401, {"ok": False, "error": "Unauthorized: invalid admin token"})
            return
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return

        action = str(payload.get("action", "")).strip().lower()
        if action == "test":
            sample = str(payload.get("text", "")).strip()
            ok, err = moderation.check_text(sample)
            self.send_json(200, {"ok": True, "passed": ok, "reason": err})
            return

        word = re.sub(r"[\r\n]+", "", str(payload.get("word", ""))).strip()[:40]
        if not word:
            self.send_json(400, {"ok": False, "error": "请输入敏感词"})
            return

        with LOCK:
            custom = self._read_custom_words_locked()
            if action == "add":
                if word not in custom:
                    custom.append(word)
                    self._write_custom_words_locked(custom)
            elif action == "remove":
                custom = [w for w in custom if w != word]
                self._write_custom_words_locked(custom)
            else:
                self.send_json(400, {"ok": False, "error": "未知操作"})
                return
        self.send_json(200, {
            "ok": True,
            "builtinCount": len(moderation.BUILTIN_WORDS),
            "totalActive": len(moderation.get_words()),
            "customWords": custom,
        })

    def handle_admin_reports_get(self, parsed):
        if not self._is_admin_authed(parsed):
            self.send_json(401, {"ok": False, "error": "Unauthorized: invalid admin token"})
            return
        qs = parse_qs(parsed.query)
        st = (qs.get("status", ["open"])[0] or "open").strip().lower()
        self.send_json(200, {
            "ok": True,
            "reports": DB.list_ugc_reports(status=st, limit=60),
            "securityLogs": DB.list_security_events(limit=40),
        })

    def handle_admin_report_resolve_post(self):
        if not self._is_admin_authed():
            self.send_json(401, {"ok": False, "error": "Unauthorized: invalid admin token"})
            return
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        rid = str(payload.get("id", "")).strip()[:32]
        action = str(payload.get("action", "dismiss")).strip().lower()
        new_st = "resolved" if action == "delete_content" else "dismissed"
        rep = DB.resolve_ugc_report(rid, new_status=new_st)
        if not rep:
            self.send_json(404, {"ok": False, "error": "Report not found"})
            return
        content_deleted = False
        if action == "delete_content":
            tt = rep.get("target_type", "")
            tid = rep.get("target_id", "")
            if tt == "workshop" and tid:
                content_deleted = DB.delete_workshop_level(tid)
            elif tt == "plaza" and tid:
                with LOCK:
                    msgs = load_json(PLAZA_FILE, [])
                    if isinstance(msgs, list):
                        kept = [m for m in msgs if not (isinstance(m, dict) and str(m.get("id", "")) == tid)]
                        if len(kept) != len(msgs):
                            save_json(PLAZA_FILE, kept)
                            content_deleted = True
        self.send_json(200, {"ok": True, "id": rid, "status": new_st, "contentDeleted": content_deleted})

    def handle_plaza_get(self, parsed=None):
        if not is_public_plaza_enabled():
            self.send_json(200, {"ok": True, "disabled": True, "messages": []})
            return
        blocked = set()
        raw_tok = self._get_request_session_token(None)
        if raw_tok:
            uk = DB.lookup_session(hash_session_token(raw_tok))
            if uk:
                blocked = set(DB.list_blocked_users(uk))
        elif parsed is not None:
            viewer = (parse_qs(parsed.query).get("viewer", [""])[0] or "").strip().lower()
            if viewer:
                blocked = set(DB.list_blocked_users(viewer))
        with LOCK:
            msgs = load_json(PLAZA_FILE, [])
            if not isinstance(msgs, list):
                msgs = []
        if blocked:
            msgs = [m for m in msgs if not (isinstance(m, dict) and str(m.get("name", "")).strip().lower() in blocked)]
        self.send_json(200, {"ok": True, "messages": msgs[:40]})

    def handle_plaza_post(self):
        if not is_public_plaza_enabled():
            self.send_json(403, {"ok": False, "error": "当前版本已暂停公开留言广场"})
            return
        try:
            payload = self.read_json_body(max_bytes=98304)
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        raw_name = str(payload.get("name", "")).strip() or "匿名玩家"
        ok_n, name, err_n = moderation.validate_nickname(raw_name)
        if not ok_n:
            self.send_json(400, {"ok": False, "error": err_n})
            return
        text = str(payload.get("text", "")).strip()[:140]
        if not text:
            self.send_json(400, {"ok": False, "error": "留言内容不能为空"})
            return
        ok_t, err_t = moderation.check_text(text)
        if not ok_t:
            self.send_json(400, {"ok": False, "error": err_t})
            return
        ok_av, av, _ = moderation.validate_avatar(str(payload.get("avatar", "")))
        if not ok_av:
            av = "tile2048"
        try:
            best_score = max(0, int(payload.get("bestScore", 0)))
            best_tile = max(0, int(payload.get("bestTile", 0)))
        except (TypeError, ValueError):
            best_score, best_tile = 0, 0
        item = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "avatar": av,
            "text": text,
            "bestScore": best_score,
            "bestTile": best_tile,
            "likes": 0,
            "time": datetime.datetime.now().strftime("%m-%d %H:%M"),
        }
        with LOCK:
            msgs = load_json(PLAZA_FILE, [])
            if not isinstance(msgs, list):
                msgs = []
            msgs.insert(0, item)
            msgs = msgs[:60]
            save_json(PLAZA_FILE, msgs)
        self.send_json(200, {"ok": True, "message": item, "messages": msgs[:40]})

    def handle_plaza_like_post(self):
        try:
            payload = self.read_json_body()
            if not isinstance(payload, dict):
                raise ValueError("Invalid body")
        except Exception:
            self.send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        mid = str(payload.get("id", "")).strip()[:24]
        if not mid:
            self.send_json(400, {"ok": False, "error": "缺少留言 ID"})
            return
        with LOCK:
            msgs = load_json(PLAZA_FILE, [])
            if not isinstance(msgs, list):
                msgs = []
            target = None
            for m in msgs:
                if isinstance(m, dict) and str(m.get("id", "")) == mid:
                    m["likes"] = int(m.get("likes", 0)) + 1
                    target = m
                    break
            if not target:
                self.send_json(404, {"ok": False, "error": "未找到该留言"})
                return
            save_json(PLAZA_FILE, msgs)
        self.send_json(200, {"ok": True, "id": mid, "likes": target["likes"]})

    def log_message(self, fmt, *args):
        p = getattr(self, "path", "")
        if "/api/health" in p or "/api/live/" in p or "/api/support/messages" in p or "/api/telemetry/" in p or "/api/pvp/sync" in p:
            return
        write_log(f"[{self.log_date_time_string()}] {fmt % args}")


class RobustThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 64

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, socket.timeout, TimeoutError)):
            return
        write_log(f"[ERROR] client={client_address} err={exc!r}")


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8248
    bind = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
    threading.Thread(target=telegram_reply_poller, daemon=True).start()
    BOT_ARENA.start_background_loop()
    server = RobustThreadingHTTPServer((bind, port), GameHandler)
    write_log(f"2048 server listening on http://{bind}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
