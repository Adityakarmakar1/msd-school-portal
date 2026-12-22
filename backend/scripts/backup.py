#!/usr/bin/env python3
"""Back up the MSD Portal database (M6 ops script, stdlib only).

Usage:
    DATABASE_URL=postgresql://<user>:<password>@host:5432/msd \
        python scripts/backup.py [--output PATH] [--force]
    python scripts/backup.py --database-url sqlite:///./msd_dev.db

Postgres uses pg_dump (custom format) with the password passed via the
PGPASSWORD environment variable — never on the command line, never
printed. SQLite uses the sqlite3 online-backup API (safe while the app
is running). Refuses to overwrite an existing file without --force.
Schedule this from cron/systemd-timer or the host's backup feature;
retention/rotation and off-site copies are the operator's job.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse


def _sqlite_path(url: str) -> Path:
    # SQLAlchemy forms: sqlite:///./rel.db, sqlite:///rel.db (relative),
    # sqlite:////abs/path.db (absolute).
    rest = url[len("sqlite://"):]
    if rest.startswith("//"):
        return Path("/" + rest.lstrip("/"))
    return Path(rest[1:] if rest.startswith("/") else rest)


def backup_sqlite(source: Path, output: Path) -> None:
    if not source.exists():
        raise SystemExit(f"SQLite database not found: {source}")
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(output)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def backup_postgres(url: str, output: Path) -> None:
    if shutil.which("pg_dump") is None:
        raise SystemExit(
            "pg_dump not found on PATH; install postgresql-client or use "
            "the host provider's managed backups.")
    parsed = urlparse(url)
    env = dict(os.environ)
    if parsed.password:
        env["PGPASSWORD"] = unquote(parsed.password)
    sslmode = parse_qs(parsed.query).get("sslmode", [None])[0]
    if sslmode:
        env["PGSSLMODE"] = sslmode
    cmd = ["pg_dump", "--format=custom", "--no-owner",
           "--host", parsed.hostname or "localhost",
           "--port", str(parsed.port or 5432),
           "--username", unquote(parsed.username or ""),
           "--dbname", parsed.path.lstrip("/"),
           "--file", str(output)]
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        output.unlink(missing_ok=True)
        raise SystemExit(f"pg_dump failed: {result.stderr.strip()}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url",
                        default=os.environ.get(
                            "DATABASE_URL", "sqlite:///./msd_dev.db"))
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--force", action="store_true",
                        help="overwrite the output file if it exists")
    args = parser.parse_args()

    url = args.database_url
    is_postgres = url.startswith(("postgres://", "postgresql://",
                                  "postgresql+psycopg://"))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or Path(
        f"backups/msd-backup-{stamp}.{'dump' if is_postgres else 'db'}")
    if output.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite {output} (use --force).")
    output.parent.mkdir(parents=True, exist_ok=True)

    if is_postgres:
        backup_postgres(url.replace("postgresql+psycopg://", "postgresql://"),
                        output)
        kind = "postgres (pg_dump custom format)"
    elif url.startswith("sqlite:"):
        backup_sqlite(_sqlite_path(url), output)
        kind = "sqlite (online backup)"
    else:
        raise SystemExit(f"Unsupported DATABASE_URL scheme: {url.split(':')[0]}")

    print(f"Backup complete: {output} ({output.stat().st_size} bytes, {kind})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
