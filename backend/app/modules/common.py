"""Shared lookups/serializers used across modules (school-scoped)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.models import (AcademicYear, Enrollment, Grade, Guardian, Section,
                        Student, User)


def get_in_school(db: Session, model, obj_id: str, school_id: str):
    obj = db.get(model, obj_id or "")
    if obj is None or getattr(obj, "school_id", None) != school_id:
        raise not_found()
    return obj


def current_academic_year(db: Session, school_id: str) -> AcademicYear | None:
    return db.scalar(select(AcademicYear).where(
        AcademicYear.school_id == school_id, AcademicYear.is_current.is_(True)))


def active_enrollment(db: Session, student_id: str) -> Enrollment | None:
    return db.scalar(select(Enrollment).where(
        Enrollment.student_id == student_id, Enrollment.status == "active")
        .order_by(Enrollment.created_at.desc()))


def section_grade_names(db: Session, section_id: str | None) -> tuple[str | None, str | None]:
    if not section_id:
        return None, None
    section = db.get(Section, section_id)
    if section is None:
        return None, None
    grade = db.get(Grade, section.grade_id)
    return section.name, (grade.name if grade else None)


def student_summary(db: Session, student: Student) -> dict:
    user = db.get(User, student.user_id)
    enrollment = active_enrollment(db, student.id)
    section_name, grade_name = section_grade_names(
        db, enrollment.section_id if enrollment else None)
    return {
        "id": student.id,
        "student_id": student.id,
        "user_id": student.user_id,
        "display_name": user.display_name if user else "",
        "identifier": user.identifier if user else "",
        "admission_no": student.admission_no,
        "section": section_name,
        "section_id": enrollment.section_id if enrollment else None,
        "grade": grade_name,
        "status": student.status,
        "account_status": user.status if user else None,
    }


def user_summary(user: User, active_role: str | None = None) -> dict:
    return {
        "id": user.id,
        "user_id": user.id,
        "display_name": user.display_name,
        "identifier": user.identifier,
        "email": user.email,
        "phone": user.phone,
        "school_id": user.school_id,
        "roles": user.roles,
        "active_role": active_role or (user.roles[0] if user.roles else None),
        "status": user.status,
        "account_status": user.status,
    }


def student_profile_for_user(db: Session, user_id: str) -> Student | None:
    return db.scalar(select(Student).where(Student.user_id == user_id))


def guardian_profile_for_user(db: Session, user_id: str) -> Guardian | None:
    return db.scalar(select(Guardian).where(Guardian.user_id == user_id))
