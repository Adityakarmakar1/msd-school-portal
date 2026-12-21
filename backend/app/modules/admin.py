"""Admin core: dashboard, people, guardian links, CSV import.

Role rules (contract): school_admin full; principal read-only + audit;
accounts read dashboard/students only — every write, audit, guardian and
staff list is 403 for accounts, and every write is 403 for principal.
"""
from __future__ import annotations

import csv
import io
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import (CurrentUser, require_admin_read,
                           require_admin_write, require_dashboard_read,
                           require_students_read)
from app.core.errors import ApiError, conflict, not_found
from app.core.security import hash_token, new_opaque_token, utcnow
from app.models import (ROLES, STAFF_ROLES, ActivationToken, Enrollment,
                        Grade, Guardian, GuardianStudentLink, RefreshSession,
                        RoleGrant, Section, StaffAssignment, Student, Subject,
                        TimetableVersion, User)
from app.modules.audit import record_audit
from app.modules.common import (active_enrollment, current_academic_year,
                                get_in_school, student_summary, user_summary)
from app.schemas import (GuardianLinkIn, GuardianLinkPatchIn, ImportIn,
                         PersonIn, StudentCreateIn, StudentPatchIn)

router = APIRouter(tags=["admin"])


# ---------------------------------------------------------------- helpers
def _issue_activation(db: Session, user: User) -> tuple[str, str]:
    now = utcnow()
    for old in db.scalars(select(ActivationToken).where(
            ActivationToken.user_id == user.id,
            ActivationToken.used_at.is_(None))).all():
        old.used_at = now  # re-issue invalidates prior tokens
    token = new_opaque_token()
    expires_at = now + timedelta(hours=settings.activation_token_hours)
    db.add(ActivationToken(school_id=user.school_id, user_id=user.id,
                           token_hash=hash_token(token), expires_at=expires_at))
    return token, expires_at.isoformat()


def _grant_roles(db: Session, user: User, roles: list[str]) -> None:
    existing = set(user.roles)
    for role in roles:
        if role not in existing:
            db.add(RoleGrant(school_id=user.school_id, user_id=user.id, role=role))
            existing.add(role)


def _create_person(db: Session, current: CurrentUser, payload: PersonIn,
                   request: Request) -> dict:
    identifier = payload.identifier.strip()
    duplicate = db.scalar(select(User).where(
        User.school_id == current.school_id,
        func.lower(User.identifier) == identifier.lower()))
    if duplicate:
        raise conflict("A user with this identifier already exists.")
    roles = list(payload.roles or [])
    invalid = [r for r in roles if r not in ROLES]
    if invalid:
        raise ApiError(422, "validation_error", "Unknown role(s).",
                       {"roles": [f"unknown role: {r}" for r in invalid]})
    if payload.kind == "staff":
        if not roles:
            roles = ["teacher"]
        bad = [r for r in roles if r not in STAFF_ROLES]
        if bad:
            raise ApiError(422, "validation_error",
                           "Staff accounts need staff roles.",
                           {"roles": [f"not a staff role: {r}" for r in bad]})
    else:
        roles = [payload.kind] + [r for r in roles if r != payload.kind]

    section = None
    if payload.section_id:
        section = get_in_school(db, Section, payload.section_id, current.school_id)

    admission_no = (payload.admission_no or "").strip() or None
    if payload.kind == "student":
        if admission_no is None:
            admission_no = f"TMP-{uuid.uuid4().hex[:8].upper()}"
        clash = db.scalar(select(Student).where(
            Student.school_id == current.school_id,
            Student.admission_no == admission_no))
        if clash:
            raise conflict("A student with this admission number already exists.")

    user = User(school_id=current.school_id, identifier=identifier,
                display_name=payload.display_name.strip(),
                email=payload.email, phone=payload.phone,
                status="pending_activation")
    db.add(user)
    db.flush()
    _grant_roles(db, user, roles)

    person: dict = {"kind": payload.kind}
    if payload.kind == "student":
        student = Student(school_id=current.school_id, user_id=user.id,
                          admission_no=admission_no)
        db.add(student)
        db.flush()
        if section is not None:
            year = current_academic_year(db, current.school_id)
            db.add(Enrollment(school_id=current.school_id, student_id=student.id,
                              section_id=section.id,
                              academic_year_id=year.id if year else None))
        db.flush()
        person.update(student_summary(db, student))
    elif payload.kind == "guardian":
        guardian = Guardian(school_id=current.school_id, user_id=user.id)
        db.add(guardian)
        db.flush()
        person.update({"id": guardian.id, "guardian_id": guardian.id,
                       "children_count": 0})
    else:
        person.update({"id": user.id})
    person.update({
        "user_id": user.id, "display_name": user.display_name,
        "identifier": user.identifier, "email": user.email, "phone": user.phone,
        "roles": roles, "account_status": user.status, "status": user.status,
    })
    if payload.kind == "student":
        person["status"] = "active"  # student record status; account pending
    token, expires_at = _issue_activation(db, user)
    record_audit(db, current, "people.create", payload.kind, person["id"],
                 {"identifier": identifier, "roles": roles}, request)
    db.commit()
    return {"person": person, "activation_token": token,
            "activation_expires_at": expires_at}


