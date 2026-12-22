"""Identity: auth (activation/login/refresh/logout/switch-role), /me,
guardian children, teacher classes/roster, child detail.

No self-registration endpoint exists by design; accounts are created by
school_admin via /admin/people and activated with a single-use token.
"""
from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import CurrentUser, get_current_user, require_roles
from app.core.errors import (ApiError, forbidden, not_found, rate_limited,
                             unauthorized)
from app.core.security import (activation_rate_limiter, as_aware,
                               create_access_token, hash_password, hash_token,
                               login_rate_limiter, new_opaque_token,
                               refresh_rate_limiter, utcnow, verify_password)
from app.models import (ActivationToken, Enrollment, GuardianStudentLink,
                        RefreshSession, Section, StaffAssignment, Student,
                        Subject, User)
from app.modules.audit import record_audit, record_audit_actor
from app.modules.common import (active_enrollment, get_in_school,
                                guardian_profile_for_user, section_grade_names,
                                student_profile_for_user, student_summary,
                                user_summary)
from app.schemas import (ActivateIn, LoginIn, LogoutIn, RefreshIn,
                         SwitchRoleIn)

router = APIRouter(tags=["identity"])


def _issue_tokens(db: Session, user: User, active_role: str,
                  family_id: str | None = None) -> dict:
    access_token, expires_in = create_access_token(
        user.id, user.school_id, user.roles, active_role)
    refresh_token = new_opaque_token()
    db.add(RefreshSession(
        school_id=user.school_id, user_id=user.id,
        family_id=family_id or str(uuid.uuid4()),
        token_hash=hash_token(refresh_token), active_role=active_role,
        expires_at=utcnow() + timedelta(days=settings.refresh_token_days)))
    db.commit()
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": user_summary(user, active_role),
    }


def _revoke_all_sessions(db: Session, user_id: str) -> None:
    now = utcnow()
    for session in db.scalars(select(RefreshSession).where(
            RefreshSession.user_id == user_id,
            RefreshSession.revoked_at.is_(None))).all():
        session.revoked_at = now


@router.post("/auth/login")
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    if login_rate_limiter.is_limited(payload.identifier, ip):
        raise rate_limited(
            "Too many failed login attempts. Try again later.",
            login_rate_limiter.retry_after(payload.identifier, ip))
    # Identifier is unique per school; check every candidate generically so
    # the response never reveals whether the identifier exists.
    candidates = db.scalars(select(User).where(
        func.lower(User.identifier) == payload.identifier.strip().lower())).all()
    user = None
    for candidate in candidates:
        if candidate.status == "active" and verify_password(
                payload.password, candidate.password_hash):
            user = candidate
            break
    if user is None:
        if not candidates:
            verify_password(payload.password, None)  # timing parity
        login_rate_limiter.record_failure(payload.identifier, ip)
        if candidates:
            # Audit failures against real accounts (never the password).
            # Unknown identifiers have no school to attach the event to.
            record_audit_actor(
                db, school_id=candidates[0].school_id,
                actor_user_id=candidates[0].id,
                actor_label=candidates[0].identifier,
                action="auth.login_failed", target_type="user",
                target_id=candidates[0].id, request=request)
            db.commit()
        raise unauthorized("Invalid identifier or password.")
    if not user.roles:
        login_rate_limiter.record_failure(payload.identifier, ip)
        raise unauthorized("Invalid identifier or password.")
    login_rate_limiter.clear(payload.identifier, ip)
    return _issue_tokens(db, user, user.roles[0])


