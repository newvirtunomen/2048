#!/usr/bin/env python3
"""
2048 Arena — Safe Online SQLite + JSON Backup & Rollback Tool.
Uses sqlite3.Connection.backup() for crash-consistent hot backups of game2048.db
plus all JSON runtime stores, writes a SHA-256 manifest, retains last 14 archives,
and supports full --restore / --dry-run rollback with pre-restore safety snapshot.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP_DIR = os.path.join(ROOT, "backups")
DB_FILE = "game2048.db"
JSON_STATE_FILES = [
    "profiles.json",
    "leaderboard.json",
    "leaderboard_speeddeath.json",
    "leaderboard_daily.json",
    "leaderboard_weekly.json",
    "leaderboard_blitz.json",
    "friend_messages.json",
    "plaza_messages.json",
    "feedback.json",
    "support_sessions.json",
    "sensitive_words.txt",
]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup(root_dir=ROOT, backup_dir=BACKUP_DIR, keep=14, tag="auto"):
    os.makedirs(backup_dir, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_tag = "".join(c for c in str(tag or "auto") if c.isalnum() or c in ("-", "_"))[:24] or "auto"
    archive_name = f"2048-backup-{ts}-{safe_tag}.zip"
    archive_path = os.path.join(backup_dir, archive_name)

    manifest = {
        "createdAt": ts,
        "tag": safe_tag,
        "files": {},
    }

    with tempfile.TemporaryDirectory() as tmp:
        staged = []
        db_src = os.path.join(root_dir, DB_FILE)
        if os.path.isfile(db_src):
            db_dst = os.path.join(tmp, DB_FILE)
            src_conn = sqlite3.connect(db_src, timeout=15.0)
            dst_conn = sqlite3.connect(db_dst)
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()
            manifest["files"][DB_FILE] = {"size": os.path.getsize(db_dst), "sha256": sha256_file(db_dst)}
            staged.append((db_dst, DB_FILE))

        for rel in JSON_STATE_FILES:
            src = os.path.join(root_dir, rel)
            if os.path.isfile(src):
                dst = os.path.join(tmp, rel)
                shutil.copy2(src, dst)
                manifest["files"][rel] = {"size": os.path.getsize(dst), "sha256": sha256_file(dst)}
                staged.append((dst, rel))

        manifest_path = os.path.join(tmp, "manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)

        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(manifest_path, "manifest.json")
            for src_path, arc_name in staged:
                zf.write(src_path, arc_name)

    # Prune old backups beyond retention count
    if keep > 0:
        archives = sorted(
            [f for f in os.listdir(backup_dir) if f.startswith("2048-backup-") and f.endswith(".zip")],
            reverse=True,
        )
        for old in archives[keep:]:
            try:
                os.remove(os.path.join(backup_dir, old))
            except OSError:
                pass

    return archive_path, manifest


def verify_and_restore(archive_path, root_dir=ROOT, backup_dir=BACKUP_DIR, dry_run=False):
    if not os.path.isfile(archive_path):
        raise FileNotFoundError(f"Backup archive not found: {archive_path}")

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(archive_path, "r") as zf:
            if "manifest.json" not in zf.namelist():
                raise ValueError("Invalid backup archive: missing manifest.json")
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            files_meta = manifest.get("files") or {}
            allowed = set(JSON_STATE_FILES) | {DB_FILE}
            verified = []
            for rel, info in files_meta.items():
                if rel not in allowed or "/" in rel or "\\" in rel:
                    raise ValueError(f"Unsafe archive entry rejected: {rel}")
                out_p = os.path.join(tmp, rel)
                with zf.open(rel, "r") as src, open(out_p, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                actual_sha = sha256_file(out_p)
                if info.get("sha256") and actual_sha != info["sha256"]:
                    raise ValueError(f"Checksum mismatch for {rel}: expected {info['sha256']}, got {actual_sha}")
                verified.append((out_p, rel))

        if dry_run:
            return {"ok": True, "dryRun": True, "verifiedFiles": [r for _, r in verified], "archive": archive_path}

        # Create pre-restore safety snapshot before overwriting anything
        pre_snap, _ = create_backup(root_dir=root_dir, backup_dir=backup_dir, keep=20, tag="pre-restore")

        # Clean SQLite WAL/SHM sidecars if restoring game2048.db
        restored = []
        for src_p, rel in verified:
            dst_p = os.path.join(root_dir, rel)
            if rel == DB_FILE:
                for sidecar in (dst_p + "-wal", dst_p + "-shm"):
                    if os.path.exists(sidecar):
                        try:
                            os.remove(sidecar)
                        except OSError:
                            pass
            tmp_target = dst_p + ".restore.tmp"
            shutil.copy2(src_p, tmp_target)
            os.replace(tmp_target, dst_p)
            restored.append(rel)

        return {"ok": True, "dryRun": False, "restoredFiles": restored, "preRestoreBackup": pre_snap}


def main():
    parser = argparse.ArgumentParser(description="2048 Arena Online Backup & Rollback Utility")
    parser.add_argument("--restore", default="", help="Path to a backup .zip archive to restore")
    parser.add_argument("--dry-run", action="store_true", help="Verify archive checksums without modifying live files")
    parser.add_argument("--tag", default="manual", help="Label tag for backup archive filename")
    parser.add_argument("--keep", type=int, default=14, help="Number of recent backups to retain")
    args = parser.parse_args()

    if args.restore:
        res = verify_and_restore(args.restore, dry_run=args.dry_run)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    path, manifest = create_backup(keep=args.keep, tag=args.tag)
    print(f"[backup] Created {path} ({len(manifest['files'])} files, {os.path.getsize(path):,} bytes)")
    for k, v in sorted(manifest["files"].items()):
        print(f"  - {k}: {v['size']:,} B (sha256={v['sha256'][:12]}...)")


if __name__ == "__main__":
    main()