# -------------------------------------------------------------- dashboard
@router.get("/admin/dashboard")
def dashboard(current: CurrentUser = Depends(require_dashboard_read),
              db: Session = Depends(get_db)):
    school = current.school_id

    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(
            model.school_id == school, *where)) or 0

    staff_ids = db.scalars(select(RoleGrant.user_id).where(
        RoleGrant.school_id == school,
        RoleGrant.role.in_(STAFF_ROLES)).distinct()).all()
    published = db.scalar(select(TimetableVersion).where(
        TimetableVersion.school_id == school,
        TimetableVersion.status == "published")
        .order_by(TimetableVersion.number.desc()))
    draft = db.scalar(select(TimetableVersion).where(
        TimetableVersion.school_id == school,
        TimetableVersion.status == "draft")
        .order_by(TimetableVersion.number.desc()))
    version = published or draft
    return {
        "students": count(Student),
        "guardians": count(Guardian),
        "staff": len(staff_ids),
        "sections": count(Section),
        "subjects": count(Subject),
        "pending_invites": count(User, User.status == "pending_activation"),
        "timetable": {
            "status": version.status if version else "none",
            "version": version.number if version else 0,
        },
    }


# ------------------------------------------------------------------ lists
@router.get("/admin/students")
def list_students(search: str = "", section_id: str = "",
                  current: CurrentUser = Depends(require_students_read),
                  db: Session = Depends(get_db)):
    students = db.scalars(select(Student).where(
        Student.school_id == current.school_id)).all()
    out = []
    for student in students:
        summary = student_summary(db, student)
        if section_id and summary["section_id"] != section_id:
            continue
        if search:
            haystack = " ".join(str(summary[k] or "") for k in
                                ("display_name", "identifier", "admission_no")).lower()
            if search.lower() not in haystack:
                continue
        out.append(summary)
    out.sort(key=lambda s: s["display_name"])
    return {"students": out}


@router.post("/admin/students", status_code=201)
def create_student(payload: StudentCreateIn, request: Request,
                   current: CurrentUser = Depends(require_admin_write),
                   db: Session = Depends(get_db)):
    return _create_person(db, current, PersonIn(**{**payload.model_dump(),
                                                   "kind": "student"}), request)


@router.get("/admin/students/{student_id}")
def get_student(student_id: str,
                current: CurrentUser = Depends(require_students_read),
                db: Session = Depends(get_db)):
    student = get_in_school(db, Student, student_id, current.school_id)
    return student_summary(db, student)


@router.patch("/admin/students/{student_id}")
def patch_student(student_id: str, payload: StudentPatchIn, request: Request,
                  current: CurrentUser = Depends(require_admin_write),
                  db: Session = Depends(get_db)):
    student = get_in_school(db, Student, student_id, current.school_id)
    user = db.get(User, student.user_id)
    if payload.admission_no and payload.admission_no != student.admission_no:
        clash = db.scalar(select(Student).where(
            Student.school_id == current.school_id,
            Student.admission_no == payload.admission_no,
            Student.id != student.id))
        if clash:
            raise conflict("A student with this admission number already exists.")
        student.admission_no = payload.admission_no
    if payload.display_name:
        user.display_name = payload.display_name
    if payload.email is not None:
        user.email = payload.email
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.status:
        student.status = payload.status
    if payload.section_id:
        section = get_in_school(db, Section, payload.section_id, current.school_id)
        enrollment = active_enrollment(db, student.id)
        if enrollment is None:
            year = current_academic_year(db, current.school_id)
            db.add(Enrollment(school_id=current.school_id, student_id=student.id,
                              section_id=section.id,
                              academic_year_id=year.id if year else None))
        elif enrollment.section_id != section.id:
            enrollment.status = "transferred"
            year = current_academic_year(db, current.school_id)
            db.add(Enrollment(school_id=current.school_id, student_id=student.id,
                              section_id=section.id,
                              academic_year_id=year.id if year else None))
    record_audit(db, current, "student.update", "student", student.id, {}, request)
    db.commit()
    return student_summary(db, student)


