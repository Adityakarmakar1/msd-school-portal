"""Shared M4 scope helpers: section+subject teacher scope, per-student
access (self / actively-linked child / assigned teacher / admin /
principal-read), and section notifications for homework/results.

Conventions follow M2/M3: the JWT active role authorises; tampered or
out-of-scope object ids are 404 (existence not leaked); roles with no
access to a whole surface are 403; principal is read-only; accounts has
no academic access.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser
from app.core.errors import forbidden, not_found
from app.models import (Enrollment, Guardian, GuardianStudentLink, Section,
                        StaffAssignment, Student, Subject)
from app.modules.common import (active_enrollment, get_in_school,
                                guardian_profile_for_user,
                                student_profile_for_user)
from app.modules.notifications import create_notification


def teacher_assigned_subject(db: Session, teacher_user_id: str,
                             section_id: str, subject_id: str) -> bool:
    return db.scalar(select(StaffAssignment.id).where(
        StaffAssignment.teacher_user_id == teacher_user_id,
        StaffAssignment.section_id == section_id,
        StaffAssignment.subject_id == subject_id,
        StaffAssignment.status == "active")) is not None


def teacher_assignment_pairs(db: Session,
                             teacher_user_id: str) -> list[tuple[str, str]]:
    rows = db.execute(select(StaffAssignment.section_id,
                             StaffAssignment.subject_id).where(
        StaffAssignment.teacher_user_id == teacher_user_id,
        StaffAssignment.status == "active")).all()
    return [(r[0], r[1]) for r in rows]


def staff_section_subject(db: Session, current: CurrentUser,
                          section_id: str, subject_id: str,
                          write: bool = False) -> tuple[Section, Subject]:
    """Resolve section+subject for a staff surface (homework/assessments).

    school_admin: any. principal: read only (write -> 403). teacher:
    assigned section+subject only (else 404). Everyone else: 403.
    Unknown/cross-school ids: 404.
    """
    if current.active_role in ("accounts", "student", "guardian"):
        raise forbidden("This is a staff-only surface.")
    section = get_in_school(db, Section, section_id, current.school_id)
    subject = get_in_school(db, Subject, subject_id, current.school_id)
    if current.active_role == "school_admin":
        return section, subject
    if current.active_role == "principal":
        if write:
            raise forbidden("Principal access is read-only.")
        return section, subject
    if current.active_role == "teacher":
        if not teacher_assigned_subject(db, current.id, section.id,
                                        subject.id):
            raise not_found()
        return section, subject
    raise forbidden()


def student_access(db: Session, current: CurrentUser,
                   student_id: str) -> Student:
    """Per-student academic read scope (homework/results/report card).

    student: self only. guardian: actively-linked child only. teacher:
    student enrolled in an assigned section. school_admin/principal:
    any (principal read-only by endpoint design). accounts: 403.
    Out-of-scope or unknown id: 404.
    """
    if current.active_role == "accounts":
        raise forbidden("Accounts has no academic access.")
    student = db.get(Student, student_id or "")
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
        if enrollment is None or db.scalar(select(StaffAssignment.id).where(
                StaffAssignment.teacher_user_id == current.id,
                StaffAssignment.section_id == enrollment.section_id,
                StaffAssignment.status == "active")) is None:
            raise not_found()
        return student
    raise forbidden()


def own_student(db: Session, current: CurrentUser) -> Student:
    if current.active_role != "student":
        raise forbidden("Only students have a personal record here.")
    student = student_profile_for_user(db, current.id)
    if student is None:
        raise not_found()
    return student


def notify_section_families(db: Session, *, school_id: str, section_id: str,
                            category: str, title: str, body: str,
                            related_type: str, related_id: str,
                            dedupe_key: str,
                            exclude_user_id: str | None = None) -> int:
    """In-app notify enrolled students + actively-linked guardians.

    Bodies must stay generic (PRD COMMON-02: no marks/fees/identity in
    lock-screen previews). Dedupe key makes re-publish idempotent.
    Returns notifications created. Push stays disabled (M3 adapter).
    """
    student_ids = list(db.scalars(select(Enrollment.student_id).where(
        Enrollment.section_id == section_id,
        Enrollment.status == "active")).all())
    if not student_ids:
        return 0
    user_ids = set(db.scalars(select(Student.user_id).where(
        Student.id.in_(student_ids))).all())
    guardian_ids = list(db.scalars(select(GuardianStudentLink.guardian_id)
                                   .where(
        GuardianStudentLink.student_id.in_(student_ids),
        GuardianStudentLink.status == "active")).all())
    if guardian_ids:
        user_ids |= set(db.scalars(select(Guardian.user_id).where(
            Guardian.id.in_(guardian_ids))).all())
    user_ids.discard(exclude_user_id)
    created = 0
    for user_id in sorted(user_ids):
        if create_notification(
                db, school_id=school_id, user_id=user_id, category=category,
                title=title, body=body, related_type=related_type,
                related_id=related_id, dedupe_key=dedupe_key) is not None:
            created += 1
    return created


def percentage(obtained: float | None, maximum: float | None) -> float | None:
    if obtained is None or not maximum:
        return None
    return round(obtained / maximum * 100, 2)
