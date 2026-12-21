"""Shared M3 scope/audience helpers: who may see what, attendance maths,
today's timetable, notice/calendar visibility + serializers.

Authorisation follows M2: the JWT *active role* authorises the request;
object scope (assigned section, actively-linked child, self) is checked
against the DB on every call. school_admin/principal have school-wide
read oversight of notices/calendar/attendance; accounts has no
attendance access. Notification *recipients* are the primary audience
only (admin/principal are not notified about every section notice).
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import CurrentUser
from app.core.errors import ApiError, not_found
from app.core.security import as_aware, utcnow
from app.models import (AUDIENCE_ROLES, STAFF_ROLES, AttendanceRecord,
                        AttendanceSession, CalendarEvent, Enrollment, Grade,
                        Guardian, GuardianStudentLink, Notice, NoticeRead,
                        Period, RoleGrant, Section, StaffAssignment, Student,
                        Subject, TimetableVersion, User)
from app.modules.common import (active_enrollment, guardian_profile_for_user,
                                section_grade_names, student_profile_for_user)


def school_tz() -> ZoneInfo:
    try:
        return ZoneInfo(settings.school_timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def school_today() -> date:
    """Today in the school timezone (PRD: Asia/Kolkata), not server UTC."""
    return datetime.now(school_tz()).date()


def iso(dt: datetime | None) -> str | None:
    dt = as_aware(dt)
    return dt.isoformat() if dt else None


# ------------------------------------------------------------------ scope
def teacher_section_ids(db: Session, teacher_user_id: str) -> list[str]:
    rows = db.scalars(select(StaffAssignment.section_id).where(
        StaffAssignment.teacher_user_id == teacher_user_id,
        StaffAssignment.status == "active").distinct()).all()
    return list(rows)


def teacher_assigned(db: Session, teacher_user_id: str,
                     section_id: str) -> bool:
    return db.scalar(select(StaffAssignment.id).where(
        StaffAssignment.teacher_user_id == teacher_user_id,
        StaffAssignment.section_id == section_id,
        StaffAssignment.status == "active")) is not None


def enrolled_students(db: Session, section_id: str) -> list[Student]:
    enrollments = db.scalars(select(Enrollment).where(
        Enrollment.section_id == section_id,
        Enrollment.status == "active")).all()
    students = [s for s in (db.get(Student, e.student_id)
                            for e in enrollments) if s is not None]
    students.sort(key=lambda s: (db.get(User, s.user_id).display_name
                                 if db.get(User, s.user_id) else ""))
    return students


def linked_children(db: Session,
                    guardian_user_id: str) -> list[tuple[GuardianStudentLink, Student]]:
    guardian = guardian_profile_for_user(db, guardian_user_id)
    if guardian is None:
        return []
    links = db.scalars(select(GuardianStudentLink).where(
        GuardianStudentLink.guardian_id == guardian.id,
        GuardianStudentLink.status == "active")).all()
    out = []
    for link in links:
        student = db.get(Student, link.student_id)
        if student is not None:
            out.append((link, student))
    out.sort(key=lambda pair: pair[1].admission_no)
    return out


def _student_section_grade(db: Session,
                           student: Student) -> tuple[str | None, str | None]:
    enrollment = active_enrollment(db, student.id)
    if enrollment is None:
        return None, None
    section = db.get(Section, enrollment.section_id)
    return enrollment.section_id, (section.grade_id if section else None)


def _scope_ids(db: Session, current: CurrentUser) -> tuple[set[str], set[str]]:
    """(section_ids, grade_ids) the current user is scoped to, by role."""
    sections: set[str] = set()
    if current.active_role == "student":
        student = student_profile_for_user(db, current.id)
        if student is not None:
            section_id, _ = _student_section_grade(db, student)
            if section_id:
                sections.add(section_id)
    elif current.active_role == "guardian":
        for _link, student in linked_children(db, current.id):
            section_id, _ = _student_section_grade(db, student)
            if section_id:
                sections.add(section_id)
    elif current.active_role == "teacher":
        sections = set(teacher_section_ids(db, current.id))
    grades: set[str] = set()
    for section_id in sections:
        section = db.get(Section, section_id)
        if section is not None:
            grades.add(section.grade_id)
    return sections, grades


def audience_visible(db: Session, current: CurrentUser, audience_type: str,
                     audience_ref: str | None) -> bool:
    """May the current user (active role) see this audience-scoped item?"""
    if current.active_role in ("school_admin", "principal"):
        return True  # school-wide read oversight (principal read-only)
    if audience_type == "whole_school":
        return True
    if audience_type == "role":
        if audience_ref == "staff":
            return current.active_role in STAFF_ROLES
        return current.active_role == audience_ref
    sections, grades = _scope_ids(db, current)
    if audience_type == "section":
        return audience_ref in sections
    if audience_type == "grade":
        return audience_ref in grades
    return False


def validate_audience(db: Session, school_id: str, audience_type: str,
                      audience_ref: str | None) -> str | None:
    """Normalise/validate an audience; unknown grade/section ids are 404
    (M2 tampered-id convention), a missing/invalid ref is 422."""
    if audience_type == "whole_school":
        return None
    if not audience_ref:
        raise ApiError(422, "validation_error",
                       "audience_ref is required for this audience_type.",
                       {"audience_ref": ["required"]})
    if audience_type == "role":
        if audience_ref not in AUDIENCE_ROLES:
            raise ApiError(422, "validation_error", "Unknown audience role.",
                           {"audience_ref": [f"unknown role: {audience_ref}"]})
        return audience_ref
    model = Grade if audience_type == "grade" else Section
    obj = db.get(model, audience_ref)
    if obj is None or obj.school_id != school_id:
        raise not_found()
    return audience_ref


def audience_recipient_user_ids(db: Session, school_id: str,
                                audience_type: str,
                                audience_ref: str | None,
                                exclude_user_id: str | None = None) -> list[str]:
    """Primary-audience recipients for in-app notifications.

    Students enrolled in scope, guardians actively linked to them, and
    teachers assigned in scope; whole-school/role audiences resolve via
    role grants. Disabled accounts are skipped; pending-activation
    accounts still receive the inbox record for when they activate.
    """
    user_ids: set[str] = set()
    if audience_type == "whole_school":
        user_ids = set(db.scalars(select(User.id).where(
            User.school_id == school_id, User.status != "disabled")).all())
    elif audience_type == "role":
        roles = STAFF_ROLES if audience_ref == "staff" else (audience_ref,)
        user_ids = set(db.scalars(
            select(RoleGrant.user_id).join(User, User.id == RoleGrant.user_id)
            .where(RoleGrant.school_id == school_id,
                   RoleGrant.role.in_(roles),
                   User.status != "disabled")).all())
    else:
        if audience_type == "grade":
            section_ids = list(db.scalars(select(Section.id).where(
                Section.school_id == school_id,
                Section.grade_id == audience_ref)).all())
        else:
            section_ids = [audience_ref] if audience_ref else []
        student_ids = list(db.scalars(select(Enrollment.student_id).where(
            Enrollment.section_id.in_(section_ids),
            Enrollment.status == "active")).all()) if section_ids else []
        if student_ids:
            user_ids |= set(db.scalars(select(Student.user_id).where(
                Student.id.in_(student_ids))).all())
            guardian_ids = list(db.scalars(
                select(GuardianStudentLink.guardian_id).where(
                    GuardianStudentLink.student_id.in_(student_ids),
                    GuardianStudentLink.status == "active")).all())
            if guardian_ids:
                user_ids |= set(db.scalars(select(Guardian.user_id).where(
                    Guardian.id.in_(guardian_ids))).all())
        if section_ids:
            user_ids |= set(db.scalars(
                select(StaffAssignment.teacher_user_id).where(
                    StaffAssignment.section_id.in_(section_ids),
                    StaffAssignment.status == "active")).all())
        if user_ids:
            user_ids = set(db.scalars(select(User.id).where(
                User.id.in_(user_ids), User.school_id == school_id,
                User.status != "disabled")).all())
    user_ids.discard(exclude_user_id)
    return sorted(user_ids)


# -------------------------------------------------------------- attendance
def attendance_summary(db: Session, student_id: str,
                       date_from: date | None = None,
                       date_to: date | None = None) -> dict:
    """Counts over submitted/locked sessions only (drafts never count).

    percentage = (present + late) / total * 100, rounded to 2dp; explicit
    null when there are no submitted days yet (never a fabricated 0/100).
    Leave counts in the denominator (total submitted records).
    """
    query = (select(AttendanceRecord.status)
             .join(AttendanceSession,
                   AttendanceSession.id == AttendanceRecord.session_id)
             .where(AttendanceRecord.student_id == student_id,
                    AttendanceSession.status.in_(("submitted", "locked"))))
    if date_from is not None:
        query = query.where(AttendanceSession.session_date >= date_from)
    if date_to is not None:
        query = query.where(AttendanceSession.session_date <= date_to)
    counts = {"present": 0, "absent": 0, "late": 0, "leave": 0}
    for status in db.scalars(query).all():
        if status in counts:
            counts[status] += 1
    total = sum(counts.values())
    percentage = (round((counts["present"] + counts["late"]) / total * 100, 2)
                  if total else None)
    return {**counts, "total": total, "denominator": total,
            "percentage": percentage}


# --------------------------------------------------------------- timetable
def period_out(db: Session, period: Period) -> dict:
    section_name, grade_name = section_grade_names(db, period.section_id)
    subject = db.get(Subject, period.subject_id)
    teacher = db.get(User, period.teacher_user_id)
    return {
        "id": period.id, "section_id": period.section_id,
        "section": section_name, "grade": grade_name,
        "subject_id": period.subject_id,
        "subject": subject.name if subject else None,
        "teacher": teacher.display_name if teacher else None,
        "teacher_user_id": period.teacher_user_id,
        "day_of_week": period.day_of_week, "period_no": period.period_no,
        "start_time": period.start_time, "end_time": period.end_time,
        "room": period.room,
    }


def today_periods(db: Session, school_id: str,
                  section_id: str | None = None,
                  teacher_user_id: str | None = None,
                  on: date | None = None) -> list[dict]:
    """Published-timetable periods for a section or a teacher, today
    (school timezone). Empty list on Sunday / no published timetable."""
    on = on or school_today()
    version = db.scalar(select(TimetableVersion).where(
        TimetableVersion.school_id == school_id,
        TimetableVersion.status == "published")
        .order_by(TimetableVersion.number.desc()))
    if version is None:
        return []
    query = select(Period).where(
        Period.version_id == version.id,
        Period.day_of_week == on.isoweekday())  # Mon=1 .. Sun=7 (none Sun)
    if section_id:
        query = query.where(Period.section_id == section_id)
    if teacher_user_id:
        query = query.where(Period.teacher_user_id == teacher_user_id)
    rows = db.scalars(query.order_by(Period.period_no)).all()
    return [period_out(db, r) for r in rows]


# ----------------------------------------------------------------- notices
def notice_is_live(notice: Notice, now: datetime | None = None) -> bool:
    """Published, publish time reached, not expired."""
    now = now or utcnow()
    if notice.status != "published":
        return False
    if notice.publish_at is not None and as_aware(notice.publish_at) > now:
        return False
    if notice.expires_at is not None and as_aware(notice.expires_at) <= now:
        return False
    return True


def _audience_label(db: Session, audience_type: str,
                    audience_ref: str | None) -> str:
    if audience_type == "whole_school":
        return "Whole school"
    if audience_type == "role":
        return f"Role: {audience_ref}"
    if audience_type == "grade":
        grade = db.get(Grade, audience_ref or "")
        return f"Grade {grade.name}" if grade else "Grade"
    section_name, grade_name = section_grade_names(db, audience_ref)
    return f"{grade_name}-{section_name}" if section_name else "Section"


def notice_out(db: Session, notice: Notice,
               read: NoticeRead | None = None) -> dict:
    author = db.get(User, notice.author_user_id)
    now = utcnow()
    return {
        "id": notice.id, "title": notice.title, "body": notice.body,
        "category": notice.category,
        "audience_type": notice.audience_type,
        "audience_ref": notice.audience_ref,
        "audience_label": _audience_label(
            db, notice.audience_type, notice.audience_ref),
        "status": notice.status, "pinned": notice.pinned,
        "requires_ack": notice.requires_ack,
        "author_user_id": notice.author_user_id,
        "author": author.display_name if author else None,
        "publish_at": iso(notice.publish_at),
        "published_at": iso(notice.published_at),
        "expires_at": iso(notice.expires_at),
        "is_expired": bool(notice.expires_at
                           and as_aware(notice.expires_at) <= now),
        "is_scheduled": bool(notice.status == "published"
                             and notice.publish_at
                             and as_aware(notice.publish_at) > now),
        "is_read": bool(read and read.read_at),
        "read_at": iso(read.read_at) if read else None,
        "acknowledged_at": iso(read.acknowledged_at) if read else None,
        "created_at": iso(notice.created_at),
        "updated_at": iso(notice.updated_at),
    }


def visible_notices(db: Session, current: CurrentUser) -> list[Notice]:
    """Live (published, due, unexpired) notices visible to the user,
    pinned first, then newest."""
    rows = db.scalars(select(Notice).where(
        Notice.school_id == current.school_id,
        Notice.status == "published")).all()
    live = [n for n in rows if notice_is_live(n)
            and audience_visible(db, current, n.audience_type, n.audience_ref)]
    live.sort(key=lambda n: (n.pinned,
                             as_aware(n.published_at or n.created_at)
                             or datetime.min.replace(tzinfo=timezone.utc)),
              reverse=True)
    return live


def notice_reads_map(db: Session, user_id: str,
                     notice_ids: list[str]) -> dict[str, NoticeRead]:
    if not notice_ids:
        return {}
    rows = db.scalars(select(NoticeRead).where(
        NoticeRead.user_id == user_id,
        NoticeRead.notice_id.in_(notice_ids))).all()
    return {r.notice_id: r for r in rows}


def unread_notice_count(db: Session, current: CurrentUser) -> int:
    notices = visible_notices(db, current)
    reads = notice_reads_map(db, current.id, [n.id for n in notices])
    return sum(1 for n in notices
               if not (reads.get(n.id) and reads[n.id].read_at))


# ---------------------------------------------------------------- calendar
def event_out(db: Session, event: CalendarEvent) -> dict:
    author = db.get(User, event.author_user_id)
    return {
        "id": event.id, "title": event.title,
        "description": event.description, "category": event.category,
        "starts_at": iso(event.starts_at), "ends_at": iso(event.ends_at),
        "all_day": event.all_day, "location": event.location,
        "audience_type": event.audience_type,
        "audience_ref": event.audience_ref,
        "audience_label": _audience_label(
            db, event.audience_type, event.audience_ref),
        "status": event.status,
        "author_user_id": event.author_user_id,
        "author": author.display_name if author else None,
        "created_at": iso(event.created_at),
        "updated_at": iso(event.updated_at),
    }


def visible_events(db: Session, current: CurrentUser,
                   starts_from: datetime | None = None,
                   starts_to: datetime | None = None) -> list[CalendarEvent]:
    """Events overlapping [starts_from, starts_to] visible to the user.
    Drafts are visible only to school_admin/principal (oversight)."""
    query = select(CalendarEvent).where(
        CalendarEvent.school_id == current.school_id)
    if starts_from is not None:
        query = query.where(CalendarEvent.ends_at >= starts_from)
    if starts_to is not None:
        query = query.where(CalendarEvent.starts_at <= starts_to)
    rows = db.scalars(query.order_by(CalendarEvent.starts_at)).all()
    oversight = current.active_role in ("school_admin", "principal")
    return [e for e in rows
            if (e.status == "published" or oversight)
            and audience_visible(db, current, e.audience_type, e.audience_ref)]


def upcoming_events(db: Session, current: CurrentUser,
                    limit: int = 3) -> list[CalendarEvent]:
    now = utcnow()
    events = [e for e in visible_events(db, current, starts_from=now)
              if e.status == "published"]
    return events[:limit]


def day_bounds_utc(on: date) -> tuple[datetime, datetime]:
    """[start, end] of a school-local day as aware UTC datetimes."""
    start = datetime.combine(on, time.min, tzinfo=school_tz())
    return start.astimezone(timezone.utc), (
        start + timedelta(days=1)).astimezone(timezone.utc)