@router.get("/admin/guardians")
def list_guardians(search: str = "",
                   current: CurrentUser = Depends(require_admin_read),
                   db: Session = Depends(get_db)):
    guardians = db.scalars(select(Guardian).where(
        Guardian.school_id == current.school_id)).all()
    out = []
    for guardian in guardians:
        user = db.get(User, guardian.user_id)
        if user is None:
            continue
        if search and search.lower() not in (
                f"{user.display_name} {user.identifier}".lower()):
            continue
        children = db.scalar(select(func.count()).select_from(GuardianStudentLink)
                             .where(GuardianStudentLink.guardian_id == guardian.id,
                                    GuardianStudentLink.status == "active")) or 0
        out.append({
            "id": guardian.id, "guardian_id": guardian.id, "user_id": user.id,
            "display_name": user.display_name, "identifier": user.identifier,
            "email": user.email, "phone": user.phone,
            "children_count": children, "account_status": user.status,
        })
    out.sort(key=lambda g: g["display_name"])
    return {"guardians": out}


@router.get("/admin/staff")
def list_staff(search: str = "",
               current: CurrentUser = Depends(require_admin_read),
               db: Session = Depends(get_db)):
    staff_ids = db.scalars(select(RoleGrant.user_id).where(
        RoleGrant.school_id == current.school_id,
        RoleGrant.role.in_(STAFF_ROLES)).distinct()).all()
    out = []
    for user_id in staff_ids:
        user = db.get(User, user_id)
        if user is None or user.school_id != current.school_id:
            continue
        if search and search.lower() not in (
                f"{user.display_name} {user.identifier}".lower()):
            continue
        assignments = db.scalar(select(func.count()).select_from(StaffAssignment)
                                .where(StaffAssignment.teacher_user_id == user.id,
                                       StaffAssignment.status == "active")) or 0
        out.append({
            "id": user.id, "user_id": user.id,
            "display_name": user.display_name, "identifier": user.identifier,
            "email": user.email, "phone": user.phone, "roles": user.roles,
            "assignments_count": assignments, "account_status": user.status,
        })
    out.sort(key=lambda s: s["display_name"])
    return {"staff": out}


# ----------------------------------------------------------------- people
@router.post("/admin/people", status_code=201)
def create_person(payload: PersonIn, request: Request,
                  current: CurrentUser = Depends(require_admin_write),
                  db: Session = Depends(get_db)):
    return _create_person(db, current, payload, request)


@router.post("/admin/users/{user_id}/invite")
def reissue_invite(user_id: str, request: Request,
                   current: CurrentUser = Depends(require_admin_write),
                   db: Session = Depends(get_db)):
    user = get_in_school(db, User, user_id, current.school_id)
    token, expires_at = _issue_activation(db, user)
    record_audit(db, current, "user.invite_reissue", "user", user.id, {}, request)
    db.commit()
    return {"activation_token": token, "activation_expires_at": expires_at}


@router.post("/admin/users/{user_id}/revoke-sessions", status_code=204)
def revoke_sessions(user_id: str, request: Request,
                    current: CurrentUser = Depends(require_admin_write),
                    db: Session = Depends(get_db)):
    user = get_in_school(db, User, user_id, current.school_id)
    now = utcnow()
    for session in db.scalars(select(RefreshSession).where(
            RefreshSession.user_id == user.id,
            RefreshSession.revoked_at.is_(None))).all():
        session.revoked_at = now
    record_audit(db, current, "user.revoke_sessions", "user", user.id, {}, request)
    db.commit()
    return Response(status_code=204)


@router.post("/admin/users/{user_id}/disable")
def disable_user(user_id: str, request: Request,
                 current: CurrentUser = Depends(require_admin_write),
                 db: Session = Depends(get_db)):
    user = get_in_school(db, User, user_id, current.school_id)
    user.status = "disabled"
    now = utcnow()
    for session in db.scalars(select(RefreshSession).where(
            RefreshSession.user_id == user.id,
            RefreshSession.revoked_at.is_(None))).all():
        session.revoked_at = now
    record_audit(db, current, "user.disable", "user", user.id, {}, request)
    db.commit()
    return user_summary(user)


@router.post("/admin/users/{user_id}/enable")
def enable_user(user_id: str, request: Request,
                current: CurrentUser = Depends(require_admin_write),
                db: Session = Depends(get_db)):
    user = get_in_school(db, User, user_id, current.school_id)
    user.status = "active" if user.password_hash else "pending_activation"
    record_audit(db, current, "user.enable", "user", user.id, {}, request)
    db.commit()
    return user_summary(user)


