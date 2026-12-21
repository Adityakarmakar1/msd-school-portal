"""School calendar events, audience-scoped like notices.

school_admin creates/updates/deletes; principal read-only (incl. drafts);
every other role lists only published events in their audience scope.
Publishing (create as published, or draft -> published) creates in-app
notifications for the primary audience; later edits do not re-notify.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import (CurrentUser, get_current_user, require_admin_read,
                           require_admin_write)
from app.core.errors import ApiError, not_found
from app.core.security import as_aware
from app.models import CalendarEvent
from app.modules.audit import record_audit
from app.modules.notifications import create_notification
from app.modules.scope import (audience_recipient_user_ids,
                               audience_visible, day_bounds_utc, event_out,
                               school_today, validate_audience,
                               visible_events)
from app.schemas import CalendarEventIn, CalendarEventPatchIn

router = APIRouter(tags=["calendar"])


def _validate_times(starts_at: datetime, ends_at: datetime,
                    all_day: bool) -> None:
    start, end = as_aware(starts_at), as_aware(ends_at)
    if end < start or (end == start and not all_day):
        raise ApiError(422, "validation_error",
                       "ends_at must be after starts_at.",
                       {"ends_at": ["must be after starts_at"]})


def _notify(db: Session, event: CalendarEvent) -> int:
    created = 0
    for user_id in audience_recipient_user_ids(
            db, event.school_id, event.audience_type, event.audience_ref,
            exclude_user_id=event.author_user_id):
        if create_notification(
                db, school_id=event.school_id, user_id=user_id,
                category="calendar", title=event.title,
                body=event.description or "", related_type="calendar_event",
                related_id=event.id,
                dedupe_key=f"calendar_event:{event.id}") is not None:
            created += 1
    return created


def _range(date_from: datetime | None,
           date_to: datetime | None) -> tuple[datetime, datetime]:
    """Default window: start of today (school tz) to +30 days."""
    today_start, _ = day_bounds_utc(school_today())
    start = as_aware(date_from) if date_from else today_start
    end = as_aware(date_to) if date_to else start + timedelta(days=30)
    if end < start:
        raise ApiError(422, "validation_error", "to must be after from.",
                       {"to": ["must be after from"]})
    return start, end


@router.get("/calendar/events")
def list_events(date_from: datetime | None = Query(None, alias="from"),
                date_to: datetime | None = Query(None, alias="to"),
                current: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    """Events overlapping [from, to] in the caller's audience scope.
    Drafts included only for school_admin/principal."""
    start, end = _range(date_from, date_to)
    events = visible_events(db, current, start, end)
    return {"events": [event_out(db, e) for e in events],
            "from": start.isoformat(), "to": end.isoformat()}


@router.get("/admin/calendar/events")
def admin_list_events(date_from: datetime | None = Query(None, alias="from"),
                      date_to: datetime | None = Query(None, alias="to"),
                      current: CurrentUser = Depends(require_admin_read),
                      db: Session = Depends(get_db)):
    start, end = _range(date_from, date_to)
    events = visible_events(db, current, start, end)
    return {"events": [event_out(db, e) for e in events],
            "from": start.isoformat(), "to": end.isoformat()}


@router.post("/calendar/events", status_code=201)
def create_event(payload: CalendarEventIn, request: Request,
                 current: CurrentUser = Depends(require_admin_write),
                 db: Session = Depends(get_db)):
    ref = validate_audience(db, current.school_id, payload.audience_type,
                            payload.audience_ref)
    _validate_times(payload.starts_at, payload.ends_at, payload.all_day)
    event = CalendarEvent(
        school_id=current.school_id, author_user_id=current.id,
        title=payload.title.strip(), description=payload.description,
        category=payload.category, starts_at=payload.starts_at,
        ends_at=payload.ends_at, all_day=payload.all_day,
        location=payload.location, audience_type=payload.audience_type,
        audience_ref=ref, status=payload.status)
    db.add(event)
    db.flush()
    created = _notify(db, event) if event.status == "published" else 0
    record_audit(db, current, "calendar.create", "calendar_event", event.id,
                 {"audience_type": event.audience_type, "audience_ref": ref,
                  "status": event.status,
                  "notifications_created": created}, request)
    db.commit()
    return event_out(db, event)


def _get_event(db: Session, current: CurrentUser,
               event_id: str) -> CalendarEvent:
    event = db.get(CalendarEvent, event_id)
    if event is None or event.school_id != current.school_id:
        raise not_found()
    return event


@router.get("/calendar/events/{event_id}")
def get_event(event_id: str,
              current: CurrentUser = Depends(get_current_user),
              db: Session = Depends(get_db)):
    event = _get_event(db, current, event_id)
    oversight = current.active_role in ("school_admin", "principal")
    if not oversight and (event.status != "published" or not audience_visible(
            db, current, event.audience_type, event.audience_ref)):
        raise not_found()
    return event_out(db, event)


@router.patch("/calendar/events/{event_id}")
def patch_event(event_id: str, payload: CalendarEventPatchIn,
                request: Request,
                current: CurrentUser = Depends(require_admin_write),
                db: Session = Depends(get_db)):
    event = _get_event(db, current, event_id)
    data = payload.model_dump(exclude_unset=True)
    audience_type = data.get("audience_type", event.audience_type)
    audience_ref = data.get("audience_ref", event.audience_ref)
    event.audience_ref = validate_audience(
        db, current.school_id, audience_type, audience_ref)
    event.audience_type = audience_type
    was_draft = event.status == "draft"
    for field in ("title", "description", "category", "starts_at", "ends_at",
                  "all_day", "location", "status"):
        if field in data and data[field] is not None:
            setattr(event, field, data[field])
    _validate_times(event.starts_at, event.ends_at, event.all_day)
    created = _notify(db, event) if was_draft and event.status == "published" else 0
    record_audit(db, current, "calendar.update", "calendar_event", event.id,
                 {"notifications_created": created}, request)
    db.commit()
    return event_out(db, event)


@router.delete("/calendar/events/{event_id}", status_code=204)
def delete_event(event_id: str, request: Request,
                 current: CurrentUser = Depends(require_admin_write),
                 db: Session = Depends(get_db)):
    event = _get_event(db, current, event_id)
    record_audit(db, current, "calendar.delete", "calendar_event", event.id,
                 {}, request)
    db.delete(event)
    db.commit()
    return Response(status_code=204)
