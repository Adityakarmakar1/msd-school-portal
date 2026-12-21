"""Attendance (PRD TCH-04 / ADM-04).

One session per section+date: draft -> submitted -> locked.
- Teacher assigned to the section (incl. class teacher) or school_admin
  creates/marks/submits; principal is read-only; accounts has no
  attendance access (403); student/guardian read only their own /
  actively-linked child's submitted records.
- Submit requires every enrolled student marked (else 422 listing the
  unmarked student ids) and is idempotent: re-submit returns the same
  state and creates no duplicate notifications (dedupe keys).
- On submit, each absent student notifies every actively-linked guardian
  AND the student's own account (decision: students see their own
  absence alert in-app; guardians remain the primary recipients).
- Admin lock is manual by default — the auto-lock window is undecided
  school policy (PRD §16); ATTENDANCE_LOCK_AFTER_HOURS>0 enables lazy
  auto-lock. Admin unlock/correction after submit/lock require a reason
  and are audited with before/after values.
"""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import (CurrentUser, get_current_user, require_admin_read,
                           require_admin_write)
from app.core.errors import ApiError, conflict, forbidden, not_found
from app.core.security import as_aware, utcnow
from app.models import (AttendanceRecord, AttendanceSession, Guardian,
                        GuardianStudentLink, Section, Student, User)
from app.modules.audit import record_audit
from app.modules.common import (active_enrollment, get_in_school,
                                guardian_profile_for_user,
                                section_grade_names, student_profile_for_user)
from app.modules.notifications import create_notification
from app.modules.scope import (attendance_summary, enrolled_students, iso,
                               school_today, teacher_assigned,
                               teacher_section_ids)
from app.schemas import (AttendanceCorrectionIn, AttendanceMarksIn,
                         AttendanceSessionIn, AttendanceUnlockIn)

router = APIRouter(tags=["attendance"])


# ----------------------------------------------------------------- helpers
def _maybe_auto_lock(db: Session, session: AttendanceSession) -> bool:
    """Lazy auto-lock when configured (default off = manual lock only)."""
    hours = settings.attendance_lock_after_hours
    if (hours > 0 and session.status == "submitted" and session.submitted_at
            and as_aware(session.submitted_at) + timedelta(hours=hours)
            <= utcnow()):
        session.status = "locked"
        session.locked_at = utcnow()
        session.locked_by_user_id = None  # system/auto, not a person
        db.commit()
        return True
    return False


def _section_access(db: Session, current: CurrentUser, section_id: str,
                    write: bool = False) -> Section:
    """Resolve section + scope. Cross-scope teacher -> 404 (M2 convention);
    roles with no attendance-register access -> 403."""
    if current.active_role in ("accounts", "student", "guardian"):
        raise forbidden("Attendance registers are staff-only.")
    section = get_in_school(db, Section, section_id, current.school_id)
    if current.active_role == "school_admin":
        return section
    if current.active_role == "principal":
        if write:
            raise forbidden("Principal access is read-only.")
        return section
    if current.active_role == "teacher":
        if not teacher_assigned(db, current.id, section.id):
            raise not_found()
        return section
    raise forbidden()


def _get_session(db: Session, current: CurrentUser, session_id: str,
                 write: bool = False) -> AttendanceSession:
    if current.active_role in ("accounts", "student", "guardian"):
        raise forbidden("Attendance registers are staff-only.")
    session = db.get(AttendanceSession, session_id)
    if session is None or session.school_id != current.school_id:
        raise not_found()
    _section_access(db, current, session.section_id, write=write)
    _maybe_auto_lock(db, session)
    return session


def _records_map(db: Session, session_id: str) -> dict[str, AttendanceRecord]:
    rows = db.scalars(select(AttendanceRecord).where(
        AttendanceRecord.session_id == session_id)).all()
    return {r.student_id: r for r in rows}


def _counts(db: Session, session: AttendanceSession | None,
            total: int) -> dict:
    counts = {"present": 0, "absent": 0, "late": 0, "leave": 0}
    if session is not None:
        for record in _records_map(db, session.id).values():
            if record.status in counts:
                counts[record.status] += 1
    marked = sum(counts.values())
    return {**counts, "marked": marked, "unmarked": max(total - marked, 0),
            "total": total}


