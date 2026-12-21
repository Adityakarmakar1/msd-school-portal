"""Synthetic demo seed — idempotent. Run: python -m app.seed

Creates one fictional school with the demo accounts from the M2 contract
(password Demo@12345 for all; synthetic only, never use in production).
Re-running fills in anything missing and never duplicates or resets
existing accounts.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal, init_db
from app.core.security import hash_password, utcnow
from app.models import (AcademicYear, Enrollment, Grade, Guardian,
                        GuardianStudentLink, Period, RoleGrant, School,
                        Section, StaffAssignment, Student, Subject, Term,
                        TimetableVersion, User)

DEMO_PASSWORD = "Demo@12345"
# One hash reused for every synthetic demo account (seed speed); each real
# account created through the API gets its own salted hash.
_DEMO_HASH = hash_password(DEMO_PASSWORD)


def _get_or_create(db: Session, model, defaults: dict | None = None, **where):
    obj = db.scalar(select(model).filter_by(**where))
    if obj is None:
        obj = model(**where, **(defaults or {}))
        db.add(obj)
        db.flush()
    return obj


def _user(db: Session, school: School, identifier: str, display_name: str,
          roles: list[str]) -> User:
    user = _get_or_create(
        db, User, school_id=school.id, identifier=identifier,
        defaults={"display_name": display_name, "password_hash": _DEMO_HASH,
                  "status": "active"})
    for role in roles:
        _get_or_create(db, RoleGrant, user_id=user.id, role=role,
                       defaults={"school_id": school.id})
    return user


def seed_demo(db: Session) -> dict:
    school = _get_or_create(db, School, code="MSD-DEMO",
                            defaults={"name": "MSD Public School (Demo)"})

    year = _get_or_create(db, AcademicYear, school_id=school.id, name="2026-27",
                          defaults={"starts_on": date(2026, 4, 1),
                                    "ends_on": date(2027, 3, 31),
                                    "is_current": True})
    _get_or_create(db, Term, academic_year_id=year.id, name="Term 1",
                   defaults={"school_id": school.id,
                             "starts_on": date(2026, 4, 1),
                             "ends_on": date(2026, 9, 30)})

    grade_v = _get_or_create(db, Grade, school_id=school.id, name="V",
                             defaults={"sort_order": 5})
    grade_viii = _get_or_create(db, Grade, school_id=school.id, name="VIII",
                                defaults={"sort_order": 8})
    sec_vb = _get_or_create(db, Section, grade_id=grade_v.id, name="B",
                            defaults={"school_id": school.id, "capacity": 40})
    sec_viiia = _get_or_create(db, Section, grade_id=grade_viii.id, name="A",
                               defaults={"school_id": school.id, "capacity": 40})
    sec_viiib = _get_or_create(db, Section, grade_id=grade_viii.id, name="B",
                               defaults={"school_id": school.id, "capacity": 40})

    subjects = {}
    for name, code in [("Mathematics", "MATH"), ("Science", "SCI"),
                       ("English", "ENG"), ("Social Science", "SST"),
                       ("Computer", "COMP")]:
        subjects[name] = _get_or_create(db, Subject, school_id=school.id,
                                        name=name, defaults={"code": code})

    _user(db, school, "admin@demo.msd", "Demo Admin", ["school_admin"])
    _user(db, school, "principal@demo.msd", "Demo Principal", ["principal"])
    _user(db, school, "accounts@demo.msd", "Demo Accounts", ["accounts"])
    teacher = _user(db, school, "teacher@demo.msd", "Demo Teacher", ["teacher"])
    teacher2 = _user(db, school, "teacher2@demo.msd", "Demo Teacher Two", ["teacher"])
    guardian_user = _user(db, school, "guardian@demo.msd", "Demo Guardian", ["guardian"])
    guardian2_user = _user(db, school, "guardian2@demo.msd", "Demo Guardian Two",
                           ["guardian"])
    guardian = _get_or_create(db, Guardian, user_id=guardian_user.id,
                              defaults={"school_id": school.id})
    guardian2 = _get_or_create(db, Guardian, user_id=guardian2_user.id,
                               defaults={"school_id": school.id})

    # 12 synthetic students across the three sections.
    roster = [
        ("student@demo.msd", "Aarav Verma", "MSD1001", sec_viiia),
        ("student2@demo.msd", "Meera Nair", "MSD1002", sec_viiia),
        ("student3@demo.msd", "Kabir Singh", "MSD1003", sec_viiia),
        ("student4@demo.msd", "Ananya Rao", "MSD1004", sec_viiia),
        ("student5@demo.msd", "Rohan Gupta", "MSD1005", sec_viiib),
        ("student6@demo.msd", "Isha Patel", "MSD1006", sec_viiib),
        ("student7@demo.msd", "Arjun Das", "MSD1007", sec_viiib),
        ("student8@demo.msd", "Sana Khan", "MSD1008", sec_viiib),
        ("student9@demo.msd", "Vihaan Verma", "MSD1009", sec_vb),
        ("student10@demo.msd", "Diya Sharma", "MSD1010", sec_vb),
        ("student11@demo.msd", "Advik Menon", "MSD1011", sec_vb),
        ("student12@demo.msd", "Myra Joshi", "MSD1012", sec_vb),
    ]
    students: dict[str, Student] = {}
    for identifier, name, admission_no, section in roster:
        user = _user(db, school, identifier, name, ["student"])
        student = _get_or_create(db, Student, user_id=user.id,
                                 defaults={"school_id": school.id,
                                           "admission_no": admission_no})
        students[identifier] = student
        _get_or_create(db, Enrollment, student_id=student.id,
                       section_id=section.id, academic_year_id=year.id,
                       defaults={"school_id": school.id})

    # guardian@ -> 2 children in different sections (VIII-A + V-B);
    # guardian2@ -> 1 other child (VIII-B).
    for guardian_profile, student, relationship in [
            (guardian, students["student@demo.msd"], "father"),
            (guardian, students["student9@demo.msd"], "father"),
            (guardian2, students["student5@demo.msd"], "mother")]:
        _get_or_create(db, GuardianStudentLink,
                       guardian_id=guardian_profile.id, student_id=student.id,
                       defaults={"school_id": school.id,
                                 "relationship": relationship,
                                 "can_pay": True, "can_pickup": True})

    _get_or_create(db, StaffAssignment, teacher_user_id=teacher.id,
                   section_id=sec_viiia.id, subject_id=subjects["Mathematics"].id,
                   defaults={"school_id": school.id, "is_class_teacher": True})
    _get_or_create(db, StaffAssignment, teacher_user_id=teacher2.id,
                   section_id=sec_vb.id, subject_id=subjects["Mathematics"].id,
                   defaults={"school_id": school.id, "is_class_teacher": True})

    version = _get_or_create(db, TimetableVersion, school_id=school.id, number=1,
                             defaults={"status": "published",
                                       "published_at": utcnow()})
    periods = [
        (sec_viiia, "Mathematics", teacher, 1, 1, "08:00", "08:45", "R-201"),
        (sec_viiia, "Science", teacher, 1, 2, "08:45", "09:30", "R-201"),
        (sec_viiia, "English", teacher, 2, 1, "08:00", "08:45", "R-201"),
        (sec_viiia, "Social Science", teacher, 3, 1, "08:00", "08:45", "R-201"),
        (sec_viiia, "Computer", teacher, 4, 1, "08:00", "08:45", "LAB-1"),
        (sec_viiib, "Mathematics", teacher2, 2, 2, "08:45", "09:30", "R-202"),
        (sec_viiib, "English", teacher2, 3, 2, "08:45", "09:30", "R-202"),
        (sec_vb, "Mathematics", teacher2, 1, 1, "08:00", "08:45", "R-105"),
        (sec_vb, "English", teacher2, 1, 2, "08:45", "09:30", "R-105"),
        (sec_vb, "Science", teacher2, 2, 1, "08:00", "08:45", "R-105"),
    ]
    for section, subject_name, period_teacher, day, period_no, start, end, room in periods:
        _get_or_create(db, Period, version_id=version.id, section_id=section.id,
                       day_of_week=day, period_no=period_no,
                       defaults={"school_id": school.id,
                                 "subject_id": subjects[subject_name].id,
                                 "teacher_user_id": period_teacher.id,
                                 "start_time": start, "end_time": end,
                                 "room": room})
    db.commit()
    return {"school": school.name, "students": len(students)}


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        summary = seed_demo(db)
        print(f"Seeded demo data: {summary}")
        print("Demo accounts (password Demo@12345): admin@demo.msd, "
              "principal@demo.msd, accounts@demo.msd, teacher@demo.msd, "
              "teacher2@demo.msd, guardian@demo.msd, guardian2@demo.msd, "
              "student@demo.msd")
    finally:
        db.close()


if __name__ == "__main__":
    main()
