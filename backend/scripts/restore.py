#!/usr/bin/env python3
"""Restore an MSD Portal backup made by scripts/backup.py (M6).

Usage:
    python scripts/restore.py --input backups/msd-backup-....db \
        --database-url sqlite:///./msd_restored.db [--force]
    DATABASE_URL=postgresql://<user>:<password>@host:5432/msd \
        python scripts/restore.py --input backups/msd-backup-....dump --force

Safety: restoring over an existing SQLite file, or into Postgres at all
(pg_restore --clean drops existing objects), requires --force. Stop the
backend before restoring. The password travels via PGPASSWORD only.
After a SQLite restore, integrity_check and per-table row counts print.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse


def _sqlite_path(url: str) -> Path:
    # SQLAlchemy forms: sqlite:///./rel.db, sqlite:///rel.db (relative),
    # sqlite:////abs/path.db (absolute).
    rest = url[len("sqlite://"):]
    if rest.startswith("//"):
        return Path("/" + rest.lstrip("/"))
    return Path(rest[1:] if rest.startswith("/") else rest)


def restore_sqlite(backup: Path, target: Path) -> None:
    src = sqlite3.connect(f"file:{backup}?mode=ro", uri=True)
    try:
        check = src.execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok":
            raise SystemExit(f"Backup failed integrity_check: {check}")
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
        finally:
            dst.close()
        tables = [r[0] for r in src.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        total = 0
        for table in tables:
            count = src.execute(
                f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            total += count
            print(f"  {table}: {count}")
        print(f"Restored {len(tables)} tables, {total} rows total; "
              f"integrity_check=ok")
    finally:
        src.close()


def restore_postgres(url: str, backup: Path) -> None:
    if shutil.which("pg_restore") is None:
        raise SystemExit(
            "pg_restore not found on PATH; install postgresql-client.")
    parsed = urlparse(url)
    env = dict(os.environ)
    if parsed.password:
        env["PGPASSWORD"] = unquote(parsed.password)
    sslmode = parse_qs(parsed.query).get("sslmode", [None])[0]
    if sslmode:
        env["PGSSLMODE"] = sslmode
    cmd = ["pg_restore", "--clean", "--if-exists", "--no-owner",
           "--host", parsed.hostname or "localhost",
           "--port", str(parsed.port or 5432),
           "--username", unquote(parsed.username or ""),
           "--dbname", parsed.path.lstrip("/"), str(backup)]
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"pg_restore failed: {result.stderr.strip()}")
    print("Postgres restore complete (pg_restore --clean --if-exists).")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--database-url",
                        default=os.environ.get(
                            "DATABASE_URL", "sqlite:///./msd_dev.db"))
    parser.add_argument("--force", action="store_true",
                        help="required to overwrite existing data")
    args = parser.parse_args()

    if not args.input.exists():
        raise SystemExit(f"Backup file not found: {args.input}")
    url = args.database_url
    if url.startswith(("postgres://", "postgresql://",
                       "postgresql+psycopg://")):
        if not args.force:
            raise SystemExit(
                "Refusing Postgres restore without --force "
                "(it drops and recreates existing objects).")
        restore_postgres(
            url.replace("postgresql+psycopg://", "postgresql://"), args.input)
    elif url.startswith("sqlite:"):
        target = _sqlite_path(url)
        if target.exists() and not args.force:
            raise SystemExit(
                f"Refusing to overwrite {target} (use --force).")
        target.parent.mkdir(parents=True, exist_ok=True)
        restore_sqlite(args.input, target)
        print(f"Restore complete: {target}")
    else:
        raise SystemExit(f"Unsupported DATABASE_URL scheme: {url.split(':')[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