def session_out(db: Session, session: AttendanceSession,
                include_roster: bool = True) -> dict:
    section_name, grade_name = section_grade_names(db, session.section_id)
    students = enrolled_students(db, session.section_id)
    out = {
        "id": session.id, "section_id": session.section_id,
        "section": section_name, "grade": grade_name,
        "date": session.session_date.isoformat(), "status": session.status,
        "counts": _counts(db, session, len(students)),
        "created_by_user_id": session.created_by_user_id,
        "submitted_by_user_id": session.submitted_by_user_id,
        "submitted_at": iso(session.submitted_at),
        "locked_by_user_id": session.locked_by_user_id,
        "locked_at": iso(session.locked_at),
        "created_at": iso(session.created_at),
        "updated_at": iso(session.updated_at),
    }
    if include_roster:
        records = _records_map(db, session.id)
        roster = []
        for student in students:
            user = db.get(User, student.user_id)
            record = records.get(student.id)
            roster.append({
                "student_id": student.id,
                "display_name": user.display_name if user else "",
                "admission_no": student.admission_no,
                "status": record.status if record else None,
                "note": record.note if record else None,
            })
        out["roster"] = roster
    return out


def _apply_marks(db: Session, current: CurrentUser,
                 session: AttendanceSession,
                 payload: AttendanceMarksIn) -> None:
    students = enrolled_students(db, session.section_id)
    enrolled_ids = {s.id for s in students}
    seen: set[str] = set()
    for mark in payload.marks:
        if mark.student_id in seen:
            raise ApiError(422, "validation_error",
                           "Duplicate student in marks.",
                           {"marks": [f"duplicate student_id: {mark.student_id}"]})
        seen.add(mark.student_id)
        if mark.student_id not in enrolled_ids:
            raise ApiError(
                422, "validation_error",
                "Student is not enrolled in this section.",
                {"marks": [f"student not enrolled: {mark.student_id}"]})
    records = _records_map(db, session.id)

    def upsert(student_id: str, status: str, note: str | None) -> None:
        record = records.get(student_id)
        if record is None:
            record = AttendanceRecord(
                school_id=session.school_id, session_id=session.id,
                student_id=student_id, status=status, note=note,
                marked_by_user_id=current.id)
            db.add(record)
            records[student_id] = record
        else:
            record.status = status
            record.note = note
            record.marked_by_user_id = current.id

    if payload.mark_all_present:
        for student in students:
            upsert(student.id, "present", None)
    for mark in payload.marks:  # exceptions after bulk-present
        upsert(mark.student_id, mark.status, mark.note)
    db.flush()


def _notify_absences(db: Session, session: AttendanceSession,
                     student_ids: list[str]) -> int:
    """In-app absence alerts to actively-linked guardians + the student.

    Dedupe key per session+student+recipient makes re-submit and
    unlock/resubmit safe. Push stays push_disabled (no provider).
    """
    section_name, grade_name = section_grade_names(db, session.section_id)
    created = 0
    for student_id in student_ids:
        student = db.get(Student, student_id)
        if student is None:
            continue
        user = db.get(User, student.user_id)
        name = user.display_name if user else "Student"
        dedupe = f"attendance_absence:{session.id}:{student.id}"
        recipients: list[tuple[str, str]] = []  # (user_id, body)
        links = db.scalars(select(GuardianStudentLink).where(
            GuardianStudentLink.student_id == student.id,
            GuardianStudentLink.status == "active")).all()
        for link in links:
            guardian = db.get(Guardian, link.guardian_id)
            if guardian is None:
                continue
            guardian_user = db.get(User, guardian.user_id)
            if guardian_user is None or guardian_user.status == "disabled":
                continue
            recipients.append((guardian_user.id,
                               f"{name} was marked absent on "
                               f"{session.session_date.isoformat()} "
                               f"({grade_name}-{section_name})."))
        if user is not None and user.status != "disabled":
            recipients.append((user.id,
                               f"You were marked absent on "
                               f"{session.session_date.isoformat()} "
                               f"({grade_name}-{section_name})."))
        for user_id, body in recipients:
            if create_notification(
                    db, school_id=session.school_id, user_id=user_id,
                    category="attendance_absence",
                    title="Attendance absence", body=body,
                    related_type="attendance_session",
                    related_id=session.id, student_id=student.id,
                    dedupe_key=dedupe) is not None:
                created += 1
    return created


def _section_day(db: Session, section: Section, on: date) -> dict:
    session = db.scalar(select(AttendanceSession).where(
        AttendanceSession.school_id == section.school_id,
        AttendanceSession.section_id == section.id,
        AttendanceSession.session_date == on))
    if session is not None:
        _maybe_auto_lock(db, session)
    section_name, grade_name = section_grade_names(db, section.id)
    total = len(enrolled_students(db, section.id))
    return {
        "section_id": section.id, "section": section_name,
        "grade": grade_name, "date": on.isoformat(),
        "session_id": session.id if session else None,
        "status": session.status if session else "not_started",
        "counts": _counts(db, session, total),
    }


