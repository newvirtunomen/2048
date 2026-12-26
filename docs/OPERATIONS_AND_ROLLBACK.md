# 2048 Arena — Deployment, Backup, Monitoring & Rollback Runbook (v14.0)

## 1. Environments & Isolation
| Environment | Location | Purpose | Telemetry `env` Tag |
|---|---|---|---|
| **Local Dev** | `C:\Users\sheny\.gemini\antigravity\scratch\2048-ai-spectator` (`http://127.0.0.1:8248`) | Development & regression testing | `dev` (auto-detected on localhost or `APP_ENV=dev`) |
| **Production VPS** | `racknerd:~/2048/` (`https://2048.terrier-adder.ts.net/`) | Live 24/7 public service | `prod` (`APP_ENV=prod`) |
| **Git Repository** | `https://github.com/newvirtunomen/2048` (`main`) | Source of truth (zero secrets/DBs/APKs committed) | N/A |

## 2. Database & State Backup (Online Zero-Lock)
`scripts/backup_data.py` uses SQLite's online `Connection.backup()` API so backups are atomic even while `server.py` is actively serving traffic.

```bash
# Dry-run inventory check
python3 scripts/backup_data.py --dry-run

# Create timestamped SHA-256 verified backup archive (keeps latest 14 backups automatically)
python3 scripts/backup_data.py --tag pre-deploy

# Automated daily cron on VPS (recommended: 03:15 UTC)
# 15 3 * * * cd ~/2048 && /usr/bin/python3 scripts/backup_data.py --tag daily >> ~/2048/backup.log 2>&1
```

## 3. Rollback Procedure
### A. Data Rollback (SQLite + JSON State)
1. Stop the running server process (`pkill -f "python3 server.py"` on VPS, or stop local watchdog).
2. Restore from any verified archive (automatically takes a `pre-restore` safety snapshot first!):
   ```bash
   python3 scripts/backup_data.py --restore backups/2048-backup-<TIMESTAMP>.zip
   ```
3. Restart `server.py` and verify `GET /api/health`.

### B. Code Rollback
```bash
git log --oneline -n 5
git checkout <previous-good-commit> -- index.html admin.html server.py db.py css/ js/ sw.js manifest.json
```
Restart server and verify `/api/health` returns `"ok": true`.

## 4. Security & Admin Operations
- **Admin Dashboard**: `https://2048.terrier-adder.ts.net/admin` (protected by `ADMIN_TOKEN` in `.env`, timing-safe `hmac.compare_digest`).
- **UGC Moderation Queue**: View & resolve player reports (`action: "remove"` deletes offending Plaza message or Workshop level; `action: "dismiss"` marks reviewed).
- **Security Audit Logs**: Displays brute-force auth lockouts (`AUTH_LOCKOUT`), leaderboard plausibility rejections (`LB_REJECT`), and account deletions (`ACCOUNT_DELETED`).
- **Emergency Community Kill Switch**: Set `ENABLE_PUBLIC_PLAZA=0` in `.env` and restart `server.py` to immediately disable public Plaza posting/reading while keeping core gameplay & Workshop intact.

## 5. Health Check & Recovery
- **Endpoint**: `GET /api/health` → returns `{ "ok": true, "version": "v14.0", "uptimeSec": ..., "sqlite": "ok", "liveBots": 4 }`.
- **Local Windows Auto-Restart**: Managed by `watchdog.pyw` (`python tests/reload_local.py` performs clean restart + health verification).
- **VPS Auto-Restart**: Managed via `nohup python3 server.py` / systemd service; check `ps aux | grep server.py` and `tail -n 50 ~/2048/server.log`.

## 6. Releasing a New Android Version
1. Bump `versionCode` (+1) and `versionName` in `android/app/build.gradle`, `index.html`, and `server.py`.
2. Build Direct Release APK:
   ```bash
   python scripts/build_apk.py --flavor direct
   ```
   Verify `apksigner` output and inspect `downloads/app_release.json`.
3. Build Google Play Release AAB:
   ```bash
   python scripts/build_apk.py --flavor playStore --aab
   ```
   Verify `jarsigner -verify -strict` output.
4. Upload `downloads/2048-Arena-latest.apk` and `downloads/app_release.json` to VPS `~/2048/downloads/`, verify `GET /api/app/version` and `HEAD /downloads/2048-Arena-latest.apk`.
