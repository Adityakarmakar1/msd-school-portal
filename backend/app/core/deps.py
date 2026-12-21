"""Authentication / authorisation dependencies — deny by default.

The *active role* (JWT claim, switchable via /auth/switch-role) is what
authorises a request, and it must still be granted in the DB.
"""
from __future__ import annotations

from dataclasses import dataclass

import jwt as pyjwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import ApiError, forbidden
from app.core.security import decode_access_token
from app.models import User

_bearer = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    user: User
    active_role: str

    @property
    def id(self) -> str:
        return self.user.id

    @property
    def school_id(self) -> str:
        return self.user.school_id

    @property
    def roles(self) -> list[str]:
        return self.user.roles


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if credentials is None:
        raise ApiError(401, "unauthorized", "Authentication required.")
    try:
        claims = decode_access_token(credentials.credentials)
    except pyjwt.PyJWTError:
        raise ApiError(401, "unauthorized", "Invalid or expired token.")
    if claims.get("type") != "access":
        raise ApiError(401, "unauthorized", "Invalid token type.")
    user = db.get(User, claims.get("sub", ""))
    if user is None or user.school_id != claims.get("school_id"):
        raise ApiError(401, "unauthorized", "Invalid or expired token.")
    if user.status != "active":
        raise ApiError(401, "unauthorized", "Account is not active.")
    active_role = claims.get("active_role")
    if active_role not in user.roles:
        raise ApiError(403, "forbidden", "Active role is no longer granted.")
    return CurrentUser(user=user, active_role=active_role)


def require_roles(*roles: str):
    """Dependency factory: active role must be one of `roles`."""
    def _dep(current: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current.active_role not in roles:
            raise forbidden()
        return current
    return _dep


# Admin role sets per contract:
#  school_admin = full; principal = read-only + audit;
#  accounts = read dashboard/students only, no writes, no audit/guardians/staff.
require_admin_write = require_roles("school_admin")
require_admin_read = require_roles("school_admin", "principal")
require_dashboard_read = require_roles("school_admin", "principal", "accounts")
require_students_read = require_roles("school_admin", "principal", "accounts")
require_audit_read = require_roles("school_admin", "principal")
