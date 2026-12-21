"""Academics CRUD + teacher assignments.

Reads: school_admin + principal. Writes: school_admin only (principal
read-only, accounts denied entirely here per contract).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import (CurrentUser, require_admin_read,
                           require_admin_write)
from app.core.errors import conflict
from app.models import (AcademicYear, Grade, RoleGrant, Section,
                        StaffAssignment, Subject, Term, User)
from app.modules.admin import _grant_roles
from app.modules.audit import record_audit
from app.modules.common import get_in_school, section_grade_names
from app.schemas import (AcademicYearIn, AcademicYearPatchIn, GradeIn,
                         GradePatchIn, SectionIn, SectionPatchIn, SubjectIn,
                         SubjectPatchIn, TeacherAssignmentIn, TermIn,
                         TermPatchIn)

router = APIRouter(tags=["academics"])


def _year_out(y: AcademicYear) -> dict:
    return {"id": y.id, "name": y.name,
            "starts_on": y.starts_on.isoformat() if y.starts_on else None,
            "ends_on": y.ends_on.isoformat() if y.ends_on else None,
            "is_current": y.is_current, "status": y.status}


def _term_out(t: Term) -> dict:
    return {"id": t.id, "academic_year_id": t.academic_year_id, "name": t.name,
            "starts_on": t.starts_on.isoformat() if t.starts_on else None,
            "ends_on": t.ends_on.isoformat() if t.ends_on else None,
            "status": t.status}


def _grade_out(g: Grade) -> dict:
    return {"id": g.id, "name": g.name, "sort_order": g.sort_order,
            "status": g.status}


def _section_out(db: Session, s: Section) -> dict:
    grade = db.get(Grade, s.grade_id)
    return {"id": s.id, "grade_id": s.grade_id,
            "grade": grade.name if grade else None, "name": s.name,
            "capacity": s.capacity, "status": s.status}


def _subject_out(s: Subject) -> dict:
    return {"id": s.id, "name": s.name, "code": s.code, "status": s.status}


def _check_unique(db: Session, model, school_id: str, field: str, value,
                  exclude_id: str | None = None, label: str = "value"):
    query = select(model).where(model.school_id == school_id,
                                getattr(model, field) == value)
    if exclude_id:
        query = query.where(model.id != exclude_id)
    if db.scalar(query):
        raise conflict(f"A record with this {label} already exists.")


# ---------------------------------------------------------- academic years
@router.get("/admin/academic-years")
def list_years(current: CurrentUser = Depends(require_admin_read),
               db: Session = Depends(get_db)):
    rows = db.scalars(select(AcademicYear).where(
        AcademicYear.school_id == current.school_id)
        .order_by(AcademicYear.starts_on)).all()
    return {"items": [_year_out(r) for r in rows]}


@router.post("/admin/academic-years", status_code=201)
def create_year(payload: AcademicYearIn, request: Request,
                current: CurrentUser = Depends(require_admin_write),
                db: Session = Depends(get_db)):
    _check_unique(db, AcademicYear, current.school_id, "name", payload.name,
                  label="name")
    if payload.is_current:
        for other in db.scalars(select(AcademicYear).where(
                AcademicYear.school_id == current.school_id)).all():
            other.is_current = False
    year = AcademicYear(school_id=current.school_id, **payload.model_dump())
    db.add(year)
    db.flush()
    record_audit(db, current, "academic_year.create", "academic_year", year.id,
                 {"name": year.name}, request)
    db.commit()
    return _year_out(year)


@router.patch("/admin/academic-years/{year_id}")
def patch_year(year_id: str, payload: AcademicYearPatchIn, request: Request,
               current: CurrentUser = Depends(require_admin_write),
               db: Session = Depends(get_db)):
    year = get_in_school(db, AcademicYear, year_id, current.school_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("name") and data["name"] != year.name:
        _check_unique(db, AcademicYear, current.school_id, "name", data["name"],
                      exclude_id=year.id, label="name")
    if data.get("is_current"):
        for other in db.scalars(select(AcademicYear).where(
                AcademicYear.school_id == current.school_id,
                AcademicYear.id != year.id)).all():
            other.is_current = False
    for key, value in data.items():
        setattr(year, key, value)
    record_audit(db, current, "academic_year.update", "academic_year", year.id,
                 {}, request)
    db.commit()
    return _year_out(year)


# ------------------------------------------------------------------- terms
@router.get("/admin/terms")
def list_terms(current: CurrentUser = Depends(require_admin_read),
               db: Session = Depends(get_db)):
    rows = db.scalars(select(Term).where(
        Term.school_id == current.school_id)).all()
    return {"items": [_term_out(r) for r in rows]}


@router.post("/admin/terms", status_code=201)
def create_term(payload: TermIn, request: Request,
                current: CurrentUser = Depends(require_admin_write),
                db: Session = Depends(get_db)):
    get_in_school(db, AcademicYear, payload.academic_year_id, current.school_id)
    if db.scalar(select(Term).where(
            Term.academic_year_id == payload.academic_year_id,
            Term.name == payload.name)):
        raise conflict("A term with this name already exists for the year.")
    term = Term(school_id=current.school_id, **payload.model_dump())
    db.add(term)
    db.flush()
    record_audit(db, current, "term.create", "term", term.id,
                 {"name": term.name}, request)
    db.commit()
    return _term_out(term)


@router.patch("/admin/terms/{term_id}")
def patch_term(term_id: str, payload: TermPatchIn, request: Request,
               current: CurrentUser = Depends(require_admin_write),
               db: Session = Depends(get_db)):
    term = get_in_school(db, Term, term_id, current.school_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("academic_year_id"):
        get_in_school(db, AcademicYear, data["academic_year_id"], current.school_id)
    for key, value in data.items():
        setattr(term, key, value)
    record_audit(db, current, "term.update", "term", term.id, {}, request)
    db.commit()
    return _term_out(term)


# ------------------------------------------------------------------ grades
@router.get("/admin/grades")
def list_grades(current: CurrentUser = Depends(require_admin_read),
                db: Session = Depends(get_db)):
    rows = db.scalars(select(Grade).where(
        Grade.school_id == current.school_id)
        .order_by(Grade.sort_order, Grade.name)).all()
    return {"items": [_grade_out(r) for r in rows]}


@router.post("/admin/grades", status_code=201)
def create_grade(payload: GradeIn, request: Request,
                 current: CurrentUser = Depends(require_admin_write),
                 db: Session = Depends(get_db)):
    _check_unique(db, Grade, current.school_id, "name", payload.name, label="name")
    grade = Grade(school_id=current.school_id, **payload.model_dump())
    db.add(grade)
    db.flush()
    record_audit(db, current, "grade.create", "grade", grade.id,
                 {"name": grade.name}, request)
    db.commit()
    return _grade_out(grade)


@router.patch("/admin/grades/{grade_id}")
def patch_grade(grade_id: str, payload: GradePatchIn, request: Request,
                current: CurrentUser = Depends(require_admin_write),
                db: Session = Depends(get_db)):
    grade = get_in_school(db, Grade, grade_id, current.school_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("name") and data["name"] != grade.name:
        _check_unique(db, Grade, current.school_id, "name", data["name"],
                      exclude_id=grade.id, label="name")
    for key, value in data.items():
        setattr(grade, key, value)
    record_audit(db, current, "grade.update", "grade", grade.id, {}, request)
    db.commit()
    return _grade_out(grade)


# ---------------------------------------------------------------- sections
@router.get("/admin/sections")
def list_sections(current: CurrentUser = Depends(require_admin_read),
                  db: Session = Depends(get_db)):
    rows = db.scalars(select(Section).where(
        Section.school_id == current.school_id)).all()
    items = [_section_out(db, r) for r in rows]
    items.sort(key=lambda s: (s["grade"] or "", s["name"]))
    return {"items": items}


@router.post("/admin/sections", status_code=201)
def create_section(payload: SectionIn, request: Request,
                   current: CurrentUser = Depends(require_admin_write),
                   db: Session = Depends(get_db)):
    get_in_school(db, Grade, payload.grade_id, current.school_id)
    if db.scalar(select(Section).where(Section.grade_id == payload.grade_id,
                                       Section.name == payload.name)):
        raise conflict("A section with this name already exists in the grade.")
    section = Section(school_id=current.school_id, **payload.model_dump())
    db.add(section)
    db.flush()
    record_audit(db, current, "section.create", "section", section.id,
                 {"name": section.name}, request)
    db.commit()
    return _section_out(db, section)


@router.patch("/admin/sections/{section_id}")
def patch_section(section_id: str, payload: SectionPatchIn, request: Request,
                  current: CurrentUser = Depends(require_admin_write),
                  db: Session = Depends(get_db)):
    section = get_in_school(db, Section, section_id, current.school_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("grade_id"):
        get_in_school(db, Grade, data["grade_id"], current.school_id)
    grade_id = data.get("grade_id", section.grade_id)
    name = data.get("name", section.name)
    if db.scalar(select(Section).where(Section.grade_id == grade_id,
                                       Section.name == name,
                                       Section.id != section.id)):
        raise conflict("A section with this name already exists in the grade.")
    for key, value in data.items():
        setattr(section, key, value)
    record_audit(db, current, "section.update", "section", section.id, {}, request)
    db.commit()
    return _section_out(db, section)


# ---------------------------------------------------------------- subjects
@router.get("/admin/subjects")
def list_subjects(current: CurrentUser = Depends(require_admin_read),
                  db: Session = Depends(get_db)):
    rows = db.scalars(select(Subject).where(
        Subject.school_id == current.school_id).order_by(Subject.name)).all()
    return {"items": [_subject_out(r) for r in rows]}


@router.post("/admin/subjects", status_code=201)
def create_subject(payload: SubjectIn, request: Request,
                   current: CurrentUser = Depends(require_admin_write),
                   db: Session = Depends(get_db)):
    _check_unique(db, Subject, current.school_id, "name", payload.name, label="name")
    _check_unique(db, Subject, current.school_id, "code", payload.code, label="code")
    subject = Subject(school_id=current.school_id, **payload.model_dump())
    db.add(subject)
    db.flush()
    record_audit(db, current, "subject.create", "subject", subject.id,
                 {"name": subject.name}, request)
    db.commit()
    return _subject_out(subject)


@router.patch("/admin/subjects/{subject_id}")
def patch_subject(subject_id: str, payload: SubjectPatchIn, request: Request,
                  current: CurrentUser = Depends(require_admin_write),
                  db: Session = Depends(get_db)):
    subject = get_in_school(db, Subject, subject_id, current.school_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("name") and data["name"] != subject.name:
        _check_unique(db, Subject, current.school_id, "name", data["name"],
                      exclude_id=subject.id, label="name")
    if data.get("code") and data["code"] != subject.code:
        _check_unique(db, Subject, current.school_id, "code", data["code"],
                      exclude_id=subject.id, label="code")
    for key, value in data.items():
        setattr(subject, key, value)
    record_audit(db, current, "subject.update", "subject", subject.id, {}, request)
    db.commit()
    return _subject_out(subject)


# ------------------------------------------------------- teacher assignments
def _assignment_out(db: Session, row: StaffAssignment) -> dict:
    section_name, grade_name = section_grade_names(db, row.section_id)
    subject = db.get(Subject, row.subject_id)
    teacher = db.get(User, row.teacher_user_id)
    return {
        "id": row.id, "teacher_user_id": row.teacher_user_id,
        "teacher": teacher.display_name if teacher else None,
        "section_id": row.section_id, "section": section_name,
        "grade": grade_name, "subject_id": row.subject_id,
        "subject": subject.name if subject else None,
        "is_class_teacher": row.is_class_teacher, "status": row.status,
    }


@router.get("/admin/teacher-assignments")
def list_assignments(current: CurrentUser = Depends(require_admin_read),
                     db: Session = Depends(get_db)):
    rows = db.scalars(select(StaffAssignment).where(
        StaffAssignment.school_id == current.school_id,
        StaffAssignment.status == "active")).all()
    return {"items": [_assignment_out(db, r) for r in rows]}


@router.post("/admin/teacher-assignments", status_code=201)
def create_assignment(payload: TeacherAssignmentIn, request: Request,
                      current: CurrentUser = Depends(require_admin_write),
                      db: Session = Depends(get_db)):
    teacher = get_in_school(db, User, payload.teacher_user_id, current.school_id)
    get_in_school(db, Section, payload.section_id, current.school_id)
    get_in_school(db, Subject, payload.subject_id, current.school_id)
    existing = db.scalar(select(StaffAssignment).where(
        StaffAssignment.teacher_user_id == payload.teacher_user_id,
        StaffAssignment.section_id == payload.section_id,
        StaffAssignment.subject_id == payload.subject_id))
    if existing is not None and existing.status == "active":
        raise conflict("This teacher assignment already exists.")
    _grant_roles(db, teacher, ["teacher"])  # assigning implies teacher role
    if existing is not None:
        existing.status = "active"
        existing.is_class_teacher = payload.is_class_teacher
        row = existing
    else:
        row = StaffAssignment(school_id=current.school_id, **payload.model_dump())
        db.add(row)
    db.flush()
    record_audit(db, current, "teacher_assignment.create", "teacher_assignment",
                 row.id, {"teacher_user_id": payload.teacher_user_id}, request)
    db.commit()
    return _assignment_out(db, row)


@router.delete("/admin/teacher-assignments/{assignment_id}", status_code=204)
def delete_assignment(assignment_id: str, request: Request,
                      current: CurrentUser = Depends(require_admin_write),
                      db: Session = Depends(get_db)):
    row = get_in_school(db, StaffAssignment, assignment_id, current.school_id)
    row.status = "inactive"
    record_audit(db, current, "teacher_assignment.delete", "teacher_assignment",
                 row.id, {}, request)
    db.commit()
    return Response(status_code=204)
