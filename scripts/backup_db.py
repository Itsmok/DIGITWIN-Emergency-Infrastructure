"""
DIGITWIN: Safe SQLite WAL Online Backup & Restore Utility
Uses Python sqlite3.Connection.backup() so backups are consistent even while
FastAPI serves concurrent requests in WAL mode, and writes/verifies SHA-256 checksums.
"""

import argparse
import hashlib
import os
import sqlite3
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.getenv("SQLITE_DB_PATH", os.path.join(BASE_DIR, "digitwin.db"))
DEFAULT_BACKUP_DIR = os.path.join(BASE_DIR, "backups")


def _file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup(db_path: str, out_dir: str) -> str:
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Database file not found: {db_path}")
    os.makedirs(out_dir, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    dest = os.path.join(out_dir, f"digitwin_backup_{ts}.db")
    src_conn = sqlite3.connect(db_path, timeout=15.0)
    dst_conn = sqlite3.connect(dest)
    try:
        src_conn.backup(dst_conn)
        check = dst_conn.execute("PRAGMA integrity_check").fetchone()[0]
        if str(check).lower() != "ok":
            raise RuntimeError(f"Backup integrity check failed: {check}")
    finally:
        dst_conn.close()
        src_conn.close()

    digest = _file_sha256(dest)
    with open(dest + ".sha256", "w", encoding="utf-8") as fh:
        fh.write(f"{digest}  {os.path.basename(dest)}\n")
    return dest


def restore_backup(backup_path: str, db_path: str, verify_checksum: bool = True) -> None:
    if not os.path.exists(backup_path):
        raise FileNotFoundError(f"Backup file not found: {backup_path}")
    sha_file = backup_path + ".sha256"
    if verify_checksum and os.path.exists(sha_file):
        with open(sha_file, "r", encoding="utf-8") as fh:
            expected = fh.read().strip().split()[0]
        actual = _file_sha256(backup_path)
        if actual != expected:
            raise ValueError(f"Backup SHA-256 mismatch: expected {expected}, got {actual}")

    src_conn = sqlite3.connect(backup_path)
    dst_conn = sqlite3.connect(db_path, timeout=15.0)
    try:
        src_conn.backup(dst_conn)
        check = dst_conn.execute("PRAGMA integrity_check").fetchone()[0]
        if str(check).lower() != "ok":
            raise RuntimeError(f"Restored DB integrity check failed: {check}")
    finally:
        dst_conn.close()
        src_conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DIGITWIN SQLite WAL Backup & Restore")
    parser.add_argument("action", choices=["backup", "restore"], help="Operation to execute")
    parser.add_argument("--db", default=DEFAULT_DB, help="Target database file path")
    parser.add_argument("--out-dir", default=DEFAULT_BACKUP_DIR, help="Backup directory")
    parser.add_argument("--file", default="", help="Backup file path for restore")
    args = parser.parse_args()

    if args.action == "backup":
        path = create_backup(args.db, args.out_dir)
        print(f"Backup completed cleanly: {path} (+ .sha256)")
    else:
        if not args.file:
            raise SystemExit("--file <backup.db> is required for restore")
        restore_backup(args.file, args.db)
        print(f"Database restored cleanly from: {args.file}")