@router.post("/auth/refresh")
def refresh(payload: RefreshIn, request: Request,
            db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    if refresh_rate_limiter.is_limited(ip):
        raise rate_limited(
            "Too many failed refresh attempts. Try again later.",
            refresh_rate_limiter.retry_after(ip))
    session = db.scalar(select(RefreshSession).where(
        RefreshSession.token_hash == hash_token(payload.refresh_token)))
    if session is None:
        refresh_rate_limiter.record_failure(ip)
        raise unauthorized("Invalid refresh token.")
    if session.revoked_at is not None:
        # Reuse of a revoked (rotated/logged-out) token: treat as theft and
        # revoke every session for the user (stronger than family-only).
        refresh_rate_limiter.record_failure(ip)
        _revoke_all_sessions(db, session.user_id)
        owner = db.get(User, session.user_id)
        record_audit_actor(
            db, school_id=session.school_id, actor_user_id=session.user_id,
            actor_label=owner.identifier if owner else "",
            action="auth.refresh_token_reuse", target_type="user",
            target_id=session.user_id,
            metadata={"family_id": session.family_id}, request=request)
        db.commit()
        raise unauthorized("Invalid refresh token.")
    if as_aware(session.expires_at) < utcnow():
        refresh_rate_limiter.record_failure(ip)
        session.revoked_at = utcnow()
        db.commit()
        raise unauthorized("Refresh token expired.")
    user = db.get(User, session.user_id)
    if user is None or user.status != "active" or not user.roles:
        refresh_rate_limiter.record_failure(ip)
        raise unauthorized("Invalid refresh token.")
    active_role = session.active_role if session.active_role in user.roles else user.roles[0]
    session.revoked_at = utcnow()  # rotation: old token dies here
    return _issue_tokens(db, user, active_role, family_id=session.family_id)


@router.post("/auth/logout", status_code=204)
def logout(payload: LogoutIn, db: Session = Depends(get_db)):
    session = db.scalar(select(RefreshSession).where(
        RefreshSession.token_hash == hash_token(payload.refresh_token)))
    if session is not None and session.revoked_at is None:
        session.revoked_at = utcnow()
        db.commit()
    return Response(status_code=204)


@router.post("/auth/activate")
def activate(payload: ActivateIn, request: Request,
             db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    if activation_rate_limiter.is_limited(ip):
        raise rate_limited(
            "Too many failed activation attempts. Try again later.",
            activation_rate_limiter.retry_after(ip))
    token = db.scalar(select(ActivationToken).where(
        ActivationToken.token_hash == hash_token(payload.token)))
    if token is None or token.used_at is not None:
        activation_rate_limiter.record_failure(ip)
        raise ApiError(400, "invalid_activation_token",
                       "Activation token is invalid or already used.")
    if as_aware(token.expires_at) < utcnow():
        activation_rate_limiter.record_failure(ip)
        raise ApiError(400, "expired_activation_token",
                       "Activation token has expired.")
    user = db.get(User, token.user_id)
    if user is None or user.status == "disabled":
        activation_rate_limiter.record_failure(ip)
        raise ApiError(400, "invalid_activation_token",
                       "Activation token is invalid or already used.")
    now = utcnow()
    user.password_hash = hash_password(payload.password)
    user.status = "active"
    token.used_at = now
    for other in db.scalars(select(ActivationToken).where(
            ActivationToken.user_id == user.id,
            ActivationToken.used_at.is_(None))).all():
        other.used_at = now
    _revoke_all_sessions(db, user.id)
    record_audit_actor(
        db, school_id=user.school_id, actor_user_id=user.id,
        actor_label=user.identifier, action="user.activate",
        target_type="user", target_id=user.id, request=request)
    db.commit()
    return {"user": user_summary(user)}


@router.post("/auth/switch-role")
def switch_role(payload: SwitchRoleIn, request: Request,
                current: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    if payload.role not in current.roles:
        raise forbidden("That role is not granted to this account.")
    record_audit(db, current, "auth.switch_role", "user", current.id,
                 {"from_role": current.active_role, "to_role": payload.role},
                 request)
    db.commit()
    access_token, expires_in = create_access_token(
        current.id, current.school_id, current.roles, payload.role)
    return {"access_token": access_token, "token_type": "bearer",
            "expires_in": expires_in, "active_role": payload.role,
            "roles": current.roles}


@router.get("/me")
def me(current: CurrentUser = Depends(get_current_user),
       db: Session = Depends(get_db)):
    summary = user_summary(current.user, current.active_role)
    student = student_profile_for_user(db, current.id)
    guardian = guardian_profile_for_user(db, current.id)
    summary["profile"] = {
        "student_id": student.id if student else None,
        "admission_no": student.admission_no if student else None,
        "guardian_id": guardian.id if guardian else None,
    }
    return summary


@router.get("/me/roles")
def my_roles(current: CurrentUser = Depends(get_current_user)):
    return {"roles": current.roles, "active_role": current.active_role}


@router.get("/me/children")
def my_children(current: CurrentUser = Depends(require_roles("guardian")),
                db: Session = Depends(get_db)):
    guardian = guardian_profile_for_user(db, current.id)
    if guardian is None:
        return {"children": []}
    links = db.scalars(select(GuardianStudentLink).where(
        GuardianStudentLink.guardian_id == guardian.id,
        GuardianStudentLink.status == "active")).all()
    children = []
    for link in links:
        student = db.get(Student, link.student_id)
        if student is None or student.school_id != current.school_id:
            continue
        summary = student_summary(db, student)
        children.append({
            "student_id": student.id,
            "display_name": summary["display_name"],
            "admission_no": summary["admission_no"],
            "section": summary["section"],
            "grade": summary["grade"],
            "relationship": link.relationship,
            "can_pay": link.can_pay,
            "can_pickup": link.can_pickup,
        })
    return {"children": children}


@router.get("/me/assignments")
def my_assignments(current: CurrentUser = Depends(require_roles("teacher")),
                   db: Session = Depends(get_db)):
    rows = db.scalars(select(StaffAssignment).where(
        StaffAssignment.teacher_user_id == current.id,
        StaffAssignment.status == "active")).all()
    assignments = []
    for row in rows:
        section_name, grade_name = section_grade_names(db, row.section_id)
        subject = db.get(Subject, row.subject_id)
        assignments.append({
            "id": row.id,
            "section_id": row.section_id,
            "section": section_name,
            "grade": grade_name,
            "subject": subject.name if subject else None,
            "subject_id": row.subject_id,
            "is_class_teacher": row.is_class_teacher,
        })
    return {"assignments": assignments}


@router.get("/children/{student_id}")
def child_detail(student_id: str,
                 current: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    if current.active_role == "accounts":
        raise forbidden()
    student = db.get(Student, student_id)
    if student is None or student.school_id != current.school_id:
        raise not_found()
    relationship = None
    if current.active_role in ("school_admin", "principal"):
        pass
    elif current.active_role == "guardian":
        guardian = guardian_profile_for_user(db, current.id)
        link = db.scalar(select(GuardianStudentLink).where(
            GuardianStudentLink.guardian_id == (guardian.id if guardian else ""),
            GuardianStudentLink.student_id == student.id,
            GuardianStudentLink.status == "active")) if guardian else None
        if link is None:
            raise not_found()
        relationship = link.relationship
    elif current.active_role == "student":
        if student.user_id != current.id:
            raise not_found()
    elif current.active_role == "teacher":
        enrollment = active_enrollment(db, student.id)
        assigned = enrollment and db.scalar(select(StaffAssignment).where(
            StaffAssignment.teacher_user_id == current.id,
            StaffAssignment.section_id == enrollment.section_id,
            StaffAssignment.status == "active"))
        if not assigned:
            raise not_found()
    else:
        raise forbidden()
    detail = student_summary(db, student)
    if relationship:
        detail["relationship"] = relationship
    return detail


@router.get("/teacher/classes")
def teacher_classes(current: CurrentUser = Depends(require_roles("teacher")),
                    db: Session = Depends(get_db)):
    rows = db.scalars(select(StaffAssignment).where(
        StaffAssignment.teacher_user_id == current.id,
        StaffAssignment.status == "active")).all()
    by_section: dict[str, dict] = {}
    for row in rows:
        section_name, grade_name = section_grade_names(db, row.section_id)
        subject = db.get(Subject, row.subject_id)
        entry = by_section.setdefault(row.section_id, {
            "section_id": row.section_id, "section": section_name,
            "grade": grade_name, "subjects": [],
            "is_class_teacher": False, "student_count": 0})
        if subject and subject.name not in entry["subjects"]:
            entry["subjects"].append(subject.name)
        entry["is_class_teacher"] = entry["is_class_teacher"] or row.is_class_teacher
    for section_id, entry in by_section.items():
        entry["student_count"] = db.scalar(select(func.count()).select_from(Enrollment).where(
            Enrollment.section_id == section_id, Enrollment.status == "active")) or 0
    return {"classes": list(by_section.values())}


@router.get("/classes/{section_id}/roster")
def class_roster(section_id: str,
                 current: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    section = get_in_school(db, Section, section_id, current.school_id)
    if current.active_role in ("school_admin", "principal"):
        pass
    elif current.active_role == "teacher":
        assigned = db.scalar(select(StaffAssignment).where(
            StaffAssignment.teacher_user_id == current.id,
            StaffAssignment.section_id == section.id,
            StaffAssignment.status == "active"))
        if not assigned:
            raise not_found()
    else:
        raise forbidden()
    enrollments = db.scalars(select(Enrollment).where(
        Enrollment.section_id == section.id,
        Enrollment.status == "active")).all()
    students = []
    for enrollment in enrollments:
        student = db.get(Student, enrollment.student_id)
        if student is not None:
            students.append(student_summary(db, student))
    students.sort(key=lambda s: s["display_name"])
    section_name, grade_name = section_grade_names(db, section.id)
    return {"section_id": section.id, "section": section_name,
            "grade": grade_name, "students": students}
