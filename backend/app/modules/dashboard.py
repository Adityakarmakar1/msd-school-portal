"""Role dashboards: GET /dashboard, shape by JWT active role.

Every aggregate is computed from the DB at request time; missing data is
explicit null/empty (e.g. attendance percentage null before any submitted
day), never fabricated. The M2 /admin/dashboard endpoint is unchanged;
the school_admin/principal variant here extends those counts with M3
attendance/notices/calendar aggregates.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import CurrentUser, get_current_user
from app.models import (STAFF_ROLES, Enrollment, Guardian, Notice,
                        RoleGrant, Section, StaffAssignment, Student,
                        Subject, TimetableVersion, User)
from app.modules.assessments import (admin_academic_counts,
                                     latest_result_summary,
                                     teacher_assessment_summary)
from app.modules.attendance import _section_day
from app.modules.homework import (homework_counts_for_student,
                                  teacher_homework_summary)
from app.modules.common import (active_enrollment, section_grade_names,
                                student_profile_for_user)
from app.modules.finance import (fees_summary_for_student,
                                 finance_school_summary)
from app.modules.notifications import unread_count as unread_notifications
from app.modules.scope import (attendance_summary, event_out,
                               linked_children, notice_out,
                               notice_reads_map, school_today,
                               today_periods,
                               unread_notice_count, upcoming_events,
                               visible_notices)

router = APIRouter(tags=["dashboard"])


def _common(db: Session, current: CurrentUser) -> dict:
    notices = visible_notices(db, current)
    reads = notice_reads_map(db, current.id, [n.id for n in notices[:3]])
    return {
        "role": current.active_role,
        "date": school_today().isoformat(),
        "unread_notifications": unread_notifications(db, current.id),
        "unread_notices": unread_notice_count(db, current),
        "latest_notices": [notice_out(db, n, reads.get(n.id))
                           for n in notices[:3]],
        "upcoming_events": [event_out(db, e)
                            for e in upcoming_events(db, current, 3)],
    }


def _student_block(db: Session, school_id: str, student: Student,
                   current: CurrentUser | None = None) -> dict:
    user = db.get(User, student.user_id)
    enrollment = active_enrollment(db, student.id)
    section_id = enrollment.section_id if enrollment else None
    section_name, grade_name = section_grade_names(db, section_id)
    return {
        "student_id": student.id,
        "display_name": user.display_name if user else "",
        "admission_no": student.admission_no,
        "section_id": section_id, "section": section_name,
        "grade": grade_name,
        "attendance": attendance_summary(db, student.id),
        # M4: homework pending/overdue/done + latest published result
        # (explicit null before any publication, never fabricated).
        "homework": homework_counts_for_student(db, student),
        "latest_result": (latest_result_summary(db, current, student)
                          if current is not None else None),
        "today_timetable": (today_periods(db, school_id, section_id=section_id)
                            if section_id else []),
        # M5: fee dues summary (paise); student view stays read-only and
        # guardian blocks add can_pay alongside (STU-07 / PAR-05).
        "fees": fees_summary_for_student(db, student.id),
    }


def _admin_counts(db: Session, school_id: str) -> dict:
    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(
            model.school_id == school_id, *where)) or 0

    staff_ids = db.scalars(select(RoleGrant.user_id).where(
        RoleGrant.school_id == school_id,
        RoleGrant.role.in_(STAFF_ROLES)).distinct()).all()
    version = db.scalar(select(TimetableVersion).where(
        TimetableVersion.school_id == school_id,
        TimetableVersion.status == "published")
        .order_by(TimetableVersion.number.desc())) or db.scalar(
        select(TimetableVersion).where(
            TimetableVersion.school_id == school_id,
            TimetableVersion.status == "draft")
        .order_by(TimetableVersion.number.desc()))
    today = school_today()
    sections = db.scalars(select(Section).where(
        Section.school_id == school_id, Section.status == "active")).all()
    days = [_section_day(db, s, today) for s in sections]
    attendance_today = {"date": today.isoformat(), "sections": len(days),
                        "submitted": 0, "locked": 0, "draft": 0,
                        "not_started": 0}
    for day in days:
        attendance_today[day["status"]] += 1
    attendance_today["submitted_or_locked"] = (
        attendance_today["submitted"] + attendance_today["locked"])
    attendance_today["pending"] = (
        attendance_today["draft"] + attendance_today["not_started"])
    return {
        "students": count(Student), "guardians": count(Guardian),
        "staff": len(staff_ids), "sections": count(Section),
        "subjects": count(Subject),
        "pending_invites": count(User, User.status == "pending_activation"),
        "timetable": {"status": version.status if version else "none",
                      "version": version.number if version else 0},
        "attendance_today": attendance_today,
        "attendance_sections": sorted(
            days, key=lambda d: (d["grade"] or "", d["section"] or "")),
        "notices": {"published": count(Notice, Notice.status == "published"),
                    "drafts": count(Notice, Notice.status == "draft")},
    }


@router.get("/dashboard")
def dashboard(current: CurrentUser = Depends(get_current_user),
              db: Session = Depends(get_db)):
    out = _common(db, current)
    role = current.active_role
    if role == "student":
        student = student_profile_for_user(db, current.id)
        out["student"] = (_student_block(db, current.school_id, student,
                                         current)
                          if student else None)
        # Convenience mirrors of the student block for simple clients.
        out["attendance"] = out["student"]["attendance"] if student else None
        out["today_timetable"] = (out["student"]["today_timetable"]
                                  if student else [])
        out["homework"] = out["student"]["homework"] if student else None
        out["homework_pending"] = (out["student"]["homework"]["pending"]
                                   if student else None)
        out["latest_result"] = (out["student"]["latest_result"]
                                if student else None)
        out["fees"] = out["student"]["fees"] if student else None
    elif role == "guardian":
        out["children"] = [
            {**_student_block(db, current.school_id, student, current),
             "relationship": link.relationship,
             "can_pay": link.can_pay, "can_pickup": link.can_pickup}
            for link, student in linked_children(db, current.id)]
    elif role == "teacher":
        today = school_today()
        assignments = db.scalars(select(StaffAssignment).where(
            StaffAssignment.teacher_user_id == current.id,
            StaffAssignment.status == "active")).all()
        by_section: dict[str, dict] = {}
        for row in assignments:
            section_name, grade_name = section_grade_names(db, row.section_id)
            subject = db.get(Subject, row.subject_id)
            entry = by_section.setdefault(row.section_id, {
                "section_id": row.section_id, "section": section_name,
                "grade": grade_name, "subjects": [],
                "is_class_teacher": False, "student_count": 0})
            if subject and subject.name not in entry["subjects"]:
                entry["subjects"].append(subject.name)
            entry["is_class_teacher"] = (entry["is_class_teacher"]
                                         or row.is_class_teacher)
        pending = []
        for section_id, entry in by_section.items():
            entry["student_count"] = db.scalar(
                select(func.count()).select_from(Enrollment).where(
                    Enrollment.section_id == section_id,
                    Enrollment.status == "active")) or 0
            section = db.get(Section, section_id)
            day = _section_day(db, section, today) if section else None
            entry["attendance_today"] = day
            if day and day["status"] in ("not_started", "draft"):
                pending.append(day)
        out["assigned_sections"] = sorted(
            by_section.values(),
            key=lambda e: (e["grade"] or "", e["section"] or ""))
        out["pending_attendance"] = pending
        out["homework_summary"] = teacher_homework_summary(db, current)
        out["assessments"] = teacher_assessment_summary(db, current)
        out["today_timetable"] = today_periods(
            db, current.school_id, teacher_user_id=current.id)
    elif role in ("school_admin", "principal"):
        out.update(_admin_counts(db, current.school_id))
        out["read_only"] = role == "principal"
        out["upcoming_events_count"] = len(out["upcoming_events"])
        out.update(admin_academic_counts(db, current.school_id))
        # M5: finance summary (principal read-only, same numbers).
        out["fees"] = finance_school_summary(db, current.school_id)
    elif role == "accounts":
        # M5: accounts is the finance operator (collections/outstanding);
        # still no attendance or academic detail.
        out["read_only"] = False
        out["fees"] = finance_school_summary(db, current.school_id)
        out["students"] = db.scalar(
            select(func.count()).select_from(Student).where(
                Student.school_id == current.school_id)) or 0
        out["sections"] = db.scalar(
            select(func.count()).select_from(Section).where(
                Section.school_id == current.school_id)) or 0
    return out
