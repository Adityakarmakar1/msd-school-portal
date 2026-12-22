"""Audit writes for privileged actions + GET /admin/audit."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import CurrentUser, require_audit_read
from app.models import AuditEvent

router = APIRouter(tags=["audit"])


def record_audit(db: Session, current: CurrentUser, action: str,
                 target_type: str = "", target_id: str = "",
                 metadata: dict | None = None,
                 request: Request | None = None) -> None:
    """Stage an audit row in the caller's transaction (committed with it)."""
    record_audit_actor(
        db, school_id=current.school_id, actor_user_id=current.id,
        actor_label=current.user.identifier, action=action,
        target_type=target_type, target_id=target_id, metadata=metadata,
        request=request)


def record_audit_actor(db: Session, *, school_id: str,
                       actor_user_id: str | None, actor_label: str,
                       action: str, target_type: str = "",
                       target_id: str = "", metadata: dict | None = None,
                       request: Request | None = None) -> None:
    """Audit variant for unauthenticated flows (activation, refresh-token
    reuse, failed login) where there is no CurrentUser yet. Metadata must
    never contain passwords or tokens."""
    db.add(AuditEvent(
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        meta=json.dumps(metadata or {}),
        request_id=getattr(request.state, "request_id", "") if request else "",
    ))


@router.get("/admin/audit")
def list_audit(limit: int = Query(50, ge=1, le=200),
               current: CurrentUser = Depends(require_audit_read),
               db: Session = Depends(get_db)):
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.school_id == current.school_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)).all()
    return {"events": [{
        "id": e.id,
        "actor": e.actor_label,
        "actor_user_id": e.actor_user_id,
        "action": e.action,
        "target_type": e.target_type,
        "target_id": e.target_id,
        "created_at": e.created_at.isoformat() if e.created_at else None,
        "metadata": json.loads(e.meta or "{}"),
    } for e in events]}
