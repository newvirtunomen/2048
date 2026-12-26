#!/usr/bin/env python3
"""Modular SQLite persistence layer for 2048 telemetry, error logs, and community workshop."""

import contextlib
import json
import math
import os
import sqlite3
import threading
import time
import uuid

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "game2048.db")
DB_LOCK = threading.Lock()


class GameDatabase:
    def __init__(self, db_path=DEFAULT_DB_PATH):
        self.db_path = db_path
        self.init_schema()
        self.prune_old_records(retention_days=90)

    @contextlib.contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self):
        with DB_LOCK:
            with self._connect() as conn:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS telemetry_events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        event_type TEXT NOT NULL,
                        category TEXT NOT NULL DEFAULT '',
                        label TEXT NOT NULL DEFAULT '',
                        value_num REAL NOT NULL DEFAULT 0,
                        session_id TEXT NOT NULL DEFAULT '',
                        created_at INTEGER NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_te_type_time ON telemetry_events(event_type, created_at);
                    CREATE INDEX IF NOT EXISTS idx_te_cat ON telemetry_events(category);
                    CREATE INDEX IF NOT EXISTS idx_te_session ON telemetry_events(session_id);

                    CREATE TABLE IF NOT EXISTS client_errors (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        message TEXT NOT NULL,
                        source TEXT NOT NULL DEFAULT '',
                        line_no INTEGER NOT NULL DEFAULT 0,
                        col_no INTEGER NOT NULL DEFAULT 0,
                        ua TEXT NOT NULL DEFAULT '',
                        created_at INTEGER NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_err_time ON client_errors(created_at DESC);

                    CREATE TABLE IF NOT EXISTS workshop_levels (
                        id TEXT PRIMARY KEY,
                        author TEXT NOT NULL,
                        title TEXT NOT NULL,
                        board_size INTEGER NOT NULL,
                        spawn4_prob REAL NOT NULL DEFAULT 0.1,
                        goal_tile INTEGER NOT NULL DEFAULT 2048,
                        matrix_json TEXT NOT NULL,
                        plays INTEGER NOT NULL DEFAULT 0,
                        clears INTEGER NOT NULL DEFAULT 0,
                        likes INTEGER NOT NULL DEFAULT 0,
                        created_at INTEGER NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_ws_created ON workshop_levels(created_at DESC);
                    CREATE INDEX IF NOT EXISTS idx_ws_plays ON workshop_levels(plays DESC);

                    CREATE TABLE IF NOT EXISTS auth_sessions (
                        token_hash TEXT PRIMARY KEY,
                        user_key TEXT NOT NULL,
                        created_at INTEGER NOT NULL,
                        expires_at INTEGER NOT NULL,
                        last_used_at INTEGER NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_sess_user ON auth_sessions(user_key);
                    CREATE INDEX IF NOT EXISTS idx_sess_exp ON auth_sessions(expires_at);

                    CREATE TABLE IF NOT EXISTS ugc_reports (
                        id TEXT PRIMARY KEY,
                        target_type TEXT NOT NULL,
                        target_id TEXT NOT NULL,
                        target_author TEXT NOT NULL DEFAULT '',
                        reason TEXT NOT NULL,
                        reporter TEXT NOT NULL DEFAULT 'guest',
                        snippet TEXT NOT NULL DEFAULT '',
                        status TEXT NOT NULL DEFAULT 'open',
                        created_at INTEGER NOT NULL,
                        resolved_at INTEGER NOT NULL DEFAULT 0
                    );
                    CREATE INDEX IF NOT EXISTS idx_rep_status_time ON ugc_reports(status, created_at DESC);

                    CREATE TABLE IF NOT EXISTS user_blocks (
                        blocker_key TEXT NOT NULL,
                        blocked_key TEXT NOT NULL,
                        created_at INTEGER NOT NULL,
                        PRIMARY KEY (blocker_key, blocked_key)
                    );

                    CREATE TABLE IF NOT EXISTS security_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        event_type TEXT NOT NULL,
                        actor TEXT NOT NULL DEFAULT '',
                        ip TEXT NOT NULL DEFAULT '',
                        detail TEXT NOT NULL DEFAULT '',
                        created_at INTEGER NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_sec_time ON security_logs(created_at DESC);
                    """
                )
                # Safe non-destructive migrations for existing databases
                for alter_sql in (
                    "ALTER TABLE workshop_levels ADD COLUMN likes INTEGER NOT NULL DEFAULT 0",
                    "ALTER TABLE telemetry_events ADD COLUMN env TEXT NOT NULL DEFAULT 'prod'",
                ):
                    try:
                        conn.execute(alter_sql)
                    except sqlite3.OperationalError:
                        pass

    def prune_old_records(self, retention_days=90):
        cutoff = int(time.time()) - max(1, int(retention_days or 90)) * 86400
        deleted = 0
        with DB_LOCK:
            with self._connect() as conn:
                c1 = conn.execute("DELETE FROM telemetry_events WHERE created_at < ?", (cutoff,)).rowcount
                c2 = conn.execute("DELETE FROM client_errors WHERE created_at < ?", (cutoff,)).rowcount
                c3 = conn.execute("DELETE FROM security_logs WHERE created_at < ?", (cutoff,)).rowcount
                c4 = conn.execute("DELETE FROM auth_sessions WHERE expires_at < ?", (int(time.time()),)).rowcount
                deleted = max(0, int(c1 or 0)) + max(0, int(c2 or 0)) + max(0, int(c3 or 0)) + max(0, int(c4 or 0))
            if deleted > 0:
                try:
                    vconn = sqlite3.connect(self.db_path, timeout=10.0, isolation_level=None, check_same_thread=False)
                    try:
                        vconn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                        vconn.execute("VACUUM;")
                    finally:
                        vconn.close()
                except Exception:
                    pass
        return deleted

    def record_telemetry(self, event_type, category="", label="", value_num=0.0, session_id="", env="prod"):
        now = int(time.time())
        et = str(event_type or "").strip()[:32]
        if not et:
            return False
        cat = str(category or "").strip()[:40]
        lbl = str(label or "").strip()[:64]
        sid = str(session_id or "").strip()[:40]
        env_s = "dev" if str(env or "").strip().lower() in ("dev", "test", "local") else "prod"
        try:
            vnum = float(value_num or 0)
            if not math.isfinite(vnum):
                vnum = 0.0
        except (TypeError, ValueError):
            vnum = 0.0
        with DB_LOCK:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO telemetry_events (event_type, category, label, value_num, session_id, created_at, env) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (et, cat, lbl, vnum, sid, now, env_s),
                )
        return True

    def create_session(self, token_hash, user_key, ttl_seconds=30 * 86400):
        now = int(time.time())
        exp = now + max(300, int(ttl_seconds))
        uk = str(user_key or "").strip().lower()[:32]
        with DB_LOCK:
            with self._connect() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO auth_sessions (token_hash, user_key, created_at, expires_at, last_used_at) VALUES (?, ?, ?, ?, ?)",
                    (str(token_hash), uk, now, exp, now),
                )
                # Cap active sessions per user at 12 (evict oldest)
                conn.execute(
                    "DELETE FROM auth_sessions WHERE user_key = ? AND token_hash NOT IN "
                    "(SELECT token_hash FROM auth_sessions WHERE user_key = ? ORDER BY last_used_at DESC LIMIT 12)",
                    (uk, uk),
                )
        return exp

    def lookup_session(self, token_hash):
        if not token_hash:
            return None
        now = int(time.time())
        with DB_LOCK:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT user_key, expires_at FROM auth_sessions WHERE token_hash = ?",
                    (str(token_hash),),
                ).fetchone()
                if not row:
                    return None
                if int(row["expires_at"]) < now:
                    conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (str(token_hash),))
                    return None
                conn.execute("UPDATE auth_sessions SET last_used_at = ? WHERE token_hash = ?", (now, str(token_hash)))
                return str(row["user_key"])

    def revoke_session(self, token_hash=None, user_key=None):
        with DB_LOCK:
            with self._connect() as conn:
                if token_hash:
                    conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (str(token_hash),))
                if user_key:
                    conn.execute("DELETE FROM auth_sessions WHERE user_key = ?", (str(user_key).strip().lower(),))

    def rename_session_user(self, old_key, new_key):
        with DB_LOCK:
            with self._connect() as conn:
                conn.execute("UPDATE auth_sessions SET user_key = ? WHERE user_key = ?", (new_key.lower(), old_key.lower()))
                conn.execute("UPDATE OR IGNORE user_blocks SET blocker_key = ? WHERE blocker_key = ?", (new_key.lower(), old_key.lower()))
                conn.execute("UPDATE OR IGNORE user_blocks SET blocked_key = ? WHERE blocked_key = ?", (new_key.lower(), old_key.lower()))

    def record_security_event(self, event_type, actor="", ip="", detail=""):
        now = int(time.time())
        with DB_LOCK:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO security_logs (event_type, actor, ip, detail, created_at) VALUES (?, ?, ?, ?, ?)",
                    (str(event_type)[:32], str(actor)[:32], str(ip)[:48], str(detail)[:240], now),
                )

    def list_security_events(self, limit=40):
        lim = max(1, min(100, int(limit or 40)))
        with DB_LOCK:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT id, event_type, actor, ip, detail, created_at FROM security_logs ORDER BY created_at DESC LIMIT ?",
                    (lim,),
                ).fetchall()
        return [dict(r) for r in rows]

    def create_ugc_report(self, target_type, target_id, target_author, reason, reporter="guest", snippet=""):
        rid = "rep_" + uuid.uuid4().hex[:10]
        now = int(time.time())
        tt = str(target_type or "").strip().lower()[:24]
        if tt not in ("plaza", "workshop", "dm", "profile", "live"):
            return None
        tid = str(target_id or "").strip()[:48]
        tauth = str(target_author or "").strip()[:32]
        rsn = str(reason or "").strip()[:120] or "inappropriate"
        rep = str(reporter or "guest").strip()[:32]
        snip = str(snippet or "").strip()[:200]
        with DB_LOCK:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO ugc_reports (id, target_type, target_id, target_author, reason, reporter, snippet, status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?)",
                    (rid, tt, tid, tauth, rsn, rep, snip, now),
                )
        return {"id": rid, "targetType": tt, "targetId": tid, "targetAuthor": tauth, "reason": rsn, "status": "open", "createdAt": now}

    def list_ugc_reports(self, status="open", limit=60):
        lim = max(1, min(100, int(limit or 60)))
        with DB_LOCK:
            with self._connect() as conn:
                if status in ("open", "resolved", "dismissed"):
                    rows = conn.execute(
                        "SELECT * FROM ugc_reports WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                        (status, lim),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM ugc_reports ORDER BY created_at DESC LIMIT ?",
                        (lim,),
                    ).fetchall()
        return [dict(r) for r in rows]

    def resolve_ugc_report(self, report_id, new_status="resolved"):
        st = "dismissed" if new_status == "dismissed" else "resolved"
        now = int(time.time())
        with DB_LOCK:
            with self._connect() as conn:
                row = conn.execute("SELECT * FROM ugc_reports WHERE id = ?", (str(report_id),)).fetchone()
                if not row:
                    return None
                conn.execute("UPDATE ugc_reports SET status = ?, resolved_at = ? WHERE id = ?", (st, now, str(report_id)))
                return dict(row)

    def delete_workshop_level(self, level_id):
        with DB_LOCK:
            with self._connect() as conn:
                cur = conn.execute("DELETE FROM workshop_levels WHERE id = ?", (str(level_id or "").strip()[:32],))
                return cur.rowcount > 0

    def set_user_block(self, blocker_key, blocked_key, blocked=True):
        bk = str(blocker_key or "").strip().lower()[:32]
        tk = str(blocked_key or "").strip().lower()[:32]
        if not bk or not tk or bk == tk:
            return False
        now = int(time.time())
        with DB_LOCK:
            with self._connect() as conn:
                if blocked:
                    conn.execute(
                        "INSERT OR REPLACE INTO user_blocks (blocker_key, blocked_key, created_at) VALUES (?, ?, ?)",
                        (bk, tk, now),
                    )
                else:
                    conn.execute("DELETE FROM user_blocks WHERE blocker_key = ? AND blocked_key = ?", (bk, tk))
        return True

    def list_blocked_users(self, blocker_key):
        bk = str(blocker_key or "").strip().lower()[:32]
        if not bk:
            return []
        with DB_LOCK:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT blocked_key FROM user_blocks WHERE blocker_key = ? ORDER BY created_at DESC LIMIT 100",
                    (bk,),
                ).fetchall()
        return [str(r["blocked_key"]) for r in rows]

    def is_blocked_between(self, user_a, user_b):
        ka = str(user_a or "").strip().lower()[:32]
        kb = str(user_b or "").strip().lower()[:32]
        if not ka or not kb:
            return False
        with DB_LOCK:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT 1 FROM user_blocks WHERE (blocker_key = ? AND blocked_key = ?) OR (blocker_key = ? AND blocked_key = ?) LIMIT 1",
                    (ka, kb, kb, ka),
                ).fetchone()
        return row is not None

    def delete_user_blocks(self, user_key):
        uk = str(user_key or "").strip().lower()[:32]
        with DB_LOCK:
            with self._connect() as conn:
                conn.execute("DELETE FROM user_blocks WHERE blocker_key = ? OR blocked_key = ?", (uk, uk))

    def record_client_error(self, message, source="", line_no=0, col_no=0, ua=""):
        now = int(time.time())
        msg = str(message or "").strip()[:400]
        if not msg:
            return False
        src = str(source or "").strip()[:200]
        ua_s = str(ua or "").strip()[:160]
        try:
            ln = max(0, int(line_no or 0))
            cn = max(0, int(col_no or 0))
        except (TypeError, ValueError):
            ln, cn = 0, 0
        with DB_LOCK:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO client_errors (message, source, line_no, col_no, ua, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (msg, src, ln, cn, ua_s, now),
                )
        return True

    def create_workshop_level(self, author, title, board_size, spawn4_prob, goal_tile, matrix):
        lvl_id = "ws_" + uuid.uuid4().hex[:10]
        now = int(time.time())
        clean_author = str(author or "").strip()[:16] or "匿名创作者"
        clean_title = str(title or "").strip()[:28] or "未命名关卡"
        n = max(3, min(6, int(board_size or 4)))
        prob4 = max(0.0, min(0.5, float(spawn4_prob if spawn4_prob is not None else 0.1)))
        goal = max(16, min(65536, int(goal_tile or 2048)))
        mat_json = json.dumps(matrix, separators=(",", ":"))
        with DB_LOCK:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO workshop_levels
                    (id, author, title, board_size, spawn4_prob, goal_tile, matrix_json, plays, clears, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
                    """,
                    (lvl_id, clean_author, clean_title, n, prob4, goal, mat_json, now),
                )
        return {
            "id": lvl_id,
            "author": clean_author,
            "title": clean_title,
            "boardSize": n,
            "spawn4Prob": prob4,
            "goalTile": goal,
            "matrix": matrix,
            "plays": 0,
            "clears": 0,
            "likes": 0,
            "createdAt": now,
        }

    def list_workshop_levels(self, limit=40, sort="new"):
        lim = max(1, min(100, int(limit or 40)))
        order_sql = "likes DESC, plays DESC, created_at DESC" if sort == "hot" else "created_at DESC"
        with DB_LOCK:
            with self._connect() as conn:
                rows = conn.execute(
                    f"SELECT id, author, title, board_size, spawn4_prob, goal_tile, matrix_json, plays, clears, likes, created_at "
                    f"FROM workshop_levels ORDER BY {order_sql} LIMIT ?",
                    (lim,),
                ).fetchall()
        out = []
        for r in rows:
            try:
                mat = json.loads(r["matrix_json"])
            except Exception:
                continue
            out.append({
                "id": r["id"],
                "author": r["author"],
                "title": r["title"],
                "boardSize": r["board_size"],
                "spawn4Prob": r["spawn4_prob"],
                "goalTile": r["goal_tile"],
                "matrix": mat,
                "plays": r["plays"],
                "clears": r["clears"],
                "likes": r["likes"],
                "createdAt": r["created_at"],
            })
        return out

    def like_workshop_level(self, level_id):
        lid = str(level_id or "").strip()[:32]
        if not lid:
            return False, 0
        with DB_LOCK:
            with self._connect() as conn:
                cur = conn.execute("UPDATE workshop_levels SET likes = likes + 1 WHERE id = ?", (lid,))
                if cur.rowcount <= 0:
                    return False, 0
                row = conn.execute("SELECT likes FROM workshop_levels WHERE id = ?", (lid,)).fetchone()
                return True, int(row["likes"]) if row else 0

    def increment_workshop_stat(self, level_id, cleared=False):
        lid = str(level_id or "").strip()[:32]
        if not lid:
            return False
        with DB_LOCK:
            with self._connect() as conn:
                if cleared:
                    cur = conn.execute("UPDATE workshop_levels SET clears = clears + 1 WHERE id = ?", (lid,))
                else:
                    cur = conn.execute("UPDATE workshop_levels SET plays = plays + 1 WHERE id = ?", (lid,))
                return cur.rowcount > 0

    def get_admin_analytics_summary(self, days=30, env_filter="all"):
        since = int(time.time()) - max(1, int(days or 30)) * 86400
        ef = str(env_filter or "all").strip().lower()
        if ef not in ("all", "prod", "dev"):
            ef = "all"
        env_clause = "" if ef == "all" else " AND env = ?"
        base_params = (since,) if ef == "all" else (since, ef)
        with DB_LOCK:
            with self._connect() as conn:
                env_rows = conn.execute(
                    "SELECT env, COUNT(*) AS c FROM telemetry_events WHERE created_at >= ? GROUP BY env",
                    (since,),
                ).fetchall()
                env_breakdown = {"prod": 0, "dev": 0}
                for er in env_rows:
                    ek = str(er["env"] or "prod").lower()
                    env_breakdown[ek] = env_breakdown.get(ek, 0) + int(er["c"] or 0)

                total_events = conn.execute(
                    f"SELECT COUNT(*) AS c FROM telemetry_events WHERE created_at >= ?{env_clause}", base_params
                ).fetchone()["c"]
                unique_sessions = conn.execute(
                    f"SELECT COUNT(DISTINCT session_id) AS c FROM telemetry_events WHERE created_at >= ?{env_clause} AND session_id != ''",
                    base_params,
                ).fetchone()["c"]

                # 1. Mode usage
                mode_rows = conn.execute(
                    f"SELECT category, COUNT(*) AS cnt FROM telemetry_events "
                    f"WHERE event_type = 'mode_start' AND created_at >= ?{env_clause} GROUP BY category ORDER BY cnt DESC",
                    base_params,
                ).fetchall()
                total_modes = sum(r["cnt"] for r in mode_rows)
                mode_usage = [
                    {
                        "mode": r["category"] or "unknown",
                        "count": r["cnt"],
                        "ratePct": round((r["cnt"] / total_modes) * 100, 1) if total_modes else 0.0,
                    }
                    for r in mode_rows
                ]

                # 2. Challenge completion rate
                ch_starts = conn.execute(
                    f"SELECT COUNT(*) AS c FROM telemetry_events WHERE event_type = 'challenge_start' AND created_at >= ?{env_clause}",
                    base_params,
                ).fetchone()["c"]
                ch_done = conn.execute(
                    f"SELECT COUNT(*) AS c FROM telemetry_events WHERE event_type = 'challenge_complete' AND created_at >= ?{env_clause}",
                    base_params,
                ).fetchone()["c"]
                challenge_rate = round((ch_done / ch_starts) * 100, 1) if ch_starts else 0.0

                # 3. Share rate & channel conversion
                share_opens = conn.execute(
                    f"SELECT COUNT(*) AS c FROM telemetry_events WHERE event_type = 'share_open' AND created_at >= ?{env_clause}",
                    base_params,
                ).fetchone()["c"]
                share_actions = conn.execute(
                    f"SELECT category, COUNT(*) AS cnt FROM telemetry_events "
                    f"WHERE event_type = 'share_action' AND created_at >= ?{env_clause} GROUP BY category ORDER BY cnt DESC",
                    base_params,
                ).fetchall()
                share_visits = conn.execute(
                    f"SELECT category, COUNT(*) AS cnt FROM telemetry_events "
                    f"WHERE event_type = 'share_visit' AND created_at >= ?{env_clause} GROUP BY category ORDER BY cnt DESC",
                    base_params,
                ).fetchall()
                total_share_actions = sum(r["cnt"] for r in share_actions)
                share_visit_map = {r["category"]: r["cnt"] for r in share_visits}
                share_channels = [
                    {
                        "channel": r["category"] or "direct",
                        "shares": r["cnt"],
                        "visits": share_visit_map.get(r["category"], 0),
                        "conversionPct": round((share_visit_map.get(r["category"], 0) / r["cnt"]) * 100, 1) if r["cnt"] else 0.0,
                    }
                    for r in share_actions
                ]
                share_rate = round((total_share_actions / unique_sessions) * 100, 1) if unique_sessions else 0.0

                # 4. Friend invite conversion
                invite_sent = conn.execute(
                    f"SELECT COUNT(*) AS c FROM telemetry_events WHERE event_type = 'friend_invite_sent' AND created_at >= ?{env_clause}",
                    base_params,
                ).fetchone()["c"]
                invite_conv = conn.execute(
                    f"SELECT COUNT(*) AS c FROM telemetry_events WHERE event_type = 'friend_invite_visit' AND created_at >= ?{env_clause}",
                    base_params,
                ).fetchone()["c"]
                invite_rate = round((invite_conv / invite_sent) * 100, 1) if invite_sent else 0.0

                # 5. User exit locations
                exit_rows = conn.execute(
                    f"SELECT category, label, COUNT(*) AS cnt FROM telemetry_events "
                    f"WHERE event_type = 'page_exit' AND created_at >= ?{env_clause} GROUP BY category, label ORDER BY cnt DESC LIMIT 15",
                    base_params,
                ).fetchall()
                total_exits = sum(r["cnt"] for r in exit_rows)
                exit_locations = [
                    {
                        "location": f"{r['category'] or 'unknown'} / {r['label'] or '-'}",
                        "count": r["cnt"],
                        "ratePct": round((r["cnt"] / total_exits) * 100, 1) if total_exits else 0.0,
                    }
                    for r in exit_rows
                ]

                # 6. Feature usage
                feat_rows = conn.execute(
                    f"SELECT category, COUNT(*) AS cnt, COUNT(DISTINCT session_id) AS u_sess FROM telemetry_events "
                    f"WHERE event_type = 'feature_use' AND created_at >= ?{env_clause} GROUP BY category ORDER BY cnt DESC",
                    base_params,
                ).fetchall()
                feature_usage = [
                    {
                        "feature": r["category"] or "other",
                        "count": r["cnt"],
                        "sessionRatePct": round((r["u_sess"] / unique_sessions) * 100, 1) if unique_sessions else 0.0,
                    }
                    for r in feat_rows
                ]

                # 7. Performance metrics
                perf_rows = conn.execute(
                    f"SELECT category, AVG(value_num) AS avg_v, MAX(value_num) AS max_v, COUNT(*) AS cnt "
                    f"FROM telemetry_events WHERE event_type = 'perf_metric' AND created_at >= ?{env_clause} GROUP BY category",
                    base_params,
                ).fetchall()
                performance = [
                    {
                        "metric": r["category"],
                        "avg": round(r["avg_v"] or 0, 1),
                        "max": round(r["max_v"] or 0, 1),
                        "samples": r["cnt"],
                    }
                    for r in perf_rows
                ]

                # 8. Client errors
                err_total = conn.execute(
                    "SELECT COUNT(*) AS c FROM client_errors WHERE created_at >= ?", (since,)
                ).fetchone()["c"]
                recent_errs = conn.execute(
                    "SELECT message, source, line_no, col_no, created_at FROM client_errors "
                    "WHERE created_at >= ? ORDER BY created_at DESC LIMIT 20",
                    (since,),
                ).fetchall()
                errors = [
                    {
                        "message": r["message"],
                        "source": r["source"],
                        "line": r["line_no"],
                        "col": r["col_no"],
                        "createdAt": r["created_at"],
                    }
                    for r in recent_errs
                ]

                workshop_count = conn.execute("SELECT COUNT(*) AS c FROM workshop_levels").fetchone()["c"]

        return {
            "windowDays": days,
            "envFilter": ef,
            "envBreakdown": env_breakdown,
            "totalEvents": total_events,
            "uniqueSessions": unique_sessions,
            "modeUsage": mode_usage,
            "challengeCompletion": {
                "starts": ch_starts,
                "completions": ch_done,
                "ratePct": challenge_rate,
            },
            "shareStats": {
                "opens": share_opens,
                "totalActions": total_share_actions,
                "shareRatePct": share_rate,
                "channels": share_channels,
            },
            "inviteStats": {
                "sent": invite_sent,
                "visits": invite_conv,
                "conversionPct": invite_rate,
            },
            "exitLocations": exit_locations,
            "featureUsage": feature_usage,
            "performance": performance,
            "errors": {
                "total": err_total,
                "recent": errors,
            },
            "workshopCount": workshop_count,
        }
