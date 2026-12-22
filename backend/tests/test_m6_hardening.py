"""M6 hardening: headers, request IDs, rate limits, log redaction,
config validation, audit gaps, CORS, backup/restore scripts."""
import json
import logging
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import Settings, settings
from app.core.observability import JsonLogFormatter, redact
from app.core.security import login_rate_limiter
from tests.conftest import login

BACKEND_DIR = Path(__file__).resolve().parent.parent


# --- security headers / request IDs ------------------------------------

def test_security_headers_on_success_and_error(client):
    ok = client.get("/health")
    assert ok.headers["X-Content-Type-Options"] == "nosniff"
    assert ok.headers["X-Frame-Options"] == "DENY"
    assert ok.headers["Referrer-Policy"] == "no-referrer"
    assert "default-src 'none'" in ok.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in ok.headers["Content-Security-Policy"]
    assert "camera=()" in ok.headers["Permissions-Policy"]
    # HSTS must not be sent from a plain-HTTP dev deployment.
    assert "Strict-Transport-Security" not in ok.headers

    err = client.get("/v1/me")  # 401 envelope also carries the headers
    assert err.status_code == 401
    assert err.headers["X-Content-Type-Options"] == "nosniff"
    assert err.json()["error"]["request_id"] == err.headers["X-Request-ID"]


def test_hsts_only_when_force_https(client, monkeypatch):
    monkeypatch.setattr(settings, "force_https", True)
    response = client.get("/health")
    assert response.headers["Strict-Transport-Security"].startswith(
        "max-age=31536000")


def test_request_id_propagation_and_sanitisation(client):
    echoed = client.get("/health", headers={"X-Request-ID": "req-abc-123"})
    assert echoed.headers["X-Request-ID"] == "req-abc-123"
    # Log-injection-shaped ids are replaced, not echoed.
    bad = client.get("/health",
                     headers={"X-Request-ID": "x\nFAKE LOG LINE " + "a" * 200})
    assert bad.headers["X-Request-ID"] != "x\nFAKE LOG LINE " + "a" * 200
    assert "\n" not in bad.headers["X-Request-ID"]


def test_auth_responses_not_cacheable(client):
    response = client.post("/v1/auth/login", json={
        "identifier": "admin@demo.msd", "password": "WrongPass1"})
    assert response.headers["Cache-Control"] == "no-store"


# --- rate limiting -------------------------------------------------------

def test_login_429_has_retry_after_and_envelope(client):
    for _ in range(login_rate_limiter.limit):
        login_rate_limiter.record_failure("victim@demo.msd", "testclient")
    limited = client.post("/v1/auth/login", json={
        "identifier": "victim@demo.msd", "password": "WrongPass1"})
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1
    error = limited.json()["error"]
    assert error["code"] == "rate_limited" and error["retryable"] is True
    assert error["request_id"] == limited.headers["X-Request-ID"]


def test_activation_rate_limited_after_failures(client):
    for _ in range(settings.activation_rate_limit):
        response = client.post("/v1/auth/activate", json={
            "token": "not-a-real-token", "password": "Chosen@123"})
        assert response.status_code == 400
    limited = client.post("/v1/auth/activate", json={
        "token": "not-a-real-token", "password": "Chosen@123"})
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1
    assert limited.json()["error"]["code"] == "rate_limited"


def test_refresh_rate_limited_after_failures(client):
    for _ in range(settings.refresh_rate_limit):
        response = client.post("/v1/auth/refresh",
                               json={"refresh_token": "not-a-real-token"})
        assert response.status_code == 401
    limited = client.post("/v1/auth/refresh",
                          json={"refresh_token": "not-a-real-token"})
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1


# --- log redaction --------------------------------------------------------

def test_redact_nested_secrets_and_free_text():
    payload = {
        "user": "admin@demo.msd",
        "password": "hunter2",
        "nested": {"refresh_token": "abc", "count": 3},
        "headers": {"Authorization": "Bearer abc.def.ghi"},
        "note": "login password=hunter2 ok",
        "jwt": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signaturepart",
    }
    cleaned = redact(payload)
    assert cleaned["user"] == "admin@demo.msd"
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["nested"] == {"refresh_token": "[REDACTED]", "count": 3}
    assert cleaned["headers"]["Authorization"] == "[REDACTED]"
    assert "hunter2" not in cleaned["note"]
    assert cleaned["jwt"] == "[REDACTED]"


def test_json_log_formatter_redacts_fields():
    record = logging.LogRecord(
        "msd.access", logging.INFO, __file__, 1, "request", (), None)
    record.fields = {"path": "/v1/auth/login", "password": "hunter2",
                     "status": 401}
    record.request_id = "req-1"
    line = json.loads(JsonLogFormatter().format(record))
    assert line["password"] == "[REDACTED]"
    assert line["path"] == "/v1/auth/login"
    assert line["request_id"] == "req-1"
    assert "hunter2" not in json.dumps(line)


