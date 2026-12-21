"""Timetable: draft/published versions, period conflict detection.

Editing always happens on a draft. The first edit after a publish lazily
creates a new draft copied from the published version, so published data
is never mutated. Conflicts (section/teacher/room, same slot or overlapping
times on the same day) return 409; DB unique constraints back this up.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import (CurrentUser, require_admin_read,
                           require_admin_write)
from app.core.errors import conflict, not_found
from app.core.security import utcnow
from app.models import Period, Section, Subject, TimetableVersion, User
from app.modules.audit import record_audit
from app.modules.common import get_in_school, section_grade_names
from app.schemas import PeriodIn

router = APIRouter(tags=["timetable"])


def _latest(db: Session, school_id: str, status: str) -> TimetableVersion | None:
    return db.scalar(select(TimetableVersion).where(
        TimetableVersion.school_id == school_id,
        TimetableVersion.status == status)
        .order_by(TimetableVersion.number.desc()))


def _ensure_draft(db: Session, school_id: str) -> TimetableVersion:
    draft = _latest(db, school_id, "draft")
    if draft is not None:
        return draft
    published = _latest(db, school_id, "published")
    next_number = (published.number + 1) if published else 1
    draft = TimetableVersion(school_id=school_id, number=next_number,
                             status="draft")
    db.add(draft)
    db.flush()
    if published is not None:
        for period in db.scalars(select(Period).where(
                Period.version_id == published.id)).all():
            db.add(Period(
                school_id=school_id, version_id=draft.id,
                section_id=period.section_id, subject_id=period.subject_id,
                teacher_user_id=period.teacher_user_id,
                day_of_week=period.day_of_week, period_no=period.period_no,
                start_time=period.start_time, end_time=period.end_time,
                room=period.room))
        db.flush()
    return draft


def _period_out(db: Session, period: Period) -> dict:
    section_name, grade_name = section_grade_names(db, period.section_id)
    subject = db.get(Subject, period.subject_id)
    teacher = db.get(User, period.teacher_user_id)
    return {
        "id": period.id, "version_id": period.version_id,
        "section_id": period.section_id, "section": section_name,
        "grade": grade_name, "subject_id": period.subject_id,
        "subject": subject.name if subject else None,
        "teacher": teacher.display_name if teacher else None,
        "teacher_user_id": period.teacher_user_id,
        "day_of_week": period.day_of_week, "period_no": period.period_no,
        "start_time": period.start_time, "end_time": period.end_time,
        "room": period.room,
    }


def _version_out(version: TimetableVersion | None) -> dict:
    if version is None:
        return {"id": None, "number": 0, "status": "none"}
    return {"id": version.id, "number": version.number, "status": version.status}


def _periods_of(db: Session, version: TimetableVersion,
                section_id: str = "") -> list[dict]:
    query = select(Period).where(Period.version_id == version.id)
    if section_id:
        query = query.where(Period.section_id == section_id)
    rows = db.scalars(query.order_by(Period.day_of_week, Period.period_no)).all()
    return [_period_out(db, r) for r in rows]


@router.get("/admin/timetable")
def get_timetable(section_id: str = "",
                  current: CurrentUser = Depends(require_admin_read),
                  db: Session = Depends(get_db)):
    # Show the working draft if one exists, else the published version.
    version = _latest(db, current.school_id, "draft") or _latest(
        db, current.school_id, "published")
    if version is None:
        return {"version": _version_out(None), "periods": []}
    return {"version": _version_out(version),
            "periods": _periods_of(db, version, section_id)}


@router.post("/admin/timetable/periods", status_code=201)
def create_period(payload: PeriodIn, request: Request,
                  current: CurrentUser = Depends(require_admin_write),
                  db: Session = Depends(get_db)):
    get_in_school(db, Section, payload.section_id, current.school_id)
    get_in_school(db, Subject, payload.subject_id, current.school_id)
    get_in_school(db, User, payload.teacher_user_id, current.school_id)
    if payload.end_time <= payload.start_time:
        raise conflict("end_time must be after start_time.")
    draft = _ensure_draft(db, current.school_id)
    room = (payload.room or "").strip() or None
    same_day = db.scalars(select(Period).where(
        Period.version_id == draft.id,
        Period.day_of_week == payload.day_of_week)).all()
    for other in same_day:
        overlaps = (other.period_no == payload.period_no
                    or (payload.start_time < other.end_time
                        and other.start_time < payload.end_time))
        if not overlaps:
            continue
        if other.section_id == payload.section_id:
            raise conflict("Section already has a period in this slot.")
        if other.teacher_user_id == payload.teacher_user_id:
            raise conflict("Teacher already has a period in this slot.")
        if room and other.room and other.room.lower() == room.lower():
            raise conflict("Room is already booked in this slot.")
    period = Period(school_id=current.school_id, version_id=draft.id,
                    section_id=payload.section_id, subject_id=payload.subject_id,
                    teacher_user_id=payload.teacher_user_id,
                    day_of_week=payload.day_of_week, period_no=payload.period_no,
                    start_time=payload.start_time, end_time=payload.end_time,
                    room=room)
    db.add(period)
    db.flush()
    record_audit(db, current, "timetable.period_create", "period", period.id,
                 {"version": draft.number}, request)
    db.commit()
    return _period_out(db, period)


@router.delete("/admin/timetable/periods/{period_id}", status_code=204)
def delete_period(period_id: str, request: Request,
                  current: CurrentUser = Depends(require_admin_write),
                  db: Session = Depends(get_db)):
    period = db.get(Period, period_id)
    if period is None or period.school_id != current.school_id:
        raise not_found()
    version = db.get(TimetableVersion, period.version_id)
    if version is not None and version.status == "published":
        # Never mutate published: copy to a draft and delete the copy.
        draft = _ensure_draft(db, current.school_id)
        copy = db.scalar(select(Period).where(
            Period.version_id == draft.id,
            Period.section_id == period.section_id,
            Period.day_of_week == period.day_of_week,
            Period.period_no == period.period_no))
        if copy is not None:
            db.delete(copy)
    else:
        db.delete(period)
    record_audit(db, current, "timetable.period_delete", "period", period_id,
                 {}, request)
    db.commit()
    return Response(status_code=204)


@router.post("/admin/timetable/publish")
def publish_timetable(request: Request,
                      current: CurrentUser = Depends(require_admin_write),
                      db: Session = Depends(get_db)):
    draft = _latest(db, current.school_id, "draft")
    if draft is None:
        published = _latest(db, current.school_id, "published")
        if published is not None:  # idempotent re-publish
            return {**_version_out(published), "version": _version_out(published),
                    "periods": _periods_of(db, published)}
        draft = _ensure_draft(db, current.school_id)
    draft.status = "published"
    draft.published_at = utcnow()
    record_audit(db, current, "timetable.publish", "timetable_version", draft.id,
                 {"version": draft.number}, request)
    db.commit()
    return {**_version_out(draft), "version": _version_out(draft),
            "periods": _periods_of(db, draft)}
