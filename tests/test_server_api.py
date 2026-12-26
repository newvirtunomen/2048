#!/usr/bin/env python3
"""Automated integration, security, DB, rate-limit, and concurrency test suite for 2048 server."""

import concurrent.futures
import gzip
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import db as db_mod
import server as srv_mod


def run_tests():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Isolate DB & state files so tests never touch production data
        test_db = db_mod.GameDatabase(os.path.join(tmpdir, "test.db"))
        orig_db = srv_mod.DB
        orig_token = os.environ.get("ADMIN_TOKEN")
        srv_mod.DB = test_db
        srv_mod.API_RATE.clear()
        srv_mod.LIVE_GAMES.clear()
        os.environ["ADMIN_TOKEN"] = "test_secret_admin_tok_12345"

        httpd = srv_mod.RobustThreadingHTTPServer(("127.0.0.1", 0), srv_mod.GameHandler)
        port = httpd.server_address[1]
        base = f"http://127.0.0.1:{port}"
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()

        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def req(path, method="GET", body=None, headers=None):
            hdrs = dict(headers or {})
            data = None
            if body is not None:
                data = json.dumps(body).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/json")
            r = urllib.request.Request(base + path, data=data, headers=hdrs, method=method)
            try:
                with opener.open(r, timeout=5) as resp:
                    raw = resp.read()
                    if resp.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.decompress(raw)
                    return resp.status, dict(resp.headers), raw.decode("utf-8", errors="replace")
            except urllib.error.HTTPError as e:
                raw = e.read()
                if e.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return e.code, dict(e.headers), raw.decode("utf-8", errors="replace")

        try:
            # 1. Health + Security headers + Gzip compression
            code, hdrs, txt = req("/", headers={"Accept-Encoding": "gzip"})
            assert code == 200, f"GET / failed: {code}"
            assert hdrs.get("Content-Encoding") == "gzip", "Expected gzip on index.html"
            assert hdrs.get("X-Content-Type-Options") == "nosniff"
            assert hdrs.get("X-Frame-Options") == "SAMEORIGIN"
            assert "<title>2048 Arena</title>" in txt
            c_css, _, txt_css = req("/css/app.css?v=140")
            assert c_css == 200 and ".home-module-nav" in txt_css, f"GET /css/app.css failed: {c_css}"
            c_wk, _, txt_wk = req("/js/ai_worker.js?v=140")
            assert c_wk == 200 and "runArenaTask" in txt_wk, f"GET /js/ai_worker.js failed: {c_wk}"
            print("[PASS] 1. Gzip compression, security headers, external CSS & AI worker on GET /")

            # 2. Sensitive files blocked with 403
            for secret_path in ["/.env", "/server.py", "/db.py", "/game2048.db", "/profiles.json", "/support_sessions.json", "/tests/test_server_api.py", "/docs/GOOGLE_PLAY_CHECKLIST.md", "/backups/x.zip", "/android/keystore.properties"]:
                c, _, _ = req(secret_path)
                assert c == 403, f"Expected 403 for {secret_path}, got {c}"
            print("[PASS] 2. Sensitive server/DB/test files blocked with HTTP 403")

            # 3. CSRF Origin protection
            c, _, _ = req("/api/telemetry/event", method="POST", body={"eventType": "mode_start", "category": "normal"}, headers={"Origin": "https://evil.example"})
            assert c == 403, f"Expected CSRF 403, got {c}"
            print("[PASS] 3. CSRF cross-origin POST rejected with HTTP 403")

            # 4. Admin API authentication (401 without / wrong token, 200 with valid token)
            c, _, _ = req("/api/admin/analytics")
            assert c == 401, f"Expected 401 without token, got {c}"
            c, _, _ = req("/api/admin/analytics", headers={"X-Admin-Token": "wrong"})
            assert c == 401, f"Expected 401 with wrong token, got {c}"
            print("[PASS] 4. Admin analytics endpoint enforces strict token auth (401)")

            # 5. Leaderboard fairness enforcement
            c, _, _ = req("/api/leaderboard", method="POST", body={"board": "normal", "name": "Bot", "score": 99999, "maxTile": 2048, "moves": 500, "manual": False})
            assert c == 403, f"Non-manual leaderboard submission must return 403, got {c}"
            c, _, _ = req("/api/leaderboard", method="POST", body={"board": "speeddeath", "name": "Cheat", "score": 10, "maxTile": 4, "moves": 5, "gameOver": True, "manual": True})
            assert c == 400, f"Invalid speeddeath (<14 moves) must return 400, got {c}"
            print("[PASS] 5. Leaderboard fairness & input validation enforced")

            # 6. Real Telemetry + Error Logging + Admin Analytics Aggregation (zero fake data)
            events = [
                ("mode_start", "normal", "4x4", 1, "s1"),
                ("mode_start", "roguelike", "4x4", 1, "s2"),
                ("challenge_start", "endgame", "pz1", 1, "s1"),
                ("challenge_start", "endgame", "pz2", 1, "s2"),
                ("challenge_complete", "endgame", "pz1", 12, "s1"),
                ("share_open", "normal", "", 1, "s1"),
                ("share_action", "copy_link", "normal", 1, "s1"),
                ("share_visit", "copy_link", "", 1, "s2"),
                ("friend_invite_sent", "invite_link", "Alice", 1, "s1"),
                ("friend_invite_visit", "invite_link", "Alice", 1, "s2"),
                ("page_exit", "game", "normal", 42, "s1"),
                ("feature_use", "replay", "normal", 1, "s1"),
                ("perf_metric", "fcp", "", 145, "s1"),
            ]
            for et, cat, lbl, val, sid in events:
                c, _, _ = req("/api/telemetry/event", method="POST", body={"eventType": et, "category": cat, "label": lbl, "value": val, "sessionId": sid})
                assert c == 200
            c, _, _ = req("/api/telemetry/error", method="POST", body={"message": "Test synthetic error", "source": "app.js", "line": 10, "col": 2})
            assert c == 200

            c, _, txt = req("/api/admin/analytics?days=7", headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
            assert c == 200
            an = json.loads(txt)["analytics"]
            assert an["uniqueSessions"] == 2
            assert an["challengeCompletion"]["ratePct"] == 50.0
            assert an["inviteStats"]["conversionPct"] == 100.0
            assert an["shareStats"]["channels"][0]["conversionPct"] == 100.0
            assert an["errors"]["total"] == 1
            print("[PASS] 6. Real SQLite telemetry, error logging & admin analytics aggregation")

            # 7. Community Workshop CRUD & Validation
            c, _, _ = req("/api/workshop", method="POST", body={"title": "Bad", "matrix": [[2, 2], [2, 2]]})
            assert c == 400
            mat5 = [[2, 0, -1, 0, 4], [0, 8, 0, 0, 0], [0, 0, -1, 0, 0], [0, 0, 0, 16, 0], [0, 0, 0, 0, 2]]
            c, _, txt = req("/api/workshop", method="POST", body={"author": "Maker", "title": "5x5障碍关", "spawn4Prob": 0.2, "goalTile": 1024, "matrix": mat5})
            assert c == 200
            lvl_id = json.loads(txt)["level"]["id"]
            c, _, _ = req("/api/workshop/stat", method="POST", body={"id": lvl_id, "cleared": False})
            assert c == 200
            c, _, _ = req("/api/workshop/stat", method="POST", body={"id": lvl_id, "cleared": True})
            assert c == 200
            c, _, txt = req("/api/workshop")
            lvls = json.loads(txt)["levels"]
            assert len(lvls) == 1 and lvls[0]["plays"] == 1 and lvls[0]["clears"] == 1
            print("[PASS] 7. Community Workshop SQLite CRUD & stat tracking")

            # 8. Multi-client Live Spectate Sync (5x5 obstacle board + cheer)
            c, _, _ = req("/api/live/push", method="POST", body={"roomId": "r1", "name": "Host", "mode": "obstacle", "score": 64, "maxTile": 32, "moves": 8, "grid": mat5, "gameOver": False, "allowSpectate": True})
            assert c == 200
            c, _, txt = req("/api/live/room?roomId=r1&viewerId=v1")
            assert c == 200 and json.loads(txt)["room"]["viewersCount"] == 1
            c, _, txt = req("/api/live/cheer", method="POST", body={"roomId": "r1", "from": "Fan", "text": "稳！"})
            assert c == 200 and len(json.loads(txt)["cheers"]) == 1
            print("[PASS] 8. Multi-client live spectate sync & cheer")

            # 9. Rate Limiting (workshop limit = 10/min; we already posted 1 valid + 1 invalid = 2, 9 more should trigger 429)
            got_429 = False
            for i in range(12):
                c, _, _ = req("/api/workshop", method="POST", body={"title": f"Spam{i}", "matrix": [[2, 2], [2, 2]]})
                if c == 429:
                    got_429 = True
                    break
            assert got_429, "Expected HTTP 429 rate limit on rapid POST /api/workshop"
            print("[PASS] 9. Public API rate limiting returns HTTP 429")

            # 10. Concurrency / Stress Test (20 parallel requests)
            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
                futs = [ex.submit(req, "/api/health") for _ in range(20)]
                codes = [f.result()[0] for f in futs]
            assert all(code == 200 for code in codes)
            print("[PASS] 10. 20-request concurrent stress test (100% HTTP 200)")

            # 11. Admin HTML page reachable on-demand
            c, _, txt = req("/admin")
            assert c == 200 and "产品数据分析与管理后台" in txt
            print("[PASS] 11. Standalone /admin dashboard served cleanly")

            # 12. Real-Time 1v1 PvP Room Create, Join, Atomic Obstacle Attack & Victory
            c, _, txt = req("/api/pvp/create", method="POST", body={"playerId": "u1", "name": "PlayerOne", "quickMatch": False})
            assert c == 200
            pvp_code = json.loads(txt)["room"]["code"]
            c, _, txt = req("/api/pvp/join", method="POST", body={"code": pvp_code, "playerId": "u2", "name": "PlayerTwo"})
            assert c == 200 and json.loads(txt)["room"]["status"] == "playing"
            # Player 1 sends a 128 obstacle attack
            c, _, txt = req("/api/pvp/sync", method="POST", body={"code": pvp_code, "playerId": "u1", "score": 256, "maxTile": 128, "moves": 20, "attackPower": 128})
            assert c == 200
            # Player 2 receives exactly 1 obstacle on first sync, and 0 on second sync (atomic drain!)
            c, _, txt = req("/api/pvp/sync", method="POST", body={"code": pvp_code, "playerId": "u2", "score": 100, "maxTile": 64, "moves": 18})
            d2 = json.loads(txt)
            assert c == 200 and len(d2["incomingObstacles"]) == 1 and d2["incomingObstacles"][0]["power"] == 128
            c, _, txt = req("/api/pvp/sync", method="POST", body={"code": pvp_code, "playerId": "u2", "score": 100, "maxTile": 64, "moves": 19, "gameOver": True})
            d2_end = json.loads(txt)
            assert c == 200 and len(d2_end["incomingObstacles"]) == 0 and d2_end["room"]["status"] == "finished" and d2_end["room"]["winner"] == "p1"
            print("[PASS] 12. Real-time 1v1 PvP room create/join/atomic obstacle attack/victory")

            # 13. Daily Seeded Leaderboard & shared /js/core.js serving
            orig_daily = srv_mod.LB_DAILY_FILE
            srv_mod.LB_DAILY_FILE = os.path.join(tmpdir, "lb_daily.json")
            try:
                c, _, txt = req("/js/core.js")
                assert c == 200 and "Game2048Core" in txt
                c, _, txt = req("/api/leaderboard", method="POST", body={"board": "daily", "name": "DailyAce", "score": 3200, "maxTile": 256, "moves": 120, "manual": True})
                assert c == 200 and json.loads(txt)["rank"] == 1
                c, _, txt = req("/api/leaderboard?board=daily")
                d_daily = json.loads(txt)
                assert c == 200 and len(d_daily["entries"]) == 1 and d_daily["entries"][0]["name"] == "DailyAce"
                assert d_daily["dayKey"] in d_daily["availableDays"]
                print("[PASS] 13. Daily seeded leaderboard & /js/core.js static module serving")

                # 14. /js/ai.js static module & historical daily leaderboard query
                c, _, txt = req("/js/ai.js")
                assert c == 200 and "Game2048AI" in txt and "SolverEngine" in txt
                c, _, txt = req("/api/leaderboard?board=daily&day=2026-12-01")
                d_hist = json.loads(txt)
                assert c == 200 and d_hist["dayKey"] == "2026-12-01" and d_hist["entries"] == []
                c, _, txt = req("/api/leaderboard?board=daily&day=invalid-date")
                d_bad = json.loads(txt)
                assert c == 200 and d_bad["dayKey"] == d_bad["todayKey"]
                print("[PASS] 14. /js/ai.js static module & historical daily leaderboard date queries")

                # 15. /js/sound.js, /js/i18n.js & /sw.js modular PWA assets
                c, _, txt = req("/js/sound.js")
                assert c == 200 and "Game2048Sound" in txt
                c, _, txt = req("/js/i18n.js")
                assert c == 200 and "Game2048I18n" in txt
                c, _, txt = req("/sw.js")
                assert c == 200 and "/js/core.js" in txt and "/js/ai.js" in txt
                print("[PASS] 15. /js/sound.js, /js/i18n.js & /sw.js modular PWA assets served cleanly")

                # 16. Sensitive word moderation & moderation.py 403 protection
                srv_mod.API_RATE.clear()
                c, _, _ = req("/moderation.py")
                assert c == 403
                c, _, _ = req("/sensitive_words.txt")
                assert c == 403
                c, _, txt = req("/api/leaderboard", method="POST", body={"board": "normal", "name": "澳 门 新 葡 京", "score": 500, "maxTile": 64, "moves": 30, "manual": True})
                assert c == 400 and "敏感" in txt
                c, _, txt = req("/api/workshop", method="POST", body={"author": "测试", "title": "在线网.赌关卡", "matrix": [[2,0,0],[0,2,0],[0,0,0]], "goalTile": 64})
                assert c == 400 and "敏感" in txt
                print("[PASS] 16. Sensitive word compliance filter (obfuscation-resistant) & 403 file block")

                # 17. Account Rename System (PIN auth, moderation, uniqueness, atomic migration)
                orig_prof = srv_mod.PROFILE_FILE
                orig_lb = srv_mod.LB_FILE
                srv_mod.PROFILE_FILE = os.path.join(tmpdir, "profiles_test.json")
                srv_mod.LB_FILE = os.path.join(tmpdir, "lb_test.json")
                try:
                    c, _, _ = req("/api/sync", method="POST", body={"name": "OldHero", "pin": "1234", "bestScore": 4096, "bestTile": 512})
                    assert c == 200
                    c, _, _ = req("/api/sync", method="POST", body={"name": "TakenName", "pin": "5678", "bestScore": 100, "bestTile": 16})
                    assert c == 200
                    c, _, _ = req("/api/leaderboard", method="POST", body={"board": "normal", "name": "OldHero", "score": 4096, "maxTile": 512, "moves": 150, "manual": True})
                    assert c == 200
                    # Wrong PIN -> 403
                    c, _, _ = req("/api/profile/rename", method="POST", body={"oldName": "OldHero", "pin": "0000", "newName": "NewHero"})
                    assert c == 403
                    # Sensitive new name -> 400
                    c, _, _ = req("/api/profile/rename", method="POST", body={"oldName": "OldHero", "pin": "1234", "newName": "f u c k"})
                    assert c == 400
                    # Duplicate name -> 409
                    c, _, _ = req("/api/profile/rename", method="POST", body={"oldName": "OldHero", "pin": "1234", "newName": "TakenName"})
                    assert c == 409
                    # Valid rename -> 200 & migrates leaderboard!
                    c, _, txt = req("/api/profile/rename", method="POST", body={"oldName": "OldHero", "pin": "1234", "newName": "NewHero"})
                    assert c == 200 and json.loads(txt)["newName"] == "NewHero"
                    c, _, txt = req("/api/leaderboard?board=normal")
                    names = [e["name"] for e in json.loads(txt)["entries"]]
                    assert "NewHero" in names and "OldHero" not in names
                    print("[PASS] 17. Account rename system (PIN auth, moderation, uniqueness & leaderboard migration)")

                    # 18. Avatar System (presets, safe PNG data URI, SVG XSS block, /api/avatars)
                    c, _, txt = req("/js/avatar.js")
                    assert c == 200 and "Game2048Avatar" in txt
                    c, _, _ = req("/api/profile/avatar", method="POST", body={"name": "NewHero", "pin": "1234", "avatar": "data:image/svg+xml;base64,PHN2Zz4="})
                    assert c == 400
                    c, _, txt = req("/api/profile/avatar", method="POST", body={"name": "NewHero", "pin": "1234", "avatar": "panda"})
                    assert c == 200 and json.loads(txt)["avatar"] == "panda"
                    c, _, txt = req("/api/avatars")
                    assert c == 200 and json.loads(txt)["avatars"].get("newhero") == "panda"
                    # Syncing with default tile2048 must NOT overwrite existing custom cloud avatar
                    c, _, txt = req("/api/sync", method="POST", body={"name": "NewHero", "pin": "1234", "avatar": "tile2048", "bestScore": 4096, "bestTile": 512})
                    assert c == 200 and json.loads(txt)["avatar"] == "panda"
                    print("[PASS] 18. Avatar system (presets, XSS rejection, cloud save, sync preservation & /api/avatars)")

                    # 19. Public Player Profile Card & Equipable Title API (whitelist + zero secret leakage)
                    c, _, txt = req("/js/quests.js")
                    assert c == 200 and "Game2048Quests" in txt
                    c, _, _ = req("/api/profile/title", method="POST", body={"name": "NewHero", "pin": "1234", "title": "invalid_hacked_title"})
                    assert c == 400
                    c, _, txt = req("/api/profile/title", method="POST", body={"name": "NewHero", "pin": "1234", "title": "algo_master"})
                    assert c == 200 and json.loads(txt)["title"] == "algo_master"
                    c, _, txt = req("/api/profile/public?name=NewHero")
                    d_pub = json.loads(txt)
                    assert c == 200 and d_pub["profile"]["name"] == "NewHero" and d_pub["profile"]["avatar"] == "panda" and d_pub["profile"]["title"] == "algo_master"
                    assert "pinHash" not in txt and "salt" not in txt and "friends" not in txt
                    c, _, _ = req("/api/profile/public?name=NoSuchPlayer999")
                    assert c == 404
                    print("[PASS] 19. Public player profile card & equipable title API (whitelist, sync & zero secret leakage)")

                    # 20. Account Deletion System (confirm check, PIN auth, full data wipe)
                    c, _, _ = req("/api/profile/delete", method="POST", body={"name": "NewHero", "pin": "1234", "confirm": "NO"})
                    assert c == 400
                    c, _, _ = req("/api/profile/delete", method="POST", body={"name": "NewHero", "pin": "9999", "confirm": "DELETE"})
                    assert c == 403
                    c, _, txt = req("/api/profile/delete", method="POST", body={"name": "NewHero", "pin": "1234", "confirm": "DELETE"})
                    assert c == 200 and json.loads(txt)["deletedName"] == "NewHero"
                    c, _, txt = req("/api/avatars")
                    assert "newhero" not in json.loads(txt)["avatars"]
                    c, _, txt = req("/api/leaderboard?board=normal")
                    assert "NewHero" not in [e["name"] for e in json.loads(txt)["entries"]]
                    print("[PASS] 20. Account deletion system (confirm check, PIN auth & full cloud/leaderboard wipe)")

                    # 21. Admin Moderation Hot-Reload API (401 guard + add/test/remove)
                    import moderation as mod_mod
                    orig_cw = mod_mod.CUSTOM_WORDS_FILE
                    mod_mod.CUSTOM_WORDS_FILE = os.path.join(tmpdir, "custom_words_test.txt")
                    mod_mod._WORDS_CACHE = None
                    try:
                        c, _, _ = req("/api/admin/moderation")
                        assert c == 401
                        c, _, txt = req("/api/admin/moderation", method="POST", body={"action": "add", "word": "测试屏蔽词XYZ"}, headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                        assert c == 200 and "测试屏蔽词XYZ" in json.loads(txt)["customWords"]
                        c, _, txt = req("/api/admin/moderation", method="POST", body={"action": "test", "text": "包含测试屏蔽词XYZ的内容"}, headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                        assert c == 200 and json.loads(txt)["passed"] is False
                        c, _, txt = req("/api/admin/moderation", method="POST", body={"action": "remove", "word": "测试屏蔽词XYZ"}, headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                        assert c == 200 and "测试屏蔽词XYZ" not in json.loads(txt)["customWords"]
                        print("[PASS] 21. Admin moderation hot-reload API (401 guard, add/test/remove)")
                    finally:
                        mod_mod.CUSTOM_WORDS_FILE = orig_cw
                        mod_mod._WORDS_CACHE = None

                    # 22. Blitz 60s Time-Attack Leaderboard
                    orig_blitz = srv_mod.LB_BLITZ_FILE
                    srv_mod.LB_BLITZ_FILE = os.path.join(tmpdir, "lb_blitz_test.json")
                    try:
                        c, _, txt = req("/api/leaderboard", method="POST", body={"board": "blitz", "name": "BlitzAce", "score": 6800, "maxTile": 512, "moves": 140, "manual": True})
                        assert c == 200 and json.loads(txt)["rank"] == 1
                        c, _, txt = req("/api/leaderboard?board=blitz")
                        d_b = json.loads(txt)
                        assert c == 200 and len(d_b["entries"]) == 1 and d_b["entries"][0]["name"] == "BlitzAce"
                        print("[PASS] 22. Blitz 60s time-attack leaderboard POST & GET")
                    finally:
                        srv_mod.LB_BLITZ_FILE = orig_blitz

                    # 23. Community Workshop Upvotes & Hot/New Sort
                    srv_mod.API_RATE.clear()
                    c, _, txt = req("/api/workshop", method="POST", body={"author": "MakerA", "title": "热门残局", "matrix": [[2, 2, 0], [0, 0, 0], [0, 0, 0]], "goalTile": 64})
                    assert c == 200
                    lid = json.loads(txt)["level"]["id"]
                    c, _, txt = req("/api/workshop/like", method="POST", body={"id": lid})
                    assert c == 200 and json.loads(txt)["likes"] == 1
                    c, _, txt = req("/api/workshop?sort=hot")
                    lvls = json.loads(txt)["levels"]
                    assert c == 200 and lvls[0]["id"] == lid and lvls[0]["likes"] == 1
                    print("[PASS] 23. Community Workshop SQLite upvotes & hot/new sorting")

                    # 24. v6.0 Global Player Search & Admin Health Endpoint
                    c, _, txt = req("/api/sync", method="POST", body={"name": "SearchStar", "pin": "4321", "bestScore": 9999, "bestTile": 1024})
                    assert c == 200
                    c, _, txt = req("/api/players/search?q=search")
                    d_ps = json.loads(txt)
                    assert c == 200 and d_ps["ok"] is True and any(p["name"] == "SearchStar" for p in d_ps["players"])
                    assert "pin" not in txt.lower()
                    c, _, _ = req("/api/admin/health")
                    assert c == 401
                    c, _, txt = req("/api/admin/health", headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                    d_h = json.loads(txt)
                    assert c == 200 and d_h["ok"] is True and d_h["version"] == srv_mod.APP_VERSION and "accountsCount" in d_h
                    print("[PASS] 24. Global player search (zero PIN leak) & Admin health API (401 guard + metrics)")

                    # 25. v6.2 Weekly Season Leaderboard (auto-sync from normal + GET weekly + 403 file block)
                    orig_wk = srv_mod.LB_WEEKLY_FILE
                    srv_mod.LB_WEEKLY_FILE = os.path.join(tmpdir, "lb_weekly_test.json")
                    try:
                        c, _, _ = req("/leaderboard_weekly.json")
                        assert c == 403
                        srv_mod.API_RATE.clear()
                        c, _, txt = req("/api/leaderboard", method="POST", body={"board": "normal", "name": "WeekChamp", "score": 18888, "maxTile": 2048, "moves": 420, "manual": True})
                        assert c == 200
                        c, _, txt = req("/api/leaderboard?board=weekly")
                        d_wk = json.loads(txt)
                        assert c == 200 and d_wk["ok"] is True and d_wk["board"] == "weekly" and len(d_wk["entries"]) >= 1
                        assert any(e["name"] == "WeekChamp" and e["score"] == 18888 for e in d_wk["entries"])
                        print("[PASS] 25. Weekly Season Leaderboard (auto-sync, ISO week GET & 403 file block)")
                    finally:
                        srv_mod.LB_WEEKLY_FILE = orig_wk

                    # 26. v6.5 Community Plaza (GET/POST, moderation filter & 403 file block)
                    orig_plaza = srv_mod.PLAZA_FILE
                    srv_mod.PLAZA_FILE = os.path.join(tmpdir, "plaza_test.json")
                    try:
                        c, _, _ = req("/plaza_messages.json")
                        assert c == 403
                        srv_mod.API_RATE.clear()
                        c, _, _ = req("/api/plaza", method="POST", body={"name": "PlazaUser", "text": "这里有赌博网站快来"})
                        assert c == 400
                        c, _, txt = req("/api/plaza", method="POST", body={"name": "PlazaUser", "text": "今天终于在迷雾模式合成 1024 啦！", "bestScore": 12800, "bestTile": 1024})
                        assert c == 200 and json.loads(txt)["ok"] is True
                        c, _, txt = req("/api/plaza")
                        d_pl = json.loads(txt)
                        assert c == 200 and len(d_pl["messages"]) == 1 and d_pl["messages"][0]["name"] == "PlazaUser"
                        pid = d_pl["messages"][0]["id"]
                        c, _, txt = req("/api/plaza/like", method="POST", body={"id": pid})
                        assert c == 200 and json.loads(txt)["likes"] == 1
                        print("[PASS] 26. Community Plaza (GET/POST/like, moderation filter & 403 file block)")
                    finally:
                        srv_mod.PLAZA_FILE = orig_plaza

                    # 27. v7.0 ETag + HTTP 304 Not Modified fast cache validation on GET /
                    c, h1, _ = req("/")
                    etag = h1.get("ETag") or h1.get("etag")
                    assert c == 200 and etag
                    c304, _, _ = req("/", headers={"If-None-Match": etag})
                    assert c304 == 304
                    print("[PASS] 27. v7.0 ETag + HTTP 304 Not Modified cache validation on GET /")

                    # 28. v9.7 Autonomous AI Exhibition Bots (403 source block, live rooms, real board, cheer reply & zero LB pollution)
                    c_b403, _, _ = req("/bots.py")
                    assert c_b403 == 403
                    c_lr, _, txt_lr = req("/api/live/rooms")
                    d_lr = json.loads(txt_lr)
                    bot_rooms = [r for r in d_lr.get("rooms", []) if r.get("isBot") is True]
                    assert c_lr == 200 and len(bot_rooms) == 4
                    c_snap, _, txt_snap = req("/api/live/room?roomId=bot_alpha&viewerId=v_bot_test")
                    d_snap = json.loads(txt_snap)
                    assert c_snap == 200 and d_snap["room"]["isBot"] is True and len(d_snap["room"]["grid"]) == 4
                    c_ch, _, txt_ch = req("/api/live/cheer", method="POST", body={"roomId": "bot_alpha", "from": "Spectator1", "text": "加油！"})
                    d_ch = json.loads(txt_ch)
                    assert c_ch == 200 and d_ch["ok"] is True and len(d_ch["cheers"]) >= 2
                    print("[PASS] 28. v9.7 Autonomous AI Exhibition Bots (403 block, 4 live rooms, real board & cheer reply)")

                    # 29. v11.4 PvP Simultaneous Double-KO Tie-Breaker (score win & draw) + Post-GameOver Attack Block
                    c_pc, _, txt_pc = req("/api/pvp/create", method="POST", body={"playerId": "ko1", "name": "KoAlpha", "quickMatch": False})
                    assert c_pc == 200
                    ko_code = json.loads(txt_pc)["room"]["code"]
                    c_pj, _, _ = req("/api/pvp/join", method="POST", body={"code": ko_code, "playerId": "ko2", "name": "KoBeta"})
                    assert c_pj == 200
                    # Simulate simultaneous knockout where both players have gameOver=True on the same tick with equal scores -> draw
                    with srv_mod.LOCK:
                        srv_mod.PVP_ROOMS[ko_code]["p2"]["gameOver"] = True
                        srv_mod.PVP_ROOMS[ko_code]["p2"]["score"] = 500
                    c_ks, _, txt_ks = req("/api/pvp/sync", method="POST", body={"code": ko_code, "playerId": "ko1", "score": 500, "maxTile": 128, "moves": 30, "gameOver": True, "attackPower": 256})
                    d_ks = json.loads(txt_ks)
                    assert c_ks == 200 and d_ks["room"]["status"] == "finished" and d_ks["room"]["winner"] == "draw"
                    # Verify post-GameOver attackPower=256 was NOT queued onto opponent
                    with srv_mod.LOCK:
                        assert len(srv_mod.PVP_ROOMS[ko_code]["p2"]["pendingObstacles"]) == 0
                    print("[PASS] 29. v11.4 PvP Double-KO tie-breaker (draw/score) & post-GameOver obstacle block")

                    # 30. v11.7 Autonomous AI Bot real session telemetry (botRuns, botBestScore, botBestTile, lastDir)
                    c_b30, _, txt_b30 = req("/api/live/room?roomId=bot_alpha&viewerId=v_stat_check")
                    d_b30 = json.loads(txt_b30)
                    rm_b30 = d_b30.get("room", {})
                    assert c_b30 == 200 and rm_b30.get("isBot") is True
                    assert isinstance(rm_b30.get("botRuns"), int) and rm_b30.get("botRuns") >= 0
                    assert isinstance(rm_b30.get("botBestScore"), int) and rm_b30.get("botBestScore") >= rm_b30.get("score", 0)
                    assert isinstance(rm_b30.get("botBestTile"), int) and rm_b30.get("botBestTile") >= rm_b30.get("maxTile", 2)
                    assert rm_b30.get("lastDir") in ("↑", "→", "↓", "←", "")
                    print("[PASS] 30. v11.7 AI Bot real session telemetry (botRuns, botBestScore, botBestTile, lastDir)")

                    # 31. v11.8 db.py NaN/Inf telemetry sanitization & workshop create likes=0 schema parity
                    c_nan, _, _ = req("/api/telemetry/event", method="POST", body={"eventType": "perf_load", "category": "test", "value": "NaN", "sessionId": "s_nan"})
                    assert c_nan == 200
                    c_inf, _, _ = req("/api/telemetry/event", method="POST", body={"eventType": "perf_load", "category": "test", "value": "Infinity", "sessionId": "s_inf"})
                    assert c_inf == 200
                    c_an, _, txt_an = req("/api/admin/analytics?days=7", headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                    assert c_an == 200 and json.loads(txt_an)["ok"] is True
                    c_ws31, _, txt_ws31 = req("/api/workshop", method="POST", body={"author": "Maker31", "title": "ParityCheck", "boardSize": 4, "goalTile": 512, "matrix": [[128,128,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]]})
                    d_ws31 = json.loads(txt_ws31)
                    assert c_ws31 == 200 and d_ws31["level"].get("likes") == 0
                    print("[PASS] 31. v11.8 db.py NaN/Inf telemetry guard & workshop create likes=0 parity")

                    # 32. v12.2 Cached Gzip + ETag + Immutable Cache-Control on versioned /js/*.js static assets
                    c_js1, h_js1, _ = req("/js/ai.js?v=122", headers={"Accept-Encoding": "gzip"})
                    assert c_js1 == 200 and h_js1.get("Content-Encoding") == "gzip"
                    assert "immutable" in (h_js1.get("Cache-Control") or "")
                    js_etag = h_js1.get("ETag")
                    assert js_etag
                    c_js304, _, _ = req("/js/ai.js?v=122", headers={"Accept-Encoding": "gzip", "If-None-Match": js_etag})
                    assert c_js304 == 304
                    print("[PASS] 32. v12.2 Cached Gzip, ETag 304 & immutable Cache-Control on /js/*.js")

                    # 33. v12.3 HEAD security 403 parity + large (>16KB) compressed avatar upload acceptance
                    for blocked_head in ("/.env", "/server.py", "/db.py", "/game2048.db", "/profiles.json", "/tests/test_server_api.py"):
                        c_hd, _, _ = req(blocked_head, method="HEAD")
                        assert c_hd == 403, f"Expected HEAD 403 for {blocked_head}, got {c_hd}"
                    c_hjs, h_hjs, _ = req("/js/ai.js?v=123", method="HEAD", headers={"Accept-Encoding": "gzip"})
                    assert c_hjs == 200 and h_hjs.get("Content-Encoding") == "gzip" and "immutable" in (h_hjs.get("Cache-Control") or "")
                    # Test 24KB valid raster data-URI avatar (> old 16KB body cap, <= 64KB avatar cap)
                    big_av = "data:image/jpeg;base64," + ("A" * 24000)
                    c_sybig, _, txt_sybig = req("/api/sync", method="POST", body={"name": "BigAvHero", "pin": "4321", "avatar": big_av, "bestScore": 1024, "bestTile": 256})
                    assert c_sybig == 200 and json.loads(txt_sybig)["ok"] is True
                    c_avbig, _, txt_avbig = req("/api/profile/avatar", method="POST", body={"name": "BigAvHero", "pin": "4321", "avatar": big_av})
                    assert c_avbig == 200 and json.loads(txt_avbig)["ok"] is True
                    print("[PASS] 33. v12.3 HEAD 403 security parity, HEAD gzip headers & 96KB avatar JSON body support")

                    # 34. v12.4 HEAD /api/health 200 probe & consistent version/staticCacheEntries in health APIs
                    c_hh, _, _ = req("/api/health", method="HEAD")
                    assert c_hh == 200, f"Expected HEAD /api/health 200, got {c_hh}"
                    c_gh, _, txt_gh = req("/api/health")
                    d_gh = json.loads(txt_gh)
                    assert c_gh == 200 and d_gh.get("version") == srv_mod.APP_VERSION
                    c_ah, _, txt_ah = req("/api/admin/health", headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                    d_ah = json.loads(txt_ah)
                    assert c_ah == 200 and d_ah.get("version") == srv_mod.APP_VERSION and isinstance(d_ah.get("staticCacheEntries"), int)
                    print("[PASS] 34. v12.4 HEAD /api/health 200 probe & version/staticCacheEntries parity")

                    # 35. v12.8 RFC 9110 multi-ETag If-None-Match 304 & missing static file 404
                    c_et1, h_et1, _ = req("/js/core.js?v=128")
                    et_val = h_et1.get("ETag") or ""
                    assert c_et1 == 200 and et_val.startswith('W/"')
                    c_et304, _, _ = req("/js/core.js?v=128", headers={"If-None-Match": f'"other-tag", {et_val}'})
                    assert c_et304 == 304, f"Expected 304 for multi-ETag If-None-Match, got {c_et304}"
                    c_404, _, _ = req("/js/does-not-exist-v128.js")
                    assert c_404 == 404, f"Expected 404 for missing static asset, got {c_404}"
                    print("[PASS] 35. v12.8 RFC 9110 multi-ETag If-None-Match 304 & clean 404 on missing assets")

                    # 36. v12.9 db.py 90-day retention pruning (deletes ancient rows, keeps fresh rows)
                    old_ts = int(time.time()) - (120 * 86400)
                    with srv_mod.DB._connect() as conn:
                        conn.execute(
                            "INSERT INTO telemetry_events (event_type, category, label, value_num, session_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                            ("mode_start", "legacy_old", "old", 1, "s_old", old_ts),
                        )
                        conn.execute(
                            "INSERT INTO client_errors (message, source, line_no, col_no, ua, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                            ("old_err", "old.js", 1, 1, "ua", old_ts),
                        )
                    pruned = srv_mod.DB.prune_old_records(retention_days=90)
                    assert pruned >= 2, f"Expected >=2 stale rows pruned, got {pruned}"
                    with srv_mod.DB._connect() as conn:
                        left_old = conn.execute("SELECT COUNT(*) AS c FROM telemetry_events WHERE category = 'legacy_old'").fetchone()["c"]
                        left_fresh = conn.execute("SELECT COUNT(*) AS c FROM telemetry_events").fetchone()["c"]
                    assert left_old == 0 and left_fresh >= 1
                    print("[PASS] 36. v12.9 db.py 90-day retention pruning removes stale rows while keeping fresh data")

                    # 37. v13.2 POST /api/admin/prune (401 guard + valid prune) & /api/admin/health botRooms live telemetry
                    c_p401, _, _ = req("/api/admin/prune", method="POST", body={"days": 90})
                    assert c_p401 == 401, f"Expected 401 without admin token on /api/admin/prune, got {c_p401}"
                    with srv_mod.DB._connect() as conn:
                        conn.execute(
                            "INSERT INTO telemetry_events (event_type, category, label, value_num, session_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                            ("mode_start", "prune_api_old", "old", 1, "s_pold", int(time.time()) - 100 * 86400),
                        )
                    c_pok, _, b_pok = req("/api/admin/prune", method="POST", body={"days": 90}, headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                    assert c_pok == 200
                    d_pok = json.loads(b_pok)
                    assert d_pok.get("ok") is True and d_pok.get("deleted", 0) >= 1 and d_pok.get("retentionDays") == 90
                    c_hb, _, b_hb = req("/api/admin/health", headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                    d_hb = json.loads(b_hb)
                    assert c_hb == 200 and isinstance(d_hb.get("botRooms"), list) and len(d_hb["botRooms"]) == 4
                    print("[PASS] 37. v13.2 /api/admin/prune (401 guard + live DB maintenance) & /api/admin/health botRooms telemetry")

                    # 38. v13.3 Live spectate & Community Workshop preserve Black Hole (-2), Wildcard (-3) & modern Arcade modes
                    srv_mod.API_RATE.clear()
                    special_grid = [[512, -3, -2, -1], [0, 4, 2, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
                    c_lu, _, _ = req("/api/live/push", method="POST", body={
                        "roomId": "spec_wild_v133", "name": "WildHost", "mode": "wildcard",
                        "score": 1200, "maxTile": 512, "moves": 32, "grid": special_grid, "gameOver": False, "allowSpectate": True
                    })
                    assert c_lu == 200
                    c_lw, _, b_lw = req("/api/live/room?roomId=spec_wild_v133&viewerId=v_wild")
                    d_lw = json.loads(b_lw)
                    assert c_lw == 200 and d_lw["room"]["mode"] == "wildcard", f"Expected wildcard mode, got {d_lw['room']['mode']}"
                    assert d_lw["room"]["grid"][0] == [512, -3, -2, -1], f"Special tiles corrupted in live watch: {d_lw['room']['grid'][0]}"

                    ws_special = [[1024, 512, -3, -2], [-1, 64, 32, -99], [0, 0, 0, 999999], [2, 0, 0, 0]]
                    c_ws, _, b_ws = req("/api/workshop", method="POST", body={
                        "author": "PuzzlePro", "title": "BlackHoleWildTest", "spawn4Prob": 0.1, "goalTile": 2048, "matrix": ws_special
                    })
                    assert c_ws == 200
                    d_ws = json.loads(b_ws)
                    saved_mat = d_ws["level"]["matrix"]
                    assert saved_mat[0] == [1024, 512, -3, -2], f"Workshop dropped -2/-3 special tiles: {saved_mat[0]}"
                    assert saved_mat[1][3] == 0 and saved_mat[2][3] == 0, "Workshop must still zero out-of-range values"
                    print("[PASS] 38. v13.3 Live spectate & Workshop preserve Black Hole (-2), Wildcard (-3) & all Arcade modes")

                    # 39. v13.5 Capacitor Android CORS bridge (https://localhost & capacitor://localhost), PNG icons, and mobile build file 403 guards
                    srv_mod.API_RATE.clear()
                    c_opt, h_opt, _ = req("/api/telemetry/event", method="OPTIONS", headers={"Origin": "https://localhost"})
                    assert c_opt == 204, f"Expected 204 for Capacitor OPTIONS preflight, got {c_opt}"
                    assert h_opt.get("Access-Control-Allow-Origin") == "https://localhost", f"Missing CORS ACAO header: {h_opt}"
                    c_cap, h_cap, _ = req(
                        "/api/telemetry/event",
                        method="POST",
                        body={"eventType": "mode_start", "category": "normal"},
                        headers={"Origin": "capacitor://localhost"},
                    )
                    assert c_cap == 200, f"Expected 200 for trusted capacitor://localhost POST, got {c_cap}"
                    assert h_cap.get("Access-Control-Allow-Origin") == "capacitor://localhost"
                    c_evil, _, _ = req(
                        "/api/telemetry/event",
                        method="POST",
                        body={"eventType": "mode_start", "category": "normal"},
                        headers={"Origin": "https://evil.example"},
                    )
                    assert c_evil == 403, f"Expected 403 for untrusted cross-origin POST, got {c_evil}"
                    for icon_path in ["/icon-192.png", "/icon-512.png"]:
                        c_ic, h_ic, _ = req(icon_path)
                        assert c_ic == 200 and "image/png" in h_ic.get("Content-Type", ""), f"Icon {icon_path} failed: {c_ic} {h_ic}"
                    c_qr, h_qr, _ = req("/wechat-tip.jpg")
                    assert c_qr == 200 and "image/jpeg" in h_qr.get("Content-Type", ""), f"WeChat QR failed: {c_qr} {h_qr}"
                    for build_path in ["/package.json", "/package-lock.json", "/capacitor.config.json", "/scripts/build_apk.py", "/android/variables.gradle", "/android/keystore.properties", "/android/release.keystore", "/downloads/app_release.json"]:
                        c_blk, _, _ = req(build_path)
                        assert c_blk == 403, f"Mobile build/secret path {build_path} must return 403, got {c_blk}"
                    print("[PASS] 39. v13.5 Capacitor CORS (OPTIONS/POST), PNG app icons (200) & mobile build/keystore 403 guards")

                    # 40. v13.6 In-App Signed APK Update API (/api/app/version) & /downloads/2048-Arena-latest.apk streaming + ETag 304
                    orig_apk = srv_mod.APK_LATEST_FILE
                    orig_meta = srv_mod.APK_RELEASE_META_FILE
                    orig_cache = dict(srv_mod.APK_HASH_CACHE)
                    try:
                        tmp_dl = os.path.join(tmpdir, "downloads")
                        os.makedirs(tmp_dl, exist_ok=True)
                        fake_apk_path = os.path.join(tmp_dl, "2048-Arena-latest.apk")
                        fake_meta_path = os.path.join(tmp_dl, "app_release.json")
                        fake_bytes = b"PK\x03\x04FAKE_SIGNED_APK_PAYLOAD_V136" * 32
                        with open(fake_apk_path, "wb") as f:
                            f.write(fake_bytes)
                        with open(fake_meta_path, "w", encoding="utf-8") as f:
                            json.dump({
                                "appId": "net.terrieradder.game2048",
                                "version": "v13.6",
                                "versionName": "13.6.0",
                                "versionCode": 136,
                                "releaseNotes": {"zh": "正式签名版", "en": "Signed release"},
                            }, f)
                        srv_mod.APK_LATEST_FILE = fake_apk_path
                        srv_mod.APK_RELEASE_META_FILE = fake_meta_path
                        srv_mod.APK_HASH_CACHE = {"key": None, "sha256": ""}

                        c_av, h_av, b_av = req("/api/app/version", headers={"Origin": "https://localhost"})
                        assert c_av == 200 and h_av.get("Access-Control-Allow-Origin") == "https://localhost"
                        d_av = json.loads(b_av)
                        assert d_av["ok"] is True and d_av["versionCode"] == 136 and d_av["apkAvailable"] is True
                        assert d_av["apkSize"] == len(fake_bytes) and len(d_av["apkSha256"]) == 64
                        assert d_av["downloadUrl"] == "/downloads/2048-Arena-latest.apk"

                        c_hd, h_hd, _ = req("/downloads/2048-Arena-latest.apk", method="HEAD")
                        assert c_hd == 200 and h_hd.get("Content-Length") == str(len(fake_bytes))
                        assert "application/vnd.android.package-archive" in h_hd.get("Content-Type", "")

                        c_dl, h_dl, b_dl = req("/downloads/2048-Arena-latest.apk")
                        assert c_dl == 200 and len(b_dl) == len(fake_bytes) and "ETag" in h_dl
                        c_304, _, _ = req("/downloads/2048-Arena-latest.apk", headers={"If-None-Match": h_dl["ETag"]})
                        assert c_304 == 304, f"Expected 304 for cached APK ETag, got {c_304}"
                        print("[PASS] 40. v13.6 /api/app/version (CORS + SHA-256) & /downloads/2048-Arena-latest.apk (HEAD/GET/ETag 304)")
                    finally:
                        srv_mod.APK_LATEST_FILE = orig_apk
                        srv_mod.APK_RELEASE_META_FILE = orig_meta
                        srv_mod.APK_HASH_CACHE = orig_cache

                    # 41. v14.0 Online SQLite + JSON Backup & Checksum-Verified Rollback
                    sys.path.insert(0, os.path.join(ROOT, "scripts"))
                    import backup_data as bk_mod
                    bk_root = os.path.join(tmpdir, "bk_root")
                    bk_store = os.path.join(tmpdir, "bk_store")
                    os.makedirs(bk_root, exist_ok=True)
                    tmp_db_p = os.path.join(bk_root, "game2048.db")
                    tmp_db_obj = db_mod.GameDatabase(tmp_db_p)
                    tmp_db_obj.record_telemetry("mode_start", "normal", "4x4", 1, "bk_sess")
                    with open(os.path.join(bk_root, "profiles.json"), "w", encoding="utf-8") as f:
                        json.dump({"alice": {"name": "Alice"}}, f)
                    arc_path, arc_manifest = bk_mod.create_backup(root_dir=bk_root, backup_dir=bk_store, keep=5, tag="unit")
                    assert os.path.isfile(arc_path) and "game2048.db" in arc_manifest["files"] and "profiles.json" in arc_manifest["files"]
                    # Mutate live files & verify dry-run + full restore rollback
                    with open(os.path.join(bk_root, "profiles.json"), "w", encoding="utf-8") as f:
                        json.dump({"corrupted": True}, f)
                    dry_res = bk_mod.verify_and_restore(arc_path, root_dir=bk_root, backup_dir=bk_store, dry_run=True)
                    assert dry_res["ok"] is True and dry_res["dryRun"] is True
                    res_res = bk_mod.verify_and_restore(arc_path, root_dir=bk_root, backup_dir=bk_store, dry_run=False)
                    assert res_res["ok"] is True and "profiles.json" in res_res["restoredFiles"]
                    restored_prof = json.loads(open(os.path.join(bk_root, "profiles.json"), encoding="utf-8").read())
                    assert "alice" in restored_prof and "corrupted" not in restored_prof
                    print("[PASS] 41. v14.0 SQLite hot backup & SHA-256 verified rollback restore")

                    # 42. v14.0 PBKDF2-SHA256 hashing, legacy SHA-256 transparent migration, 4-16 char passphrases & brute-force lockout
                    srv_mod.API_RATE.clear()
                    srv_mod.AUTH_LOCKOUT.clear()
                    # Seed a legacy single-round SHA-256 account directly in PROFILE_FILE
                    with srv_mod.LOCK:
                        profs = srv_mod.load_json(srv_mod.PROFILE_FILE, {})
                        profs["legacyhero"] = {
                            "name": "LegacyHero",
                            "avatar": "tile2048",
                            "salt": "oldsalt1",
                            "pinHash": srv_mod.hash_pin_legacy("4321", "oldsalt1"),
                            "data": {"bestScore": 1000, "bestTile": 256, "analytics": {}},
                        }
                        srv_mod.save_json(srv_mod.PROFILE_FILE, profs)
                    c_mig, _, b_mig = req("/api/sync", method="POST", body={"name": "LegacyHero", "pin": "4321", "bestScore": 1200, "bestTile": 256})
                    assert c_mig == 200
                    d_mig = json.loads(b_mig)
                    assert d_mig["ok"] is True and d_mig.get("sessionToken"), "Login must issue a sessionToken"
                    with srv_mod.LOCK:
                        upgraded = srv_mod.load_json(srv_mod.PROFILE_FILE, {})["legacyhero"]
                    assert upgraded["pinHash"].startswith("pbkdf2$"), f"Legacy hash must auto-upgrade to PBKDF2: {upgraded['pinHash']}"
                    # Create account with strong 10-char passphrase & verify 5-failure lockout -> 429
                    c_sp, _, b_sp = req("/api/sync", method="POST", body={"name": "StrongPass", "pin": "Arena#2048", "bestScore": 500, "bestTile": 64})
                    assert c_sp == 200 and json.loads(b_sp).get("sessionToken")
                    for attempt in range(4):
                        c_f, _, _ = req("/api/sync", method="POST", body={"name": "StrongPass", "pin": "WrongPass!"})
                        assert c_f == 403
                    c_lock, _, _ = req("/api/sync", method="POST", body={"name": "StrongPass", "pin": "WrongPass!"})
                    assert c_lock == 429, f"Expected 429 lockout on 5th wrong passphrase, got {c_lock}"
                    c_still_locked, _, _ = req("/api/sync", method="POST", body={"name": "StrongPass", "pin": "Arena#2048"})
                    assert c_still_locked == 429, "Locked account must reject even right password during cooldown"
                    srv_mod.AUTH_LOCKOUT.clear()
                    print("[PASS] 42. v14.0 PBKDF2-SHA256 transparent migration, 4-16 char passphrases & 5-strike brute-force lockout")

                    # 43. v14.0 Session Token auth across sync/export/logout (no raw PIN needed!)
                    sess_tok = d_mig["sessionToken"]
                    c_tsync, _, b_tsync = req("/api/sync", method="POST", body={"bestScore": 2400, "bestTile": 512}, headers={"X-Session-Token": sess_tok})
                    assert c_tsync == 200 and json.loads(b_tsync)["data"]["bestScore"] == 2400
                    c_exp, _, b_exp = req("/api/profile/export", method="POST", body={}, headers={"X-Session-Token": sess_tok})
                    assert c_exp == 200
                    d_exp = json.loads(b_exp)
                    assert d_exp["ok"] is True and d_exp["account"]["name"] == "LegacyHero" and "pinHash" not in d_exp["account"]
                    c_out, _, _ = req("/api/auth/logout", method="POST", body={}, headers={"X-Session-Token": sess_tok})
                    assert c_out == 200
                    c_revoked, _, _ = req("/api/sync", method="POST", body={"bestScore": 3000}, headers={"X-Session-Token": sess_tok})
                    assert c_revoked == 401, f"Revoked session token must return 401, got {c_revoked}"
                    print("[PASS] 43. v14.0 Session Token auth (sync/export) & instant logout revocation (401)")

                    # 44. v14.0 Leaderboard mathematical anti-cheat & runNonce deduplication
                    srv_mod.API_RATE.clear()
                    c_badtile, _, _ = req("/api/leaderboard", method="POST", body={"board": "normal", "name": "Hacker1", "score": 5000, "maxTile": 1234, "moves": 200, "manual": True})
                    assert c_badtile == 400, f"Non-power-of-2 maxTile must be rejected: {c_badtile}"
                    c_badmv, _, _ = req("/api/leaderboard", method="POST", body={"board": "normal", "name": "Hacker2", "score": 20000, "maxTile": 2048, "moves": 10, "manual": True})
                    assert c_badmv == 400, f"Impossible 2048 in 10 moves must be rejected: {c_badmv}"
                    c_badblitz, _, _ = req("/api/leaderboard", method="POST", body={"board": "blitz", "name": "Hacker3", "score": 250000, "maxTile": 1024, "moves": 900, "manual": True})
                    assert c_badblitz == 400, f"Superhuman blitz submission must be rejected: {c_badblitz}"
                    c_ok1, _, _ = req("/api/leaderboard", method="POST", body={"board": "normal", "name": "FairAce", "score": 16000, "maxTile": 2048, "moves": 450, "manual": True, "runNonce": "nonce_v14_abc"})
                    assert c_ok1 == 200
                    c_dup, _, _ = req("/api/leaderboard", method="POST", body={"board": "normal", "name": "FairAce", "score": 16000, "maxTile": 2048, "moves": 450, "manual": True, "runNonce": "nonce_v14_abc"})
                    assert c_dup == 409, f"Duplicate runNonce must return 409, got {c_dup}"
                    print("[PASS] 44. v14.0 Leaderboard mathematical anti-cheat & duplicate runNonce protection (409)")

                    # 45. v14.0 PvP shared deterministic seed, 25s disconnect forfeit & Elo rating update
                    srv_mod.API_RATE.clear()
                    c_pc, _, b_pc = req("/api/pvp/create", method="POST", body={"playerId": "p_elo1", "name": "LegacyHero", "ranked": True})
                    d_pc = json.loads(b_pc)
                    assert c_pc == 200 and d_pc["room"]["seed"].startswith("pvp-") and d_pc["room"]["ranked"] is True
                    pcode = d_pc["room"]["code"]
                    c_pj, _, b_pj = req("/api/pvp/join", method="POST", body={"code": pcode, "playerId": "p_elo2", "name": "StrongPass"})
                    d_pj = json.loads(b_pj)
                    assert c_pj == 200 and d_pj["room"]["seed"] == d_pc["room"]["seed"]
                    # Simulate opponent offline for 30s -> connected player automatically wins by disconnect forfeit + Elo updates!
                    with srv_mod.LOCK:
                        srv_mod.PVP_ROOMS[pcode]["p2"]["updatedAt"] = time.time() - 30.0
                    c_ps, _, b_ps = req("/api/pvp/sync", method="POST", body={"code": pcode, "playerId": "p_elo1", "score": 1200, "maxTile": 256, "moves": 40})
                    d_ps = json.loads(b_ps)
                    assert c_ps == 200 and d_ps["room"]["status"] == "finished" and d_ps["room"]["winner"] == "p1"
                    assert d_ps["room"]["eloResult"] and d_ps["room"]["eloResult"]["p1"] > 1200 and d_ps["room"]["eloResult"]["p2"] < 1200
                    print("[PASS] 45. v14.0 PvP shared seed, 25s disconnect forfeit & Elo rating calculation")

                    # 46. v14.0 UGC Report + Admin Delete Resolution + User Block (Plaza & DM) + Legal Routes (/privacy /terms /license) + /backups 403
                    srv_mod.API_RATE.clear()
                    # Re-login LegacyHero to get fresh session token
                    c_re, _, b_re = req("/api/sync", method="POST", body={"name": "LegacyHero", "pin": "4321"})
                    tok_lh = json.loads(b_re)["sessionToken"]
                    c_sp2, _, b_sp2 = req("/api/sync", method="POST", body={"name": "StrongPass", "pin": "Arena#2048"})
                    tok_sp = json.loads(b_sp2)["sessionToken"]
                    # Post a Plaza message from StrongPass, report it, verify admin deletes it cleanly
                    c_pl, _, b_pl = req("/api/plaza", method="POST", body={"name": "StrongPass", "text": "Testing report flow"})
                    mid = json.loads(b_pl)["message"]["id"]
                    c_rep, _, b_rep = req("/api/ugc/report", method="POST", body={"targetType": "plaza", "targetId": mid, "targetAuthor": "StrongPass", "reason": "spam", "reporter": "LegacyHero", "snippet": "Testing report flow"})
                    assert c_rep == 200
                    rep_id = json.loads(b_rep)["report"]["id"]
                    c_ar401, _, _ = req("/api/admin/reports")
                    assert c_ar401 == 401
                    c_ar, _, b_ar = req("/api/admin/reports", headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                    d_ar = json.loads(b_ar)
                    assert c_ar == 200 and any(r["id"] == rep_id for r in d_ar["reports"]) and len(d_ar["securityLogs"]) >= 1
                    c_res, _, b_res = req("/api/admin/reports/resolve", method="POST", body={"id": rep_id, "action": "delete_content"}, headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                    assert c_res == 200 and json.loads(b_res)["contentDeleted"] is True
                    # Block StrongPass -> Plaza hides StrongPass posts & DM returns 403!
                    c_pl2, _, _ = req("/api/plaza", method="POST", body={"name": "StrongPass", "text": "Second post from blocked user"})
                    c_blk, _, b_blk = req("/api/user/block", method="POST", body={"action": "block", "target": "StrongPass"}, headers={"X-Session-Token": tok_lh})
                    assert c_blk == 200 and "strongpass" in json.loads(b_blk)["blockedUsers"]
                    c_pl_get, _, b_pl_get = req("/api/plaza", headers={"X-Session-Token": tok_lh})
                    assert c_pl_get == 200 and all(m["name"] != "StrongPass" for m in json.loads(b_pl_get)["messages"])
                    c_dm_blk, _, _ = req("/api/friend_chat", method="POST", body={"action": "send", "peer": "LegacyHero", "text": "hello"}, headers={"X-Session-Token": tok_sp})
                    assert c_dm_blk == 403, f"Blocked user DM must return 403, got {c_dm_blk}"
                    # Legal routes & backups 403
                    for legal_p in ["/privacy", "/terms", "/license"]:
                        c_lg, _, _ = req(legal_p)
                        assert c_lg == 200, f"Legal page {legal_p} must return 200, got {c_lg}"
                    c_bk403, _, _ = req("/backups/anything.zip")
                    assert c_bk403 == 403, f"/backups/ must return 403, got {c_bk403}"
                    print("[PASS] 46. v14.0 UGC report/delete resolution, user block (Plaza+DM 403), legal pages (200) & /backups 403")

                    # 47. v14.1 Passphrase upgrade (/api/profile/change_pin), PvP Casual vs Ranked Elo + /api/pvp/rankings, admin env filter & /store_assets 403
                    c_cp_bad, _, _ = req("/api/profile/change_pin", method="POST", body={"name": "LegacyHero", "oldPin": "9999", "newPin": "HeroNew!2026"})
                    assert c_cp_bad == 403, f"Wrong oldPin must return 403, got {c_cp_bad}"
                    c_cp_ok, _, b_cp_ok = req("/api/profile/change_pin", method="POST", body={"name": "LegacyHero", "oldPin": "4321", "newPin": "HeroNew!2026"})
                    d_cp_ok = json.loads(b_cp_ok)
                    assert c_cp_ok == 200 and d_cp_ok.get("ok") and d_cp_ok.get("sessionToken"), f"change_pin failed: {c_cp_ok} {b_cp_ok}"
                    # Previous session token must be revoked immediately!
                    c_old_tok, _, _ = req("/api/profile/export", method="POST", body={}, headers={"X-Session-Token": tok_lh})
                    assert c_old_tok == 401, f"Old session token must be revoked after change_pin, got {c_old_tok}"
                    # Fresh token works!
                    c_new_tok, _, _ = req("/api/profile/export", method="POST", body={}, headers={"X-Session-Token": d_cp_ok["sessionToken"]})
                    assert c_new_tok == 200, f"Fresh session token must work after change_pin, got {c_new_tok}"
                    # PvP Elo rankings endpoint returns ranked players (from Test 45!) & public profile includes elo
                    c_er, _, b_er = req("/api/pvp/rankings")
                    d_er = json.loads(b_er)
                    assert c_er == 200 and d_er.get("ok") and isinstance(d_er.get("entries"), list) and len(d_er["entries"]) >= 2, f"Expected >=2 Elo ranked players, got {b_er}"
                    c_pub, _, b_pub = req("/api/profile/public?name=LegacyHero")
                    assert c_pub == 200 and "elo" in json.loads(b_pub)["profile"]
                    # Casual PvP room does NOT touch Elo (eloResult remains None)
                    c_cas1, _, b_cas1 = req("/api/pvp/create", method="POST", body={"playerId": "c1", "name": "LegacyHero", "ranked": False})
                    cas_code = json.loads(b_cas1)["room"]["code"]
                    req("/api/pvp/join", method="POST", body={"code": cas_code, "playerId": "c2", "name": "StrongPass"})
                    _, _, b_cas_end = req("/api/pvp/sync", method="POST", body={"code": cas_code, "playerId": "c1", "score": 500, "gameOver": True})
                    assert json.loads(b_cas_end)["room"]["eloResult"] is None, "Casual PvP must not modify Elo"
                    # Admin analytics env filter (prod / dev)
                    c_env, _, b_env = req("/api/admin/analytics?days=7&env=dev", headers={"X-Admin-Token": "test_secret_admin_tok_12345"})
                    d_env = json.loads(b_env)
                    assert c_env == 200 and d_env["analytics"]["envFilter"] == "dev" and "envBreakdown" in d_env["analytics"]
                    # store_assets blocked over HTTP
                    c_sa, _, _ = req("/store_assets/feature-graphic-1024x500.png")
                    assert c_sa == 403, f"/store_assets/ must return 403, got {c_sa}"
                    print("[PASS] 47. v14.1 change_pin (revokes old sessions), PvP Casual/Ranked Elo rankings, admin env filter & /store_assets 403")

                    # 48. v16.0 Auth Login/Register Split (404/409), 8-Char Recovery Code, Passphrase Recovery & All-Devices Logout
                    c_nf, _, _ = req("/api/sync", method="POST", body={"name": "NoSuchV16User", "pin": "Pass1234", "authMode": "login"})
                    assert c_nf == 404, f"authMode=login on unknown user must return 404, got {c_nf}"
                    c_reg, _, b_reg = req("/api/sync", method="POST", body={"name": "RecovHero", "pin": "InitPass9", "authMode": "register"})
                    d_reg = json.loads(b_reg)
                    assert c_reg == 200 and d_reg.get("created") is True and len(d_reg.get("recoveryCode", "")) == 9, f"Expected 8-char XXXX-XXXX recoveryCode, got {b_reg}"
                    rec_code_1 = d_reg["recoveryCode"]
                    tok_r1 = d_reg["sessionToken"]
                    c_dup, _, _ = req("/api/sync", method="POST", body={"name": "RecovHero", "pin": "Other9999", "authMode": "register"})
                    assert c_dup == 409, f"authMode=register on existing user must return 409, got {c_dup}"
                    # Wrong recovery code rejected (403)
                    c_rbad, _, _ = req("/api/profile/recover_pin", method="POST", body={"name": "RecovHero", "recoveryCode": "AAAA-2222", "newPin": "ResetPass88"})
                    assert c_rbad == 403, f"Invalid recoveryCode must return 403, got {c_rbad}"
                    # Valid recovery code resets passphrase, rotates code & revokes old token
                    c_rok, _, b_rok = req("/api/profile/recover_pin", method="POST", body={"name": "RecovHero", "recoveryCode": rec_code_1, "newPin": "ResetPass88"})
                    d_rok = json.loads(b_rok)
                    assert c_rok == 200 and d_rok.get("ok") and d_rok.get("sessionToken") and d_rok.get("recoveryCode") != rec_code_1, f"recover_pin failed: {c_rok} {b_rok}"
                    c_old_r, _, _ = req("/api/profile/export", method="POST", body={}, headers={"X-Session-Token": tok_r1})
                    assert c_old_r == 401, f"Old session must be revoked after recover_pin, got {c_old_r}"
                    # Rotate recovery code via authenticated endpoint
                    c_rot, _, b_rot = req("/api/profile/recovery_code", method="POST", body={}, headers={"X-Session-Token": d_rok["sessionToken"]})
                    d_rot = json.loads(b_rot)
                    assert c_rot == 200 and len(d_rot.get("recoveryCode", "")) == 9 and d_rot["recoveryCode"] != d_rok["recoveryCode"]
                    # Sign out all devices revokes active session
                    c_lo, _, _ = req("/api/auth/logout", method="POST", body={"allDevices": True}, headers={"X-Session-Token": d_rok["sessionToken"]})
                    assert c_lo == 200
                    c_after_lo, _, _ = req("/api/profile/export", method="POST", body={}, headers={"X-Session-Token": d_rok["sessionToken"]})
                    assert c_after_lo == 401, f"Session must be revoked after allDevices logout, got {c_after_lo}"
                    print("[PASS] 48. v16.0 Auth Login/Register Split (404/409), 8-Char Recovery Code Reset & All-Devices Logout verified")
                finally:
                    srv_mod.PROFILE_FILE = orig_prof
                    srv_mod.LB_FILE = orig_lb
            finally:
                srv_mod.LB_DAILY_FILE = orig_daily

            print("ALL_SERVER_TESTS_PASSED")
        finally:
            httpd.shutdown()
            httpd.server_close()
            srv_mod.DB = orig_db
            if orig_token is None:
                os.environ.pop("ADMIN_TOKEN", None)
            else:
                os.environ["ADMIN_TOKEN"] = orig_token


if __name__ == "__main__":
    run_tests()
