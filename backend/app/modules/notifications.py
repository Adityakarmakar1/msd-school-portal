"""In-app notifications (unified inbox records).

Push/SMS delivery is a disabled, labelled adapter: every record carries
delivery_status="push_disabled" and no push is attempted or claimed.
The in-app inbox itself is real (list / unread count / mark read).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import CurrentUser, get_current_user
from app.core.errors import not_found
from app.core.security import utcnow
from app.models import NOTIFICATION_CATEGORIES, Notification
from app.modules.scope import iso

router = APIRouter(tags=["notifications"])


def create_notification(db: Session, *, school_id: str, user_id: str,
                        category: str, title: str, body: str = "",
                        related_type: str = "", related_id: str = "",
                        student_id: str | None = None,
                        dedupe_key: str | None = None) -> Notification | None:
    """Stage an in-app notification in the caller's transaction.

    Returns None when dedupe_key already exists for this user, which is
    what makes attendance re-submit / notice re-publish idempotent.
    """
    if dedupe_key is not None:
        existing = db.scalar(select(Notification.id).where(
            Notification.user_id == user_id,
            Notification.dedupe_key == dedupe_key))
        if existing is not None:
            return None
    notification = Notification(
        school_id=school_id, user_id=user_id, category=category,
        title=title, body=body, related_type=related_type,
        related_id=str(related_id), student_id=student_id,
        dedupe_key=dedupe_key, delivery_status="push_disabled")
    db.add(notification)
    db.flush()
    return notification


def notification_out(notification: Notification) -> dict:
    return {
        "id": notification.id, "category": notification.category,
        "title": notification.title, "body": notification.body,
        "related_type": notification.related_type,
        "related_id": notification.related_id,
        "student_id": notification.student_id,
        "is_read": notification.read_at is not None,
        "read_at": iso(notification.read_at),
        "delivery_status": notification.delivery_status,
        "created_at": iso(notification.created_at),
    }


def unread_count(db: Session, user_id: str) -> int:
    return db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == user_id,
        Notification.read_at.is_(None))) or 0


@router.get("/notifications")
def list_notifications(
        unread: bool = False, category: str = "",
        limit: int = Query(50, ge=1, le=200),
        current: CurrentUser = Depends(get_current_user),
        db: Session = Depends(get_db)):
    if category and category not in NOTIFICATION_CATEGORIES:
        return {"notifications": [], "unread_count": unread_count(db, current.id)}
    query = select(Notification).where(
        Notification.school_id == current.school_id,
        Notification.user_id == current.id)
    if unread:
        query = query.where(Notification.read_at.is_(None))
    if category:
        query = query.where(Notification.category == category)
    rows = db.scalars(query.order_by(Notification.created_at.desc())
                      .limit(limit)).all()
    return {"notifications": [notification_out(n) for n in rows],
            "unread_count": unread_count(db, current.id)}


@router.get("/notifications/unread-count")
def get_unread_count(current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    return {"unread_count": unread_count(db, current.id)}


@router.post("/notifications/read-all")
def mark_all_read(category: str = "",
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    query = select(Notification).where(
        Notification.user_id == current.id,
        Notification.read_at.is_(None))
    if category:
        query = query.where(Notification.category == category)
    rows = db.scalars(query).all()
    now = utcnow()
    for row in rows:
        row.read_at = now
    db.commit()
    return {"marked_read": len(rows),
            "unread_count": unread_count(db, current.id)}


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: str,
              current: CurrentUser = Depends(get_current_user),
              db: Session = Depends(get_db)):
    notification = db.get(Notification, notification_id)
    if (notification is None or notification.user_id != current.id
            or notification.school_id != current.school_id):
        raise not_found()
    if notification.read_at is None:
        notification.read_at = utcnow()
        db.commit()
    return notification_out(notification)
