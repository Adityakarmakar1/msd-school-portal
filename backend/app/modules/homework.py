"""Homework (PRD TCH-05/TCH-06, STU-04, PAR-03) — M4 step 1.

- Teacher creates/publishes only for an assigned section+subject;
  school_admin any; principal read-only; accounts no access (403).
- Lifecycle draft -> published -> archived. Drafts are invisible to
  students/guardians. Publishing notifies enrolled students + actively
  linked guardians in-app (push_disabled, M3 adapter).
- Per-student status pending|done (no row = pending). submission_type
  "offline": student marks done. "text": student submits text in-app
  (versioned, server timestamp; PRD STU-04). File/photo upload is NOT
  implemented (no object storage): output carries a labelled disabled
  attachments placeholder, never a fake upload.
- Overdue/late are computed server-side from due_date vs today in the
  school timezone. Guardians read linked children only and cannot
  submit on a child's behalf (PRD PAR-03).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import CurrentUser, get_current_user
from app.core.errors import ApiError, conflict, forbidden, not_found
from app.core.security import utcnow
from app.models import (Homework, HomeworkStudentStatus, Student,
                        Subject, User)
from app.modules.academic_scope import (notify_section_families, own_student,
                                        staff_section_subject,
                                        student_access,
                                        teacher_assignment_pairs)
from app.modules.audit import record_audit
from app.modules.common import (active_enrollment, section_grade_names,
                                student_profile_for_user)
from app.modules.scope import enrolled_students, iso, linked_children, school_today
from app.schemas import HomeworkIn, HomeworkPatchIn, HomeworkSubmitIn

router = APIRouter(tags=["homework"])


# ----------------------------------------------------------------- helpers
def _status_map(db: Session, homework_id: str) -> dict[str, HomeworkStudentStatus]:
    rows = db.scalars(select(HomeworkStudentStatus).where(
        HomeworkStudentStatus.homework_id == homework_id)).all()
    return {r.student_id: r for r in rows}


def _student_status_out(row: HomeworkStudentStatus | None,
                        homework: Homework,
                        include_text: bool = True) -> dict:
    status = row.status if row else "pending"
    overdue = status == "pending" and homework.due_date < school_today()
    late = bool(row and row.done_at
                and row.done_at.date() > homework.due_date)
    return {
        "status": status,
        "is_overdue": overdue,
        "is_late": late,
        "submission_text": (row.submission_text
                            if row and include_text else None),
        "submission_version": row.submission_version if row else 0,
        "submitted_at": iso(row.submitted_at) if row else None,
        "done_at": iso(row.done_at) if row else None,
    }


def homework_out(db: Session, homework: Homework) -> dict:
    section_name, grade_name = section_grade_names(db, homework.section_id)
    subject = db.get(Subject, homework.subject_id)
    teacher = db.get(User, homework.teacher_user_id)
    return {
        "id": homework.id,
        "section_id": homework.section_id,
        "section": section_name,
        "grade": grade_name,
        "subject_id": homework.subject_id,
        "subject": subject.name if subject else None,
        "teacher_user_id": homework.teacher_user_id,
        "teacher": teacher.display_name if teacher else None,
        "title": homework.title,
        "description": homework.description,
        "due_date": homework.due_date.isoformat(),
        "is_overdue": (homework.status == "published"
                       and homework.due_date < school_today()),
        "submission_type": homework.submission_type,
        "status": homework.status,
        # No object storage yet: labelled placeholder, not a fake upload.
        "attachments": [],
        "attachments_status": "disabled_no_storage",
        "published_at": iso(homework.published_at),
        "created_at": iso(homework.created_at),
        "updated_at": iso(homework.updated_at),
    }


def _completion(db: Session, homework: Homework) -> dict:
    students = enrolled_students(db, homework.section_id)
    statuses = _status_map(db, homework.id)
    done = sum(1 for s in students
               if statuses.get(s.id) and statuses[s.id].status == "done")
    overdue = (len(students) - done
               if homework.status == "published"
               and homework.due_date < school_today() else 0)
    return {"total": len(students), "done": done,
            "pending": len(students) - done, "overdue": overdue}


def _roster_out(db: Session, homework: Homework) -> list[dict]:
    statuses = _status_map(db, homework.id)
    out = []
    for student in enrolled_students(db, homework.section_id):
        user = db.get(User, student.user_id)
        out.append({
            "student_id": student.id,
            "display_name": user.display_name if user else "",
            "admission_no": student.admission_no,
            **_student_status_out(statuses.get(student.id), homework),
        })
    return out


def _get_homework(db: Session, current: CurrentUser,
                  homework_id: str) -> Homework:
    if current.active_role == "accounts":
        raise forbidden("Accounts has no academic access.")
    homework = db.get(Homework, homework_id or "")
    if homework is None or homework.school_id != current.school_id:
        raise not_found()
    return homework


def _can_read(db: Session, current: CurrentUser,
              homework: Homework) -> bool:
    role = current.active_role
    if role in ("school_admin", "principal"):
        return True
    if role == "teacher":
        if homework.teacher_user_id == current.id:
            return True
        return (homework.section_id, homework.subject_id) in \
            teacher_assignment_pairs(db, current.id) \
            and homework.status != "draft"
    if homework.status != "published":
        return False
    if role == "student":
        student = student_profile_for_user(db, current.id)
        enrollment = active_enrollment(db, student.id) if student else None
        return bool(enrollment
                    and enrollment.section_id == homework.section_id)
    if role == "guardian":
        for _link, student in linked_children(db, current.id):
            enrollment = active_enrollment(db, student.id)
            if enrollment and enrollment.section_id == homework.section_id:
                return True
        return False
    return False


def _readable(db: Session, current: CurrentUser,
              homework_id: str) -> Homework:
    homework = _get_homework(db, current, homework_id)
    if not _can_read(db, current, homework):
        raise not_found()
    return homework


def _writable(db: Session, current: CurrentUser,
              homework_id: str) -> Homework:
    """Author teacher (still assigned) or school_admin; principal 403."""
    homework = _get_homework(db, current, homework_id)
    if current.active_role == "principal":
        raise forbidden("Principal access is read-only.")
    if current.active_role == "school_admin":
        return homework
    if current.active_role == "teacher":
        # Re-check assignment: a transferred teacher loses write access.
        staff_section_subject(db, current, homework.section_id,
                              homework.subject_id, write=True)
        if homework.teacher_user_id != current.id:
            raise not_found()
        return homework
    raise forbidden("You cannot modify homework.")


def _decorate(db: Session, current: CurrentUser, homework: Homework,
              student: Student | None = None,
              include_roster: bool = False) -> dict:
    out = homework_out(db, homework)
    if current.active_role in ("teacher", "school_admin", "principal"):
        out["completion"] = _completion(db, homework)
        if include_roster:
            out["students"] = _roster_out(db, homework)
    if student is not None:
        row = db.scalar(select(HomeworkStudentStatus).where(
            HomeworkStudentStatus.homework_id == homework.id,
            HomeworkStudentStatus.student_id == student.id))
        out["student_id"] = student.id
        out["student_status"] = _student_status_out(row, homework)
    elif current.active_role == "guardian":
        statuses = _status_map(db, homework.id)
        children = []
        for _link, child in linked_children(db, current.id):
            enrollment = active_enrollment(db, child.id)
            if enrollment and enrollment.section_id == homework.section_id:
                user = db.get(User, child.user_id)
                children.append({
                    "student_id": child.id,
                    "display_name": user.display_name if user else "",
                    **_student_status_out(statuses.get(child.id), homework),
                })
        out["child_statuses"] = children
    return out


def _publish(db: Session, current: CurrentUser, homework: Homework,
             request: Request) -> int:
    """draft -> published (idempotent). Returns notifications created."""
    if homework.status == "published":
        return 0
    if homework.status == "archived":
        raise conflict("Archived homework cannot be published.")
    homework.status = "published"
    homework.published_at = utcnow()
    created = notify_section_families(
        db, school_id=homework.school_id, section_id=homework.section_id,
        category="homework", title="New homework assigned",
        body="New homework has been published. Open the portal to view it.",
        related_type="homework", related_id=homework.id,
        dedupe_key=f"homework:{homework.id}:published",
        exclude_user_id=current.id)
    record_audit(db, current, "homework.publish", "homework", homework.id,
                 {"section_id": homework.section_id,
                  "subject_id": homework.subject_id,
                  "notifications_created": created}, request)
    return created


def _visible_homework(db: Session, current: CurrentUser) -> list[Homework]:
    rows = db.scalars(select(Homework).where(
        Homework.school_id == current.school_id)
        .order_by(Homework.due_date, Homework.created_at)).all()
    return [h for h in rows if _can_read(db, current, h)]


def _for_student(db: Session, student: Student,
                 include_archived: bool = False) -> list[Homework]:
    enrollment = active_enrollment(db, student.id)
    if enrollment is None:
        return []
    query = select(Homework).where(
        Homework.school_id == student.school_id,
        Homework.section_id == enrollment.section_id)
    if not include_archived:
        query = query.where(Homework.status == "published")
    else:
        query = query.where(Homework.status.in_(("published", "archived")))
    return list(db.scalars(query.order_by(
        Homework.due_date, Homework.created_at)).all())


def _filter_status(items: list[dict], status_filter: str) -> list[dict]:
    if not status_filter:
        return items
    if status_filter == "overdue":
        return [i for i in items
                if i.get("student_status", {}).get("is_overdue")]
    return [i for i in items
            if i.get("student_status", {}).get("status") == status_filter]


# ------------------------------------------------------------------ routes
@router.post("/homework", status_code=201)
def create_homework(payload: HomeworkIn, request: Request,
                    current: CurrentUser = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    staff_section_subject(db, current, payload.section_id,
                          payload.subject_id, write=True)
    homework = Homework(
        school_id=current.school_id, section_id=payload.section_id,
        subject_id=payload.subject_id, teacher_user_id=current.id,
        title=payload.title, description=payload.description,
        due_date=payload.due_date, submission_type=payload.submission_type,
        status="draft")
    db.add(homework)
    db.flush()
    record_audit(db, current, "homework.create", "homework", homework.id,
                 {"section_id": payload.section_id,
                  "subject_id": payload.subject_id,
                  "due_date": payload.due_date.isoformat()}, request)
    if payload.publish:
        _publish(db, current, homework, request)
    db.commit()
    db.refresh(homework)
    return _decorate(db, current, homework, include_roster=True)


@router.get("/homework")
def list_homework(section_id: str = "", subject_id: str = "",
                  status: str = Query("", pattern="^(|draft|published|archived|pending|done|overdue)$"),
                  student_id: str = "",
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    if current.active_role == "accounts":
        raise forbidden("Accounts has no academic access.")
    student = None
    if student_id:
        student = student_access(db, current, student_id)
        rows = _for_student(db, student, include_archived=True)
    elif current.active_role == "student":
        student = own_student(db, current)
        rows = _for_student(db, student)
    else:
        rows = _visible_homework(db, current)
    if section_id:
        rows = [h for h in rows if h.section_id == section_id]
    if subject_id:
        rows = [h for h in rows if h.subject_id == subject_id]
    items = [_decorate(db, current, h, student=student) for h in rows]
    if status in ("draft", "published", "archived"):
        items = [i for i in items if i["status"] == status]
    elif status in ("pending", "done", "overdue"):
        if student is None and current.active_role == "guardian":
            items = [i for i in items if any(
                (c["is_overdue"] if status == "overdue"
                 else c["status"] == status)
                for c in i.get("child_statuses", []))]
        else:
            items = _filter_status(items, status)
    return {"homework": items}


@router.get("/homework/me")
def my_homework(status: str = Query("", pattern="^(|pending|done|overdue)$"),
                current: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    student = own_student(db, current)
    items = [_decorate(db, current, h, student=student)
             for h in _for_student(db, student)]
    return {"student_id": student.id,
            "homework": _filter_status(items, status)}


@router.get("/homework/students/{student_id}")
def student_homework(student_id: str,
                     status: str = Query("", pattern="^(|pending|done|overdue)$"),
                     current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    student = student_access(db, current, student_id)
    items = [_decorate(db, current, h, student=student)
             for h in _for_student(db, student, include_archived=True)]
    user = db.get(User, student.user_id)
    return {"student_id": student.id,
            "display_name": user.display_name if user else "",
            "admission_no": student.admission_no,
            "homework": _filter_status(items, status)}


@router.get("/homework/{homework_id}")
def get_homework(homework_id: str, student_id: str = "",
                 current: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    homework = _readable(db, current, homework_id)
    student = None
    if student_id:
        student = student_access(db, current, student_id)
        enrollment = active_enrollment(db, student.id)
        if enrollment is None or enrollment.section_id != homework.section_id:
            raise not_found()
    elif current.active_role == "student":
        student = own_student(db, current)
    return _decorate(db, current, homework, student=student,
                     include_roster=True)


@router.patch("/homework/{homework_id}")
def patch_homework(homework_id: str, payload: HomeworkPatchIn,
                   request: Request,
                   current: CurrentUser = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    homework = _writable(db, current, homework_id)
    if homework.status == "archived":
        raise conflict("Archived homework cannot be edited.")
    changes = payload.model_dump(exclude_unset=True)
    before = {k: (getattr(homework, k).isoformat()
                  if k == "due_date" else getattr(homework, k))
              for k in changes}
    for key, value in changes.items():
        setattr(homework, key, value)
    record_audit(db, current, "homework.update", "homework", homework.id,
                 {"before": before,
                  "after": {k: (v.isoformat() if k == "due_date" else v)
                            for k, v in changes.items()}}, request)
    db.commit()
    db.refresh(homework)
    return _decorate(db, current, homework, include_roster=True)


@router.delete("/homework/{homework_id}", status_code=204)
def delete_homework(homework_id: str, request: Request,
                    current: CurrentUser = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    homework = _writable(db, current, homework_id)
    if homework.status != "draft":
        raise conflict(
            "Only draft homework can be deleted; archive published work.")
    record_audit(db, current, "homework.delete", "homework", homework.id,
                 {"title": homework.title}, request)
    db.delete(homework)
    db.commit()
    return Response(status_code=204)


@router.post("/homework/{homework_id}/publish")
def publish_homework(homework_id: str, request: Request,
                     current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    homework = _writable(db, current, homework_id)
    _publish(db, current, homework, request)
    db.commit()
    db.refresh(homework)
    return _decorate(db, current, homework, include_roster=True)


@router.post("/homework/{homework_id}/archive")
def archive_homework(homework_id: str, request: Request,
                     current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    homework = _writable(db, current, homework_id)
    if homework.status != "archived":
        homework.status = "archived"
        record_audit(db, current, "homework.archive", "homework",
                     homework.id, {}, request)
        db.commit()
        db.refresh(homework)
    return _decorate(db, current, homework, include_roster=True)


def _own_published(db: Session, current: CurrentUser,
                   homework_id: str) -> tuple[Homework, Student]:
    student = own_student(db, current)
    homework = _readable(db, current, homework_id)
    if homework.status != "published":
        raise not_found()
    return homework, student


def _status_row(db: Session, homework: Homework,
                student: Student) -> HomeworkStudentStatus:
    row = db.scalar(select(HomeworkStudentStatus).where(
        HomeworkStudentStatus.homework_id == homework.id,
        HomeworkStudentStatus.student_id == student.id))
    if row is None:
        row = HomeworkStudentStatus(
            school_id=homework.school_id, homework_id=homework.id,
            student_id=student.id, status="pending")
        db.add(row)
        db.flush()
    return row


@router.post("/homework/{homework_id}/done")
def mark_done(homework_id: str,
              current: CurrentUser = Depends(get_current_user),
              db: Session = Depends(get_db)):
    homework, student = _own_published(db, current, homework_id)
    row = _status_row(db, homework, student)
    if row.status != "done":
        row.status = "done"
        row.done_at = utcnow()
        db.commit()
    return _decorate(db, current, homework, student=student)


@router.post("/homework/{homework_id}/pending")
def mark_pending(homework_id: str,
                 current: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    homework, student = _own_published(db, current, homework_id)
    row = _status_row(db, homework, student)
    if row.status != "pending":
        row.status = "pending"
        row.done_at = None
        db.commit()
    return _decorate(db, current, homework, student=student)


@router.post("/homework/{homework_id}/submit")
def submit_text(homework_id: str, payload: HomeworkSubmitIn,
                current: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    homework, student = _own_published(db, current, homework_id)
    if homework.submission_type != "text":
        raise ApiError(
            422, "validation_error",
            "This homework does not accept text submission; "
            "mark it done instead.",
            {"submission_type": ["offline homework has no text submission"]})
    row = _status_row(db, homework, student)
    now = utcnow()
    row.submission_text = payload.text
    row.submission_version += 1
    row.submitted_at = now
    row.status = "done"
    row.done_at = row.done_at or now
    db.commit()
    return _decorate(db, current, homework, student=student)


# ------------------------------------------------------- dashboard helpers
def homework_counts_for_student(db: Session, student: Student) -> dict:
    rows = _for_student(db, student)
    statuses = {}
    if rows:
        for row in db.scalars(select(HomeworkStudentStatus).where(
                HomeworkStudentStatus.student_id == student.id,
                HomeworkStudentStatus.homework_id.in_(
                    [h.id for h in rows]))).all():
            statuses[row.homework_id] = row
    pending = overdue = done = 0
    for homework in rows:
        row = statuses.get(homework.id)
        if row and row.status == "done":
            done += 1
        else:
            pending += 1
            if homework.due_date < school_today():
                overdue += 1
    return {"pending": pending, "overdue": overdue, "done": done,
            "total": len(rows)}


def teacher_homework_summary(db: Session, current: CurrentUser) -> dict:
    pairs = set(teacher_assignment_pairs(db, current.id))
    rows = [h for h in db.scalars(select(Homework).where(
        Homework.school_id == current.school_id)).all()
        if (h.section_id, h.subject_id) in pairs]
    published = [h for h in rows if h.status == "published"]
    expected = done = 0
    overdue_items = 0
    for homework in published:
        completion = _completion(db, homework)
        expected += completion["total"]
        done += completion["done"]
        if homework.due_date < school_today() \
                and completion["pending"] > 0:
            overdue_items += 1
    return {
        "published": len(published),
        "drafts": sum(1 for h in rows if h.status == "draft"),
        "archived": sum(1 for h in rows if h.status == "archived"),
        "expected_submissions": expected,
        "done_submissions": done,
        "pending_submissions": expected - done,
        "overdue_items": overdue_items,
    }