# --- config validation -----------------------------------------------------

_GOOD = dict(jwt_secret="x" * 48, seed_demo=False,
             cors_origins=["https://admin.example.edu"],
             database_url="postgresql+psycopg://db.example.edu/msd")


def test_production_rejects_weak_jwt_secret():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        Settings(env="production", **{**_GOOD, "jwt_secret": "change-me"})


def test_production_rejects_demo_seed():
    with pytest.raises(RuntimeError, match="MSD_SEED_DEMO"):
        Settings(env="production", **{**_GOOD, "seed_demo": True})


def test_production_rejects_wildcard_cors_and_sqlite():
    with pytest.raises(RuntimeError, match="CORS"):
        Settings(env="production", **{**_GOOD, "cors_origins": ["*"]})
    with pytest.raises(RuntimeError, match="SQLite"):
        Settings(env="production",
                 **{**_GOOD, "database_url": "sqlite:///./x.db"})


def test_production_accepts_sane_config_and_dev_only_warns():
    assert Settings(env="production", **_GOOD).is_production
    # Same problems outside production must not block local dev.
    dev = Settings(env="development", jwt_secret="dev-only-change-me",
                   seed_demo=True, cors_origins=["*"],
                   database_url="sqlite:///./x.db")
    assert dev.effective_cors_origins == []  # wildcard never served


# --- CORS ------------------------------------------------------------------

def test_cors_allow_list_only(client):
    allowed = client.options("/v1/me", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "GET"})
    assert allowed.headers["access-control-allow-origin"] == \
        "http://localhost:5173"
    denied = client.options("/v1/me", headers={
        "Origin": "https://evil.example.com",
        "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in denied.headers


# --- audit gaps closed in M6 ------------------------------------------------

def _audit_actions(client, admin_headers):
    events = client.get("/v1/admin/audit", headers=admin_headers,
                        params={"limit": 200}).json()["events"]
    return {e["action"] for e in events}


def test_refresh_reuse_and_login_failure_are_audited(client, admin):
    client.post("/v1/auth/login", json={
        "identifier": "admin@demo.msd", "password": "WrongPass1"})
    tokens = login(client, "guardian@demo.msd")
    rotated = client.post("/v1/auth/refresh",
                          json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200
    reuse = client.post("/v1/auth/refresh",
                        json={"refresh_token": tokens["refresh_token"]})
    assert reuse.status_code == 401
    actions = _audit_actions(client, admin)
    assert "auth.login_failed" in actions
    assert "auth.refresh_token_reuse" in actions


def test_activation_is_audited(client, admin):
    created = client.post("/v1/admin/people", headers=admin, json={
        "kind": "guardian", "display_name": "Audit Guardian",
        "identifier": "auditguardian@demo.msd"})
    assert created.status_code == 201
    token = created.json()["activation_token"]
    activated = client.post("/v1/auth/activate",
                            json={"token": token, "password": "Chosen@123"})
    assert activated.status_code == 200
    assert "user.activate" in _audit_actions(client, admin)


# --- backup / restore scripts ------------------------------------------------

def test_backup_restore_sqlite_roundtrip_and_overwrite_guard(tmp_path):
    source = tmp_path / "source.db"
    conn = sqlite3.connect(source)
    conn.execute("CREATE TABLE schools (id TEXT, name TEXT)")
    conn.execute("CREATE TABLE users (id TEXT, identifier TEXT)")
    conn.executemany("INSERT INTO schools VALUES (?, ?)",
                     [("s1", "Demo School")])
    conn.executemany("INSERT INTO users VALUES (?, ?)",
                     [("u1", "a@demo.msd"), ("u2", "b@demo.msd")])
    conn.commit()
    conn.close()

    backup = tmp_path / "backup.db"
    run = subprocess.run(
        [sys.executable, str(BACKEND_DIR / "scripts" / "backup.py"),
         "--database-url", f"sqlite:///{source}", "--output", str(backup)],
        capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    # Second backup to the same path refuses without --force.
    again = subprocess.run(
        [sys.executable, str(BACKEND_DIR / "scripts" / "backup.py"),
         "--database-url", f"sqlite:///{source}", "--output", str(backup)],
        capture_output=True, text=True)
    assert again.returncode != 0

    restored = tmp_path / "restored.db"
    run = subprocess.run(
        [sys.executable, str(BACKEND_DIR / "scripts" / "restore.py"),
         "--input", str(backup), "--database-url", f"sqlite:///{restored}"],
        capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert "schools: 1" in run.stdout and "users: 2" in run.stdout
    conn = sqlite3.connect(restored)
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
    conn.close()
    # Restore over the now-existing file refuses without --force.
    again = subprocess.run(
        [sys.executable, str(BACKEND_DIR / "scripts" / "restore.py"),
         "--input", str(backup), "--database-url", f"sqlite:///{restored}"],
        capture_output=True, text=True)
    assert again.returncode != 0