# ---------------------------------------------------------- guardian links
def _link_summary(db: Session, link: GuardianStudentLink) -> dict:
    guardian = db.get(Guardian, link.guardian_id)
    student = db.get(Student, link.student_id)
    guardian_user = db.get(User, guardian.user_id) if guardian else None
    student_user = db.get(User, student.user_id) if student else None
    return {
        "id": link.id, "guardian_id": link.guardian_id,
        "student_id": link.student_id,
        "guardian_name": guardian_user.display_name if guardian_user else None,
        "student_name": student_user.display_name if student_user else None,
        "relationship": link.relationship, "can_pay": link.can_pay,
        "can_pickup": link.can_pickup, "status": link.status,
    }


@router.get("/admin/guardian-links")
def list_guardian_links(student_id: str = "", guardian_id: str = "",
                        current: CurrentUser = Depends(require_admin_read),
                        db: Session = Depends(get_db)):
    query = select(GuardianStudentLink).where(
        GuardianStudentLink.school_id == current.school_id)
    if student_id:
        query = query.where(GuardianStudentLink.student_id == student_id)
    if guardian_id:
        query = query.where(GuardianStudentLink.guardian_id == guardian_id)
    links = db.scalars(query).all()
    return {"guardian_links": [_link_summary(db, link) for link in links],
            "items": [_link_summary(db, link) for link in links]}


@router.post("/admin/guardian-links", status_code=201)
def create_guardian_link(payload: GuardianLinkIn, request: Request,
                         current: CurrentUser = Depends(require_admin_write),
                         db: Session = Depends(get_db)):
    guardian = get_in_school(db, Guardian, payload.guardian_id, current.school_id)
    student = get_in_school(db, Student, payload.student_id, current.school_id)
    existing = db.scalar(select(GuardianStudentLink).where(
        GuardianStudentLink.guardian_id == guardian.id,
        GuardianStudentLink.student_id == student.id))
    if existing is not None:
        if existing.status == "active":
            raise conflict("This guardian is already linked to this student.")
        existing.status = "active"
        existing.relationship = payload.relationship
        existing.can_pay = payload.can_pay
        existing.can_pickup = payload.can_pickup
        link = existing
    else:
        link = GuardianStudentLink(
            school_id=current.school_id, guardian_id=guardian.id,
            student_id=student.id, relationship=payload.relationship,
            can_pay=payload.can_pay, can_pickup=payload.can_pickup)
        db.add(link)
    db.flush()
    record_audit(db, current, "guardian_link.create", "guardian_link", link.id,
                 {"guardian_id": guardian.id, "student_id": student.id}, request)
    db.commit()
    return _link_summary(db, link)


@router.patch("/admin/guardian-links/{link_id}")
def patch_guardian_link(link_id: str, payload: GuardianLinkPatchIn,
                        request: Request,
                        current: CurrentUser = Depends(require_admin_write),
                        db: Session = Depends(get_db)):
    link = get_in_school(db, GuardianStudentLink, link_id, current.school_id)
    for field in ("status", "can_pay", "can_pickup", "relationship"):
        value = getattr(payload, field)
        if value is not None:
            setattr(link, field, value)
    record_audit(db, current, "guardian_link.update", "guardian_link", link.id,
                 {"status": link.status}, request)
    db.commit()
    return _link_summary(db, link)


# --------------------------------------------------------------- CSV import
_CSV_REQUIRED = ["admission_no", "display_name", "identifier",
                 "grade_name", "section_name"]


