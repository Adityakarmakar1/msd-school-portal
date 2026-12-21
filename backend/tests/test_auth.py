"""Auth lifecycle: login, refresh rotation/revocation, activation, switch-role."""
from datetime import timedelta

from sqlalchemy import select

from app.core.security import utcnow
from app.models import ActivationToken, User
from tests.conftest import headers, login


def test_health_and_error_envelope(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/v1/health").json()["status"] == "ok"
    bad = client.post("/v1/auth/login", json={"identifier": "x"})
    assert bad.status_code == 422
    error = bad.json()["error"]
    assert error["code"] == "validation_error"
    assert "password" in error["field_errors"]
    assert error["request_id"] and error["retryable"] is False


def test_login_wrong_password_generic_401(client):
    wrong = client.post("/v1/auth/login", json={
        "identifier": "admin@demo.msd", "password": "WrongPass1"})
    unknown = client.post("/v1/auth/login", json={
        "identifier": "nobody@demo.msd", "password": "WrongPass1"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_login_rate_limited_after_10_failures(client):
    for _ in range(10):
        response = client.post("/v1/auth/login", json={
            "identifier": "victim@demo.msd", "password": "WrongPass1"})
        assert response.status_code == 401
    limited = client.post("/v1/auth/login", json={
        "identifier": "victim@demo.msd", "password": "WrongPass1"})
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"


def test_refresh_rotation_and_reuse_revokes_all(client):
    tokens = login(client, "guardian@demo.msd")
    rotated = client.post("/v1/auth/refresh",
                          json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200
    new_refresh = rotated.json()["refresh_token"]
    assert new_refresh != tokens["refresh_token"]
    # Reusing the rotated-out token is denied...
    reuse = client.post("/v1/auth/refresh",
                        json={"refresh_token": tokens["refresh_token"]})
    assert reuse.status_code == 401
    # ...and revokes the whole session family, so the new token dies too.
    after = client.post("/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert after.status_code == 401


def test_logout_revokes_refresh(client):
    tokens = login(client, "teacher@demo.msd")
    assert client.post("/v1/auth/logout",
                       json={"refresh_token": tokens["refresh_token"]}).status_code == 204
    assert client.post("/v1/auth/refresh",
                       json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_activation_single_use(client, admin):
    created = client.post("/v1/admin/people", headers=admin, json={
        "kind": "guardian", "display_name": "New Guardian",
        "identifier": "newguardian@demo.msd"})
    assert created.status_code == 201
    token = created.json()["activation_token"]
    # Pending account cannot log in before activation.
    assert client.post("/v1/auth/login", json={
        "identifier": "newguardian@demo.msd",
        "password": "Chosen@123"}).status_code == 401
    activated = client.post("/v1/auth/activate",
                            json={"token": token, "password": "Chosen@123"})
    assert activated.status_code == 200
    assert activated.json()["user"]["status"] == "active"
    assert login(client, "newguardian@demo.msd", "Chosen@123")
    reuse = client.post("/v1/auth/activate",
                        json={"token": token, "password": "Chosen@123"})
    assert reuse.status_code == 400


def test_activation_expired_token_denied(client, admin):
    created = client.post("/v1/admin/people", headers=admin, json={
        "kind": "staff", "display_name": "Slow Starter",
        "identifier": "slow@demo.msd", "roles": ["teacher"]})
    token = created.json()["activation_token"]
    db = client.session_factory()
    row = db.scalar(select(ActivationToken).join(
        User, ActivationToken.user_id == User.id).where(
        User.identifier == "slow@demo.msd"))
    row.expires_at = utcnow() - timedelta(hours=1)
    db.commit()
    db.close()
    response = client.post("/v1/auth/activate",
                           json={"token": token, "password": "Chosen@123"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "expired_activation_token"


def test_invite_reissue_invalidates_prior_token(client, admin):
    created = client.post("/v1/admin/people", headers=admin, json={
        "kind": "guardian", "display_name": "Re Invite",
        "identifier": "reinvite@demo.msd"})
    user_id = created.json()["person"]["user_id"]
    old_token = created.json()["activation_token"]
    reissued = client.post(f"/v1/admin/users/{user_id}/invite", headers=admin)
    assert reissued.status_code == 200
    assert client.post("/v1/auth/activate", json={
        "token": old_token, "password": "Chosen@123"}).status_code == 400
    assert client.post("/v1/auth/activate", json={
        "token": reissued.json()["activation_token"],
        "password": "Chosen@123"}).status_code == 200


def test_switch_role_ungranted_denied_and_granted_works(client, admin, guardian):
    denied = client.post("/v1/auth/switch-role", headers=guardian,
                         json={"role": "school_admin"})
    assert denied.status_code == 403

    created = client.post("/v1/admin/people", headers=admin, json={
        "kind": "staff", "display_name": "Dual Role",
        "identifier": "dual@demo.msd", "roles": ["teacher", "accounts"]})
    client.post("/v1/auth/activate", json={
        "token": created.json()["activation_token"], "password": "Chosen@123"})
    dual = headers(client, "dual@demo.msd", "Chosen@123")
    me = client.get("/v1/me", headers=dual).json()
    assert me["active_role"] == "teacher" and set(me["roles"]) == {"teacher", "accounts"}
    switched = client.post("/v1/auth/switch-role", headers=dual,
                           json={"role": "accounts"})
    assert switched.status_code == 200
    accounts_headers = {"Authorization": f"Bearer {switched.json()['access_token']}"}
    # As accounts: dashboard readable, academics list denied.
    assert client.get("/v1/admin/dashboard", headers=accounts_headers).status_code == 200
    assert client.get("/v1/admin/grades", headers=accounts_headers).status_code == 403


def test_no_self_registration_endpoint(client):
    assert client.post("/v1/auth/register", json={
        "identifier": "x@demo.msd", "password": "Chosen@123"}).status_code == 404


def test_disable_enable_and_revoke_sessions(client, admin):
    created = client.post("/v1/admin/people", headers=admin, json={
        "kind": "staff", "display_name": "Temp Teacher",
        "identifier": "temp@demo.msd", "roles": ["teacher"]})
    user_id = created.json()["person"]["user_id"]
    client.post("/v1/auth/activate", json={
        "token": created.json()["activation_token"], "password": "Chosen@123"})
    tokens = login(client, "temp@demo.msd", "Chosen@123")
    temp_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    assert client.post(f"/v1/admin/users/{user_id}/revoke-sessions",
                       headers=admin).status_code == 204
    assert client.post("/v1/auth/refresh", json={
        "refresh_token": tokens["refresh_token"]}).status_code == 401

    tokens = login(client, "temp@demo.msd", "Chosen@123")
    temp_headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    disabled = client.post(f"/v1/admin/users/{user_id}/disable", headers=admin)
    assert disabled.json()["status"] == "disabled"
    assert client.get("/v1/me", headers=temp_headers).status_code == 401
    assert client.post("/v1/auth/login", json={
        "identifier": "temp@demo.msd", "password": "Chosen@123"}).status_code == 401

    enabled = client.post(f"/v1/admin/users/{user_id}/enable", headers=admin)
    assert enabled.json()["status"] == "active"
    assert login(client, "temp@demo.msd", "Chosen@123")
