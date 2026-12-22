"""Synthetic demo seed — idempotent. Run: python -m app.seed

Creates one fictional school with the demo accounts from the M2 contract
(password Demo@12345 for all; synthetic only, never use in production).
Re-running fills in anything missing and never duplicates or resets
existing accounts.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal, init_db
from app.core.security import hash_password, utcnow
from app.modules.scope import school_today
from app.models import (AcademicYear, Assessment, AssessmentType,
                        AttendanceRecord, AttendanceSession, CalendarEvent,
                        Enrollment, FeeConcession, FeeHead, FeeStructure,
                        FeeStructureItem, Grade, GradeBand, Guardian,
                        GuardianStudentLink, Homework,
                        HomeworkStudentStatus, MarkEntry, Notice, Period,
                        PublishedMark, ResultPublication, RoleGrant, School,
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



def _past_school_days(count: int = 10) -> list[date]:
    """The last `count` weekdays (Mon-Fri) before today, oldest first."""
    days: list[date] = []
    cursor = school_today() - timedelta(days=1)
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    return list(reversed(days))


def _seed_m3(db: Session, school: School, admin_user: User, teacher: User,
             teacher2: User, grade_v: Grade, grade_viii: Grade,
             sec_vb: Section, sec_viiia: Section, sec_viiib: Section,
             students_by_section: dict[str, list[Student]]) -> dict:
    """M3 synthetic data: attendance history, notices, calendar events.

    Idempotent (get-or-create on natural keys) and never overwrites
    existing rows, so re-running after real use changes nothing.
    Seeded history is inserted directly: no absence/notice notifications
    are backfilled for it (in-app alerts start from live submissions).
    """
    now = utcnow()
    submitters = {sec_viiia.id: teacher, sec_vb.id: teacher2,
                  sec_viiib.id: admin_user}  # VIII-B has no assigned teacher
    sessions = records = 0
    for section in (sec_viiia, sec_viiib, sec_vb):
        submitter = submitters[section.id]
        roster = students_by_section.get(section.id, [])
        for day_index, day in enumerate(_past_school_days(10)):
            session = _get_or_create(
                db, AttendanceSession, school_id=school.id,
                section_id=section.id, session_date=day,
                defaults={"status": "submitted",
                          "created_by_user_id": submitter.id,
                          "submitted_by_user_id": submitter.id,
                          "submitted_at": datetime.combine(
                              day, time(3, 30), tzinfo=timezone.utc)})
            sessions += 1
            for index, student in enumerate(roster):
                # Deterministic mostly-present pattern (~92% present+late).
                code = (index * 7 + day_index * 3) % 25
                status = ("absent" if code == 0 else
                          "late" if code == 1 else
                          "leave" if code == 2 else "present")
                _get_or_create(
                    db, AttendanceRecord, session_id=session.id,
                    student_id=student.id,
                    defaults={"school_id": school.id, "status": status,
                              "marked_by_user_id": submitter.id})
                records += 1
    # Today's register for VIII-A left as an unsubmitted draft so the
    # teacher pending list is non-empty in the demo (any weekday).
    _get_or_create(db, AttendanceSession, school_id=school.id,
                   section_id=sec_viiia.id, session_date=school_today(),
                   defaults={"status": "draft",
                             "created_by_user_id": teacher.id})

    notices = [
        ("Welcome to the MSD demo portal (synthetic)", admin_user,
         "whole_school", None, "general", True, False, "published"),
        ("Grade VIII demo assessment week", admin_user,
         "grade", grade_viii.id, "exam", False, True, "published"),
        ("VIII-A demo class reminder", teacher,
         "section", sec_viiia.id, "academic", False, False, "published"),
        ("Guardian demo update", admin_user,
         "role", "guardian", "general", False, False, "published"),
        ("Draft demo notice (not published)", admin_user,
         "whole_school", None, "general", False, False, "draft"),
    ]
    for title, author, audience_type, ref, category, pinned, ack, status in notices:
        _get_or_create(
            db, Notice, school_id=school.id, title=title,
            defaults={"author_user_id": author.id,
                      "body": "Synthetic demo notice. No real school "
                              "information.",
                      "category": category, "audience_type": audience_type,
                      "audience_ref": ref, "status": status,
                      "pinned": pinned, "requires_ack": ack,
                      "publish_at": now - timedelta(days=1)
                      if status == "published" else None,
                      "published_at": now - timedelta(days=1)
                      if status == "published" else None,
                      "expires_at": now + timedelta(days=30)})

    events = [
        ("Demo whole-school assembly", 3, "whole_school", None, "Assembly hall"),
        ("Grade VIII demo science exhibition", 7, "grade", grade_viii.id, "Science block"),
        ("VIII-A demo parent-teacher meeting", 10, "section", sec_viiia.id, "Room R-201"),
        ("Demo staff briefing", 5, "role", "staff", "Staff room"),
    ]
    for title, in_days, audience_type, ref, location in events:
        starts = (now + timedelta(days=in_days)).replace(
            hour=3, minute=30, second=0, microsecond=0)  # 09:00 IST
        _get_or_create(
            db, CalendarEvent, school_id=school.id, title=title,
            defaults={"author_user_id": admin_user.id,
                      "description": "Synthetic demo event.",
                      "category": "event", "starts_at": starts,
                      "ends_at": starts + timedelta(hours=1),
                      "all_day": False, "location": location,
                      "audience_type": audience_type, "audience_ref": ref,
                      "status": "published"})
    return {"attendance_sessions": sessions, "attendance_records": records,
            "notices": len(notices), "calendar_events": len(events)}


def _seed_m4(db: Session, school: School, admin_user: User, teacher: User,
             teacher2: User, year: AcademicYear, subjects: dict,
             sec_vb: Section, sec_viiia: Section,
             students_by_section: dict[str, list[Student]]) -> dict:
    """M4 synthetic data: homework, assessment types, DEMO grade bands,
    published + draft + submitted assessments with marks snapshots.

    Idempotent (get-or-create on natural keys, defaults only on create)
    and never overwrites existing rows. Grade bands / assessment types
    are demo-labelled (is_demo=True): the school grading scheme is
    unconfirmed (PRD section 16). No notifications are backfilled.
    Assessments sit in a seeded "Term 2" so the report-card attendance
    window covers the seeded M3 attendance history.
    """
    now = utcnow()
    today = school_today()
    term2 = _get_or_create(
        db, Term, academic_year_id=year.id, name="Term 2",
        defaults={"school_id": school.id, "starts_on": date(2026, 10, 1),
                  "ends_on": date(2027, 3, 31)})

    types = {}
    for name, code in [("Unit Test (demo)", "UNIT_TEST"),
                       ("Term Examination (demo)", "TERM_EXAM"),
                       ("Class Test (demo)", "CLASS_TEST")]:
        types[code] = _get_or_create(
            db, AssessmentType, school_id=school.id, code=code,
            defaults={"name": name, "is_demo": True,
                      "description": "Demo assessment type - school to "
                                     "confirm its assessment structure."})

    bands = [("A+", 90.0, 100.0), ("A", 80.0, 89.99), ("B", 70.0, 79.99),
             ("C", 60.0, 69.99), ("D", 50.0, 59.99), ("E", 33.0, 49.99),
             ("F", 0.0, 32.99)]
    for order, (label, low, high) in enumerate(bands):
        _get_or_create(
            db, GradeBand, school_id=school.id, grade_label=label,
            defaults={"min_percentage": low, "max_percentage": high,
                      "sort_order": order, "is_demo": True})

    viiia = students_by_section.get(sec_viiia.id, [])
    vb = students_by_section.get(sec_vb.id, [])

    # (title, section, author, due offset days, type, status,
    #  done student indexes, text for index 0 or None)
    homework_specs = [
        ("Algebra worksheet (demo)", sec_viiia, teacher, 2, "offline",
         "published", [1], None),
        ("Geometry problems (demo)", sec_viiia, teacher, -2, "offline",
         "published", [1, 2, 3], None),
        ("Maths reflection (demo)", sec_viiia, teacher, 5, "text",
         "published", [0],
         "Synthetic demo reflection: I practised algebra word problems."),
        ("Draft: Trigonometry intro (demo)", sec_viiia, teacher, 7,
         "offline", "draft", [], None),
        ("Fractions practice (demo)", sec_vb, teacher2, 3, "offline",
         "published", [1], None),
        ("Multiplication tables (demo)", sec_vb, teacher2, -1, "offline",
         "published", [0, 2, 3], None),
    ]
    for (title, section, author, offset, submission_type, status,
         done_indexes, text) in homework_specs:
        homework = _get_or_create(
            db, Homework, school_id=school.id, title=title,
            defaults={"section_id": section.id,
                      "subject_id": subjects["Mathematics"].id,
                      "teacher_user_id": author.id,
                      "description": "Synthetic demo homework. No real "
                                     "school assignment.",
                      "due_date": today + timedelta(days=offset),
                      "submission_type": submission_type,
                      "status": status,
                      "published_at": now - timedelta(days=1)
                      if status == "published" else None})
        roster = students_by_section.get(section.id, [])
        for index in done_indexes:
            if index >= len(roster):
                continue
            done_at = now - timedelta(hours=5)
            _get_or_create(
                db, HomeworkStudentStatus, homework_id=homework.id,
                student_id=roster[index].id,
                defaults={"school_id": school.id, "status": "done",
                          "done_at": done_at,
                          "submission_text": text if index == 0 else None,
                          "submission_version": 1 if text and index == 0
                          else 0,
                          "submitted_at": done_at
                          if text and index == 0 else None})

    # (title, section, subject, type code, max, status, author,
    #  marks per roster index: number | "absent" | None = not entered)
    assessment_specs = [
        ("Unit Test 1 - Mathematics (demo)", sec_viiia, "Mathematics",
         "UNIT_TEST", 25.0, "published", teacher, [21, 18, 15, 23]),
        ("Unit Test 1 - Science (demo)", sec_viiia, "Science",
         "UNIT_TEST", 50.0, "published", admin_user,
         [42, 38, "absent", 44]),
        ("Unit Test 1 - English (demo)", sec_viiia, "English",
         "UNIT_TEST", 50.0, "published", admin_user, [40, 45, 35, 47]),
        ("Unit Test 1 - Mathematics V-B (demo)", sec_vb, "Mathematics",
         "UNIT_TEST", 25.0, "published", teacher2, [20, 22, 17, 19]),
        ("Unit Test 1 - English V-B (demo)", sec_vb, "English",
         "UNIT_TEST", 50.0, "published", admin_user, [38, 44, 36, 41]),
        ("Class Test - Mathematics (demo draft)", sec_viiia,
         "Mathematics", "CLASS_TEST", 10.0, "draft", teacher,
         [8, 7, None, None]),
        ("Unit Test 1 - Computer (demo submitted)", sec_viiia, "Computer",
         "UNIT_TEST", 25.0, "submitted", admin_user, [22, 20, 19, 24]),
    ]
    for (title, section, subject_name, type_code, max_marks, status,
         author, marks) in assessment_specs:
        published = status == "published"
        assessment = _get_or_create(
            db, Assessment, school_id=school.id, title=title,
            section_id=section.id,
            defaults={"subject_id": subjects[subject_name].id,
                      "term_id": term2.id,
                      "assessment_type_id": types[type_code].id,
                      "max_marks": max_marks,
                      "assessment_date": today - timedelta(days=7),
                      "status": status,
                      "created_by_user_id": author.id,
                      "submitted_by_user_id": author.id
                      if status in ("submitted", "published") else None,
                      "submitted_at": now - timedelta(days=2)
                      if status in ("submitted", "published") else None,
                      "approved_by_user_id": admin_user.id
                      if published else None,
                      "approved_at": now - timedelta(days=1)
                      if published else None,
                      "published_by_user_id": admin_user.id
                      if published else None,
                      "published_at": now - timedelta(days=1)
                      if published else None,
                      "publication_version": 1 if published else 0})
        roster = students_by_section.get(section.id, [])
        entries = []
        for index, value in enumerate(marks):
            if value is None or index >= len(roster):
                continue
            state = "absent" if value == "absent" else "present"
            entry = _get_or_create(
                db, MarkEntry, assessment_id=assessment.id,
                student_id=roster[index].id,
                defaults={"school_id": school.id, "state": state,
                          "marks_obtained": None if state == "absent"
                          else float(value),
                          "entered_by_user_id": author.id})
            entries.append(entry)
        if published:
            publication = _get_or_create(
                db, ResultPublication, assessment_id=assessment.id,
                version=1,
                defaults={"school_id": school.id,
                          "published_by_user_id": admin_user.id,
                          "published_at": now - timedelta(days=1),
                          "is_correction": False})
            for entry in entries:
                _get_or_create(
                    db, PublishedMark, publication_id=publication.id,
                    student_id=entry.student_id,
                    defaults={"school_id": school.id,
                              "assessment_id": assessment.id,
                              "state": entry.state,
                              "marks_obtained": entry.marks_obtained,
                              "max_marks": max_marks})
    return {"homework": len(homework_specs),
            "assessments": len(assessment_specs),
            "assessment_types": len(types), "grade_bands": len(bands)}



def _seed_m5(db: Session, school: School, accounts_user: User,
             year: AcademicYear, grade_v: Grade, grade_viii: Grade,
             students: dict[str, Student],
             students_by_section: dict[str, list[Student]]) -> dict:
    """M5 synthetic finance data: DEMO fee heads/structures (amounts are
    invented for the demo and labelled is_demo - the school fee policy
    is unconfirmed, PRD section 16), invoices for every seeded student
    in Term 2 (mix unpaid/partial/paid/overdue), staff-recorded manual
    payments with sequential receipts, one demo concession.

    Online payment is NOT seeded: there is no gateway. The grade VIII
    demo structure carries a demo-labelled late-fee config so the
    mechanism is visible; grade V has late fee off (the default).
    Idempotent: natural-key get-or-create + payment idempotency keys;
    re-running creates no duplicates and moves no due dates.
    """
    from app.modules.finance import generate_invoice, record_manual_payment

    today = school_today()
    term2 = db.scalar(select(Term).where(
        Term.academic_year_id == year.id, Term.name == "Term 2"))
    heads = {}
    for name, code in [("Tuition Fee (demo)", "TUITION"),
                       ("Transport Fee (demo)", "TRANSPORT"),
                       ("Activity Fee (demo)", "ACTIVITY")]:
        heads[code] = _get_or_create(
            db, FeeHead, school_id=school.id, code=code,
            defaults={"name": name, "is_demo": True,
                      "description": "Demo fee head - school to confirm "
                                     "its fee heads."})
    # (grade, [(code, paise)], late fee enabled, late paise, grace days)
    structure_specs = [
        (grade_viii, [("TUITION", 1_800_000), ("TRANSPORT", 600_000),
                      ("ACTIVITY", 200_000)], True, 50_000, 7),
        (grade_v, [("TUITION", 1_400_000), ("TRANSPORT", 600_000),
                   ("ACTIVITY", 150_000)], False, 0, 0),
    ]
    structures: dict[str, FeeStructure] = {}
    for grade, items, late_enabled, late_paise, grace in structure_specs:
        structure = _get_or_create(
            db, FeeStructure, school_id=school.id, grade_id=grade.id,
            term_id=term2.id, version=1,
            defaults={"academic_year_id": year.id,
                      "name": f"Grade {grade.name} Term 2 fees (demo)",
                      "due_date": today + timedelta(days=14),
                      "late_fee_enabled": late_enabled,
                      "late_fee_amount_paise": late_paise,
                      "late_fee_grace_days": grace, "is_demo": True,
                      "status": "active",
                      "created_by_user_id": accounts_user.id})
        structures[grade.id] = structure
        for order, (code, amount) in enumerate(items):
            _get_or_create(
                db, FeeStructureItem, fee_structure_id=structure.id,
                fee_head_id=heads[code].id,
                defaults={"school_id": school.id, "amount_paise": amount,
                          "sort_order": order})
    db.flush()
    # One demo concession, created before generation so it snapshots
    # onto the invoice (fixed Rs 2,000 off for student3).
    concession_student = students["student3@demo.msd"]
    _get_or_create(
        db, FeeConcession, school_id=school.id,
        student_id=concession_student.id, term_id=term2.id,
        reason="Demo concession (synthetic) - school policy unconfirmed.",
        defaults={"concession_type": "fixed", "amount_paise": 200_000,
                  "status": "active",
                  "created_by_user_id": accounts_user.id})
    db.flush()
    # Invoices for all seeded students; two VIII-B invoices get past due
    # dates on first creation so overdue states exist in the demo.
    overdue_offsets = {"student5@demo.msd": -10, "student6@demo.msd": -3}
    invoices: dict[str, object] = {}
    for identifier, student in students.items():
        enrollment_section = next(
            (section_id for section_id, roster in
             students_by_section.items() if student in roster), None)
        section_grade = None
        if enrollment_section:
            section = db.get(Section, enrollment_section)
            section_grade = section.grade_id if section else None
        structure = structures.get(section_grade or "")
        if structure is None:
            continue
        invoice, created = generate_invoice(
            db, student=student, structure=structure,
            actor_user_id=accounts_user.id)
        if created and identifier in overdue_offsets:
            invoice.due_date = today + timedelta(
                days=overdue_offsets[identifier])
            db.flush()
        invoices[identifier] = invoice
    # Staff-recorded manual payments (receipts issued sequentially).
    # (student, paise, mode, reference, paid_on offset days)
    payment_specs = [
        ("student@demo.msd", 1_000_000, "cash", "DEMO-CASH-1", 0),
        ("student2@demo.msd", 2_600_000, "bank_transfer", "DEMO-NEFT-1", -2),
        ("student9@demo.msd", 500_000, "upi_office", "DEMO-UPI-1", -1),
        ("student10@demo.msd", 2_150_000, "cheque", "DEMO-CHQ-1", -5),
    ]
    for identifier, amount, mode, reference, offset in payment_specs:
        invoice = invoices.get(identifier)
        if invoice is None:
            continue
        record_manual_payment(
            db, invoice=invoice, amount_paise=amount, mode=mode,
            reference=reference,
            idempotency_key=f"seed-m5-{reference.lower()}",
            actor_user_id=accounts_user.id,
            paid_on=today + timedelta(days=offset))
    return {"fee_heads": len(heads), "fee_structures": len(structures),
            "fee_invoices": len(invoices),
            "fee_payments": len(payment_specs), "fee_concessions": 1}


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

    admin_user = _user(db, school, "admin@demo.msd", "Demo Admin",
                       ["school_admin"])
    _user(db, school, "principal@demo.msd", "Demo Principal", ["principal"])
    accounts_user = _user(db, school, "accounts@demo.msd",
                          "Demo Accounts", ["accounts"])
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
    students_by_section: dict[str, list[Student]] = {}
    for identifier, name, admission_no, section in roster:
        user = _user(db, school, identifier, name, ["student"])
        student = _get_or_create(db, Student, user_id=user.id,
                                 defaults={"school_id": school.id,
                                           "admission_no": admission_no})
        students[identifier] = student
        students_by_section.setdefault(section.id, []).append(student)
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
    m3 = _seed_m3(db, school, admin_user, teacher, teacher2,
                  grade_v, grade_viii, sec_vb, sec_viiia, sec_viiib,
                  students_by_section)
    m4 = _seed_m4(db, school, admin_user, teacher, teacher2, year,
                  subjects, sec_vb, sec_viiia, students_by_section)
    m5 = _seed_m5(db, school, accounts_user, year, grade_v, grade_viii,
                  students, students_by_section)
    db.commit()
    return {"school": school.name, "students": len(students), **m3, **m4,
            **m5}


def main() -> None:
    # Synthetic demo accounts must never land in a production database,
    # even via this CLI (config validation covers the app startup path).
    from app.core.config import settings

    if settings.is_production:
        raise SystemExit(
            "Refusing to seed demo data with MSD_ENV=production.")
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