# ---------------------------------------------------------------- sessions
@router.post("/attendance/sessions", status_code=201)
def create_or_get_session(payload: AttendanceSessionIn, request: Request,
                          response: Response,
                          current: CurrentUser = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    """Get-or-create the register for section+date (201 created, 200
    existing — safe to call repeatedly, never duplicates)."""
    section = _section_access(db, current, payload.section_id, write=True)
    session = db.scalar(select(AttendanceSession).where(
        AttendanceSession.school_id == current.school_id,
        AttendanceSession.section_id == section.id,
        AttendanceSession.session_date == payload.date))
    if session is not None:
        _maybe_auto_lock(db, session)
        response.status_code = 200
        return session_out(db, session)
    session = AttendanceSession(
        school_id=current.school_id, section_id=section.id,
        session_date=payload.date, status="draft",
        created_by_user_id=current.id)
    db.add(session)
    db.flush()
    record_audit(db, current, "attendance.session_create",
                 "attendance_session", session.id,
                 {"section_id": section.id,
                  "date": payload.date.isoformat()}, request)
    db.commit()
    return session_out(db, session)


@router.get("/attendance/sessions")
def list_sessions(section_id: str = "", on: date | None = Query(None, alias="date"),
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    if current.active_role in ("accounts", "student", "guardian"):
        raise forbidden("Attendance registers are staff-only.")
    query = select(AttendanceSession).where(
        AttendanceSession.school_id == current.school_id)
    if current.active_role == "teacher":
        query = query.where(AttendanceSession.section_id.in_(
            teacher_section_ids(db, current.id) or [""]))
    if section_id:
        _section_access(db, current, section_id)
        query = query.where(AttendanceSession.section_id == section_id)
    if on is not None:
        query = query.where(AttendanceSession.session_date == on)
    rows = db.scalars(query.order_by(
        AttendanceSession.session_date.desc()).limit(200)).all()
    for row in rows:
        _maybe_auto_lock(db, row)
    return {"sessions": [session_out(db, r, include_roster=False)
                         for r in rows]}


@router.get("/attendance/sessions/{session_id}")
def get_session(session_id: str,
                current: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    return session_out(db, _get_session(db, current, session_id))


def _marks_endpoint(session_id: str, payload: AttendanceMarksIn,
                    current: CurrentUser, db: Session) -> dict:
    session = _get_session(db, current, session_id, write=True)
    if session.status != "draft":
        raise conflict(
            f"Attendance is {session.status}; marks can only change in "
            "draft (admin correction after submit/lock).")
    _apply_marks(db, current, session, payload)
    db.commit()
    return session_out(db, session)


@router.post("/attendance/sessions/{session_id}/marks")
def bulk_mark(session_id: str, payload: AttendanceMarksIn,
              current: CurrentUser = Depends(get_current_user),
              db: Session = Depends(get_db)):
    """Bulk upsert marks; mark_all_present + exceptions supported."""
    return _marks_endpoint(session_id, payload, current, db)


@router.post("/attendance/sessions/{session_id}/save-draft")
def save_draft(session_id: str, payload: AttendanceMarksIn,
               current: CurrentUser = Depends(get_current_user),
               db: Session = Depends(get_db)):
    """Explicit draft save (same payload as /marks; status stays draft)."""
    return _marks_endpoint(session_id, payload, current, db)


@router.post("/attendance/sessions/{session_id}/mark-all-present")
def mark_all_present(session_id: str, payload: AttendanceMarksIn,
                     current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    """Set everyone present, then apply payload.marks as exceptions."""
    payload.mark_all_present = True
    return _marks_endpoint(session_id, payload, current, db)


@router.post("/attendance/sessions/{session_id}/submit")
def submit_session(session_id: str, request: Request,
                   current: CurrentUser = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    session = _get_session(db, current, session_id, write=True)
    if session.status in ("submitted", "locked"):
        return session_out(db, session)  # idempotent, no new notifications
    students = enrolled_students(db, session.section_id)
    records = _records_map(db, session.id)
    unmarked = [s.id for s in students if s.id not in records]
    if unmarked:
        raise ApiError(
            422, "validation_error",
            "Every enrolled student must be marked before submitting.",
            {"unmarked_student_ids": unmarked})
    session.status = "submitted"
    session.submitted_by_user_id = current.id
    session.submitted_at = utcnow()
    absent_ids = [s.id for s in students
                  if records[s.id].status == "absent"]
    notifications = _notify_absences(db, session, absent_ids)
    record_audit(db, current, "attendance.submit", "attendance_session",
                 session.id,
                 {"section_id": session.section_id,
                  "date": session.session_date.isoformat(),
                  "absent_student_ids": absent_ids,
                  "notifications_created": notifications}, request)
    db.commit()
    return session_out(db, session)


@router.post("/attendance/sessions/{session_id}/lock")
def lock_session(session_id: str, request: Request,
                 current: CurrentUser = Depends(require_admin_write),
                 db: Session = Depends(get_db)):
    session = _get_session(db, current, session_id, write=True)
    if session.status == "locked":
        return session_out(db, session)  # idempotent
    if session.status != "submitted":
        raise conflict("Only a submitted session can be locked.")
    session.status = "locked"
    session.locked_by_user_id = current.id
    session.locked_at = utcnow()
    record_audit(db, current, "attendance.lock", "attendance_session",
                 session.id, {"section_id": session.section_id,
                              "date": session.session_date.isoformat()},
                 request)
    db.commit()
    return session_out(db, session)


@router.post("/attendance/sessions/{session_id}/unlock")
def unlock_session(session_id: str, payload: AttendanceUnlockIn,
                   request: Request,
                   current: CurrentUser = Depends(require_admin_write),
                   db: Session = Depends(get_db)):
    """Admin unlock with reason: locked -> submitted, submitted -> draft
    (reopens teacher editing; resubmit will not duplicate notifications)."""
    session = _get_session(db, current, session_id, write=True)
    if session.status == "draft":
        raise conflict("Session is already a draft.")
    before = session.status
    if session.status == "locked":
        session.status = "submitted"
        session.locked_by_user_id = None
        session.locked_at = None
    else:
        session.status = "draft"
        session.submitted_by_user_id = None
        session.submitted_at = None
    record_audit(db, current, "attendance.unlock", "attendance_session",
                 session.id, {"reason": payload.reason,
                              "from_status": before,
                              "to_status": session.status}, request)
    db.commit()
    return session_out(db, session)


@router.post("/attendance/sessions/{session_id}/corrections")
def correct_session(session_id: str, payload: AttendanceCorrectionIn,
                    request: Request,
                    current: CurrentUser = Depends(require_admin_write),
                    db: Session = Depends(get_db)):
    """Admin correction after submit/lock, with reason. Status is
    unchanged; audit records before/after per student. A correction that
    newly marks a student absent notifies guardians+student; removing an
    absence does not retract an already-delivered in-app alert."""
    session = _get_session(db, current, session_id, write=True)
    if session.status == "draft":
        raise conflict(
            "Session is a draft; use /marks instead of a correction.")
    records = _records_map(db, session.id)
    before = {m.student_id: (records[m.student_id].status
                             if m.student_id in records else None)
              for m in payload.marks}
    _apply_marks(db, current, session,
                 AttendanceMarksIn(marks=payload.marks))
    after = {m.student_id: m.status for m in payload.marks}
    newly_absent = [sid for sid, status in after.items()
                    if status == "absent" and before.get(sid) != "absent"]
    notifications = _notify_absences(db, session, newly_absent)
    record_audit(db, current, "attendance.correction",
                 "attendance_session", session.id,
                 {"reason": payload.reason, "before": before,
                  "after": after,
                  "notifications_created": notifications}, request)
    db.commit()
    return session_out(db, session)


# ------------------------------------------------------------------- reads
@router.get("/attendance/pending")
def pending_attendance(on: date | None = Query(None, alias="date"),
                       current: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Sections whose register for the date is not_started or draft.
    Teacher: assigned sections only. Admin/principal: all sections."""
    if current.active_role in ("accounts", "student", "guardian"):
        raise forbidden("Attendance registers are staff-only.")
    on = on or school_today()
    query = select(Section).where(Section.school_id == current.school_id,
                                  Section.status == "active")
    if current.active_role == "teacher":
        query = query.where(Section.id.in_(
            teacher_section_ids(db, current.id) or [""]))
    sections = db.scalars(query).all()
    days = [_section_day(db, s, on) for s in sections]
    days.sort(key=lambda d: (d["grade"] or "", d["section"] or ""))
    pending = [d for d in days if d["status"] in ("not_started", "draft")]
    return {"date": on.isoformat(), "pending": pending}


@router.get("/attendance/sections/{section_id}/summary")
def section_day_summary(section_id: str,
                        on: date | None = Query(None, alias="date"),
                        current: CurrentUser = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    section = _section_access(db, current, section_id)
    return _section_day(db, section, on or school_today())


@router.get("/admin/attendance/overview")
def admin_overview(on: date | None = Query(None, alias="date"),
                   current: CurrentUser = Depends(require_admin_read),
                   db: Session = Depends(get_db)):
    """All sections for a date: submitted/pending oversight (ADM-04)."""
    on = on or school_today()
    sections = db.scalars(select(Section).where(
        Section.school_id == current.school_id,
        Section.status == "active")).all()
    days = [_section_day(db, s, on) for s in sections]
    days.sort(key=lambda d: (d["grade"] or "", d["section"] or ""))
    totals = {"sections": len(days), "submitted": 0, "locked": 0,
              "draft": 0, "not_started": 0}
    for day in days:
        totals[day["status"]] += 1
    totals["submitted_or_locked"] = totals["submitted"] + totals["locked"]
    totals["pending"] = totals["draft"] + totals["not_started"]
    return {"date": on.isoformat(), "sections": days, "totals": totals}


def _student_access(db: Session, current: CurrentUser,
                    student_id: str) -> Student:
    if current.active_role == "accounts":
        raise forbidden("Accounts has no attendance access.")
    student = db.get(Student, student_id)
    if student is None or student.school_id != current.school_id:
        raise not_found()
    if current.active_role in ("school_admin", "principal"):
        return student
    if current.active_role == "student":
        if student.user_id != current.id:
            raise not_found()
        return student
    if current.active_role == "guardian":
        guardian = guardian_profile_for_user(db, current.id)
        link = db.scalar(select(GuardianStudentLink).where(
            GuardianStudentLink.guardian_id == (guardian.id if guardian else ""),
            GuardianStudentLink.student_id == student.id,
            GuardianStudentLink.status == "active")) if guardian else None
        if link is None:
            raise not_found()
        return student
    if current.active_role == "teacher":
        enrollment = active_enrollment(db, student.id)
        if enrollment is None or not teacher_assigned(
                db, current.id, enrollment.section_id):
            raise not_found()
        return student
    raise forbidden()


def _student_attendance(db: Session, student: Student,
                        date_from: date | None, date_to: date | None) -> dict:
    query = (select(AttendanceRecord, AttendanceSession)
             .join(AttendanceSession,
                   AttendanceSession.id == AttendanceRecord.session_id)
             .where(AttendanceRecord.student_id == student.id,
                    AttendanceSession.status.in_(("submitted", "locked"))))
    if date_from is not None:
        query = query.where(AttendanceSession.session_date >= date_from)
    if date_to is not None:
        query = query.where(AttendanceSession.session_date <= date_to)
    rows = db.execute(query.order_by(
        AttendanceSession.session_date.desc())).all()
    records = []
    for record, session in rows:
        section_name, grade_name = section_grade_names(db, session.section_id)
        records.append({
            "date": session.session_date.isoformat(),
            "session_id": session.id, "session_status": session.status,
            "section_id": session.section_id, "section": section_name,
            "grade": grade_name, "status": record.status,
            "note": record.note,
        })
    user = db.get(User, student.user_id)
    enrollment = active_enrollment(db, student.id)
    section_name, grade_name = section_grade_names(
        db, enrollment.section_id if enrollment else None)
    return {
        "student_id": student.id,
        "display_name": user.display_name if user else "",
        "admission_no": student.admission_no,
        "section_id": enrollment.section_id if enrollment else None,
        "section": section_name, "grade": grade_name,
        "records": records,
        "summary": attendance_summary(db, student.id, date_from, date_to),
    }


@router.get("/attendance/me")
def my_attendance(date_from: date | None = Query(None, alias="from"),
                  date_to: date | None = Query(None, alias="to"),
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    if current.active_role != "student":
        raise forbidden("Only students have a personal attendance record.")
    student = student_profile_for_user(db, current.id)
    if student is None:
        raise not_found()
    return _student_attendance(db, student, date_from, date_to)


@router.get("/attendance/students/{student_id}")
def student_attendance(student_id: str,
                       date_from: date | None = Query(None, alias="from"),
                       date_to: date | None = Query(None, alias="to"),
                       current: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    student = _student_access(db, current, student_id)
    return _student_attendance(db, student, date_from, date_to)