def _validate_import(db: Session, school_id: str, csv_text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    headers = [(h or "").strip() for h in (reader.fieldnames or [])]
    missing = [c for c in _CSV_REQUIRED if c not in headers]
    if missing:
        raise ApiError(422, "validation_error",
                       "CSV is missing required column(s).",
                       {"csv_text": [f"missing column: {c}" for c in missing]})
    existing_admissions = set(db.scalars(select(Student.admission_no).where(
        Student.school_id == school_id)).all())
    existing_identifiers = {i.lower() for i in db.scalars(select(User.identifier)
                            .where(User.school_id == school_id)).all()}
    grades = {g.name.lower(): g for g in db.scalars(select(Grade).where(
        Grade.school_id == school_id)).all()}
    sections = db.scalars(select(Section).where(
        Section.school_id == school_id)).all()
    guardian_by_identifier = {}
    for guardian in db.scalars(select(Guardian).where(
            Guardian.school_id == school_id)).all():
        user = db.get(User, guardian.user_id)
        if user:
            guardian_by_identifier[user.identifier.lower()] = guardian

    rows: list[dict] = []
    seen_admissions: set[str] = set()
    seen_identifiers: set[str] = set()
    for index, raw in enumerate(reader):
        row_number = index + 2  # header is row 1
        data = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
        if not any(data.values()):
            continue
        errors: list[str] = []
        for column in _CSV_REQUIRED:
            if not data.get(column):
                errors.append(f"{column} is required")
        section = None
        if data.get("grade_name") and data.get("section_name"):
            grade = grades.get(data["grade_name"].lower())
            if grade is None:
                errors.append(f"grade not found: {data['grade_name']}")
            else:
                section = next((s for s in sections
                                if s.grade_id == grade.id
                                and s.name.lower() == data["section_name"].lower()),
                               None)
                if section is None:
                    errors.append(
                        f"section not found: {data['grade_name']} {data['section_name']}")
        guardian = None
        if data.get("guardian_identifier"):
            guardian = guardian_by_identifier.get(data["guardian_identifier"].lower())
            if guardian is None:
                errors.append(
                    f"guardian not found: {data['guardian_identifier']}")
        duplicate = False
        admission = data.get("admission_no", "")
        identifier = data.get("identifier", "").lower()
        if admission and (admission in existing_admissions
                          or admission in seen_admissions):
            duplicate = True
            errors.append(f"duplicate admission_no: {admission}")
        if identifier and (identifier in existing_identifiers
                           or identifier in seen_identifiers):
            duplicate = True
            errors.append(f"duplicate identifier: {data.get('identifier')}")
        seen_admissions.add(admission)
        seen_identifiers.add(identifier)
        if errors and not duplicate:
            status = "error"
        elif duplicate and len(errors) == sum(
                1 for e in errors if e.startswith("duplicate")):
            status = "duplicate"
        elif errors:
            status = "error"
        else:
            status = "ok"
        rows.append({
            "row_number": row_number, "status": status, "errors": errors,
            "data": data,
            "_section_id": section.id if section else None,
            "_guardian_id": guardian.id if guardian else None,
        })
    return rows


def _import_response(rows: list[dict], extra: dict | None = None) -> dict:
    summary = {
        "total": len(rows),
        "ok": sum(1 for r in rows if r["status"] == "ok"),
        "duplicates": sum(1 for r in rows if r["status"] == "duplicate"),
        "errors": sum(1 for r in rows if r["status"] == "error"),
    }
    public_rows = [{k: v for k, v in r.items() if not k.startswith("_")}
                   for r in rows]
    return {"summary": summary, "rows": public_rows, **(extra or {})}


@router.post("/admin/imports/students/dry-run")
def import_dry_run(payload: ImportIn,
                   current: CurrentUser = Depends(require_admin_write),
                   db: Session = Depends(get_db)):
    rows = _validate_import(db, current.school_id, payload.csv_text)
    return _import_response(rows)  # no writes at all, including audit


@router.post("/admin/imports/students/commit")
def import_commit(payload: ImportIn, request: Request,
                  current: CurrentUser = Depends(require_admin_write),
                  db: Session = Depends(get_db)):
    rows = _validate_import(db, current.school_id, payload.csv_text)
    created = 0
    year = current_academic_year(db, current.school_id)
    for row in rows:
        if row["status"] != "ok":
            continue
        data = row["data"]
        user = User(school_id=current.school_id, identifier=data["identifier"],
                    display_name=data["display_name"],
                    status="pending_activation")
        db.add(user)
        db.flush()
        _grant_roles(db, user, ["student"])
        student = Student(school_id=current.school_id, user_id=user.id,
                          admission_no=data["admission_no"])
        db.add(student)
        db.flush()
        if row["_section_id"]:
            db.add(Enrollment(school_id=current.school_id, student_id=student.id,
                              section_id=row["_section_id"],
                              academic_year_id=year.id if year else None))
        if row["_guardian_id"]:
            db.add(GuardianStudentLink(
                school_id=current.school_id, guardian_id=row["_guardian_id"],
                student_id=student.id,
                relationship=data.get("relationship") or "guardian"))
        token, _expires = _issue_activation(db, user)
        row["activation_token"] = token
        row["student_id"] = student.id
        created += 1
    record_audit(db, current, "import.students_commit", "import", "",
                 {"created": created, "total": len(rows)}, request)
    db.commit()
    return _import_response(rows, {"created": created,
                                   "skipped": len(rows) - created})
