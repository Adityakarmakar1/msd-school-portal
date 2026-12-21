"""Assessments, marks workflow, published results, report cards (M4).

PRD TCH-07 / ADM-05 / STU-05 / PAR-04:
- Teacher enters draft marks only for an assigned section+subject.
  Absent/exempt is distinct from a scored 0 (marks null, excluded from
  report denominators). Validation: 0 <= marks <= max_marks.
- Workflow draft -> submitted -> approved -> published, each step a
  separate explicit action. Submit requires an entry (scored, absent or
  exempt) for every enrolled student. Publication writes an immutable
  snapshot (ResultPublication + PublishedMark); students/guardians read
  ONLY the latest snapshot, never working/draft marks.
- Corrections after publication: school_admin only, reason required,
  audited before/after, creates a NEW snapshot version; prior versions
  stay readable by staff. Working entries mirror the latest snapshot.
- Principal decision: PRD gives principal/coordinator publication
  approvals, but M2/M3 established principal as read-only. Per M4 task
  instruction the read-only convention wins: school_admin approves,
  publishes and corrects; principal reads everything incl. versions.
  Documented in docs/M4_API_CONTRACT.md for school confirmation.
- Grade bands / assessment types are configurable rows; seeded rows are
  demo-labelled (is_demo) until the school confirms policy (PRD s.16).
  No rank is computed (PRD PAR-04: no public class ranking; policy
  unconfirmed) - report cards carry rank:null with a labelled status.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import (CurrentUser, get_current_user, require_admin_read,
                           require_admin_write)
from app.core.errors import ApiError, conflict, forbidden, not_found
from app.core.security import utcnow
from app.models import (AcademicYear, Assessment, AssessmentType, GradeBand,
                        MarkEntry, PublishedMark, ResultPublication, Student,
                        Subject, Term, User)
from app.modules.academic_scope import (notify_section_families, own_student,
                                        percentage, staff_section_subject,
                                        student_access,
                                        teacher_assignment_pairs)
from app.modules.audit import record_audit
from app.modules.common import (active_enrollment, current_academic_year,
                                get_in_school, section_grade_names)
from app.modules.scope import (attendance_summary, enrolled_students, iso,
                               linked_children)
from app.schemas import (AssessmentIn, AssessmentPatchIn, AssessmentReturnIn,
                         AssessmentTypeIn, AssessmentTypePatchIn, GradeBandIn,
                         GradeBandPatchIn, MarkIn, MarksCorrectionIn, MarksIn)

router = APIRouter(tags=["assessments"])


# ------------------------------------------------------------ config rows
def assessment_type_out(row: AssessmentType) -> dict:
    return {"id": row.id, "name": row.name, "code": row.code,
            "description": row.description, "is_demo": row.is_demo,
            "status": row.status}


def grade_band_out(row: GradeBand) -> dict:
    return {"id": row.id, "grade_label": row.grade_label,
            "min_percentage": row.min_percentage,
            "max_percentage": row.max_percentage,
            "sort_order": row.sort_order, "is_demo": row.is_demo,
            "status": row.status}


@router.get("/assessment-types")
def list_assessment_types(current: CurrentUser = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    if current.active_role == "accounts":
        raise forbidden("Accounts has no academic access.")
    rows = db.scalars(select(AssessmentType).where(
        AssessmentType.school_id == current.school_id,
        AssessmentType.status == "active")
        .order_by(AssessmentType.name)).all()
    return {"assessment_types": [assessment_type_out(r) for r in rows]}


@router.get("/admin/assessment-types")
def admin_list_assessment_types(
        current: CurrentUser = Depends(require_admin_read),
        db: Session = Depends(get_db)):
    rows = db.scalars(select(AssessmentType).where(
        AssessmentType.school_id == current.school_id)
        .order_by(AssessmentType.name)).all()
    return {"assessment_types": [assessment_type_out(r) for r in rows]}


@router.post("/admin/assessment-types", status_code=201)
def create_assessment_type(payload: AssessmentTypeIn, request: Request,
                           current: CurrentUser = Depends(require_admin_write),
                           db: Session = Depends(get_db)):
    clash = db.scalar(select(AssessmentType.id).where(
        AssessmentType.school_id == current.school_id,
        AssessmentType.code == payload.code))
    if clash:
        raise conflict("An assessment type with this code already exists.")
    row = AssessmentType(school_id=current.school_id, name=payload.name,
                         code=payload.code,
                         description=payload.description, is_demo=False)
    db.add(row)
    db.flush()
    record_audit(db, current, "assessment_type.create", "assessment_type",
                 row.id, {"code": payload.code}, request)
    db.commit()
    db.refresh(row)
    return assessment_type_out(row)


@router.patch("/admin/assessment-types/{type_id}")
def patch_assessment_type(type_id: str, payload: AssessmentTypePatchIn,
                          request: Request,
                          current: CurrentUser = Depends(require_admin_write),
                          db: Session = Depends(get_db)):
    row = get_in_school(db, AssessmentType, type_id, current.school_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    record_audit(db, current, "assessment_type.update", "assessment_type",
                 row.id, payload.model_dump(exclude_unset=True), request)
    db.commit()
    db.refresh(row)
    return assessment_type_out(row)


def _validate_band(db: Session, school_id: str, min_pct: float,
                   max_pct: float, exclude_id: str | None = None) -> None:
    if min_pct > max_pct:
        raise ApiError(422, "validation_error",
                       "min_percentage must not exceed max_percentage.",
                       {"min_percentage": ["greater than max_percentage"]})
    rows = db.scalars(select(GradeBand).where(
        GradeBand.school_id == school_id,
        GradeBand.status == "active")).all()
    for row in rows:
        if exclude_id and row.id == exclude_id:
            continue
        if min_pct <= row.max_percentage and row.min_percentage <= max_pct:
            raise ApiError(
                422, "validation_error",
                f"Grade band overlaps existing band {row.grade_label} "
                f"({row.min_percentage}-{row.max_percentage}).",
                {"min_percentage": ["overlaps an existing active band"]})


@router.get("/admin/grade-bands")
def list_grade_bands(current: CurrentUser = Depends(require_admin_read),
                     db: Session = Depends(get_db)):
    rows = db.scalars(select(GradeBand).where(
        GradeBand.school_id == current.school_id)
        .order_by(GradeBand.sort_order, GradeBand.min_percentage.desc())).all()
    return {"grade_bands": [grade_band_out(r) for r in rows],
            "grade_bands_are_demo": any(r.is_demo for r in rows
                                        if r.status == "active")}


@router.post("/admin/grade-bands", status_code=201)
def create_grade_band(payload: GradeBandIn, request: Request,
                      current: CurrentUser = Depends(require_admin_write),
                      db: Session = Depends(get_db)):
    _validate_band(db, current.school_id, payload.min_percentage,
                   payload.max_percentage)
    clash = db.scalar(select(GradeBand.id).where(
        GradeBand.school_id == current.school_id,
        GradeBand.grade_label == payload.grade_label))
    if clash:
        raise conflict("A grade band with this label already exists.")
    row = GradeBand(school_id=current.school_id, **payload.model_dump())
    db.add(row)
    db.flush()
    record_audit(db, current, "grade_band.create", "grade_band", row.id,
                 payload.model_dump(), request)
    db.commit()
    db.refresh(row)
    return grade_band_out(row)


@router.patch("/admin/grade-bands/{band_id}")
def patch_grade_band(band_id: str, payload: GradeBandPatchIn,
                     request: Request,
                     current: CurrentUser = Depends(require_admin_write),
                     db: Session = Depends(get_db)):
    row = get_in_school(db, GradeBand, band_id, current.school_id)
    changes = payload.model_dump(exclude_unset=True)
    new_min = changes.get("min_percentage", row.min_percentage)
    new_max = changes.get("max_percentage", row.max_percentage)
    if changes.get("status", row.status) == "active":
        _validate_band(db, current.school_id, new_min, new_max,
                       exclude_id=row.id)
    if "grade_label" in changes and changes["grade_label"] != row.grade_label:
        clash = db.scalar(select(GradeBand.id).where(
            GradeBand.school_id == current.school_id,
            GradeBand.grade_label == changes["grade_label"],
            GradeBand.id != row.id))
        if clash:
            raise conflict("A grade band with this label already exists.")
    for key, value in changes.items():
        setattr(row, key, value)
    record_audit(db, current, "grade_band.update", "grade_band", row.id,
                 changes, request)
    db.commit()
    db.refresh(row)
    return grade_band_out(row)


def grade_for_percentage(db: Session, school_id: str,
                         pct: float | None) -> tuple[str | None, bool]:
    """(grade label, bands_are_demo). Null grade when pct is null or no
    active band covers it - never an invented grade."""
    bands = db.scalars(select(GradeBand).where(
        GradeBand.school_id == school_id,
        GradeBand.status == "active")).all()
    are_demo = any(b.is_demo for b in bands)
    if pct is None:
        return None, are_demo
    for band in bands:
        if band.min_percentage <= pct <= band.max_percentage:
            return band.grade_label, are_demo
    return None, are_demo


# -------------------------------------------------------------- assessments
def _term_out(db: Session, term_id: str | None) -> dict | None:
    if not term_id:
        return None
    term = db.get(Term, term_id)
    if term is None:
        return None
    year = db.get(AcademicYear, term.academic_year_id)
    return {"id": term.id, "name": term.name,
            "academic_year": year.name if year else None,
            "starts_on": term.starts_on.isoformat() if term.starts_on else None,
            "ends_on": term.ends_on.isoformat() if term.ends_on else None}


def assessment_out(db: Session, assessment: Assessment) -> dict:
    section_name, grade_name = section_grade_names(db, assessment.section_id)
    subject = db.get(Subject, assessment.subject_id)
    atype = db.get(AssessmentType, assessment.assessment_type_id)
    creator = db.get(User, assessment.created_by_user_id)
    return {
        "id": assessment.id,
        "section_id": assessment.section_id,
        "section": section_name,
        "grade": grade_name,
        "subject_id": assessment.subject_id,
        "subject": subject.name if subject else None,
        "term_id": assessment.term_id,
        "term": _term_out(db, assessment.term_id),
        "assessment_type_id": assessment.assessment_type_id,
        "assessment_type": atype.name if atype else None,
        "assessment_type_code": atype.code if atype else None,
        "title": assessment.title,
        "max_marks": assessment.max_marks,
        "assessment_date": (assessment.assessment_date.isoformat()
                            if assessment.assessment_date else None),
        "status": assessment.status,
        "created_by_user_id": assessment.created_by_user_id,
        "created_by": creator.display_name if creator else None,
        "submitted_by_user_id": assessment.submitted_by_user_id,
        "submitted_at": iso(assessment.submitted_at),
        "approved_by_user_id": assessment.approved_by_user_id,
        "approved_at": iso(assessment.approved_at),
        "published_by_user_id": assessment.published_by_user_id,
        "published_at": iso(assessment.published_at),
        "return_remarks": assessment.return_remarks,
        "publication_version": assessment.publication_version,
        "created_at": iso(assessment.created_at),
        "updated_at": iso(assessment.updated_at),
    }


def _entries_map(db: Session, assessment_id: str) -> dict[str, MarkEntry]:
    rows = db.scalars(select(MarkEntry).where(
        MarkEntry.assessment_id == assessment_id)).all()
    return {r.student_id: r for r in rows}


def _mark_out(state: str, marks: float | None, max_marks: float) -> dict:
    return {
        "state": state,
        "absent": state == "absent",
        "exempt": state == "exempt",
        "marks_obtained": marks,
        "max_marks": max_marks,
        "percentage": (percentage(marks, max_marks)
                       if state == "present" else None),
    }


def _roster_marks(db: Session, assessment: Assessment) -> list[dict]:
    entries = _entries_map(db, assessment.id)
    out = []
    for student in enrolled_students(db, assessment.section_id):
        user = db.get(User, student.user_id)
        entry = entries.get(student.id)
        out.append({
            "student_id": student.id,
            "display_name": user.display_name if user else "",
            "admission_no": student.admission_no,
            "entered": entry is not None,
            **(_mark_out(entry.state, entry.marks_obtained,
                         assessment.max_marks) if entry else
               {"state": None, "absent": False, "exempt": False,
                "marks_obtained": None,
                "max_marks": assessment.max_marks, "percentage": None}),
        })
    return out


def _detail(db: Session, assessment: Assessment) -> dict:
    out = assessment_out(db, assessment)
    roster = _roster_marks(db, assessment)
    out["marks"] = roster
    entered = sum(1 for r in roster if r["entered"])
    out["entry_summary"] = {
        "total_students": len(roster), "entered": entered,
        "missing": len(roster) - entered,
        "absent": sum(1 for r in roster if r["state"] == "absent"),
        "exempt": sum(1 for r in roster if r["state"] == "exempt"),
    }
    return out


def _get_assessment(db: Session, current: CurrentUser,
                    assessment_id: str,
                    write: bool = False) -> Assessment:
    if current.active_role in ("accounts", "student", "guardian"):
        raise forbidden("Assessments are a staff surface; "
                        "students/guardians read published results.")
    assessment = db.get(Assessment, assessment_id or "")
    if assessment is None or assessment.school_id != current.school_id:
        raise not_found()
    staff_section_subject(db, current, assessment.section_id,
                          assessment.subject_id, write=write)
    return assessment


def _resolve_term(db: Session, current: CurrentUser,
                  term_id: str | None) -> Term:
    if term_id:
        return get_in_school(db, Term, term_id, current.school_id)
    year = current_academic_year(db, current.school_id)
    term = None
    if year is not None:
        term = db.scalar(select(Term).where(
            Term.academic_year_id == year.id,
            Term.school_id == current.school_id)
            .order_by(Term.starts_on.desc(), Term.created_at.desc()))
    if term is None:
        raise ApiError(422, "validation_error",
                       "term_id is required (no current term configured).",
                       {"term_id": ["required"]})
    return term


@router.post("/assessments", status_code=201)
def create_assessment(payload: AssessmentIn, request: Request,
                      current: CurrentUser = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    staff_section_subject(db, current, payload.section_id,
                          payload.subject_id, write=True)
    atype = get_in_school(db, AssessmentType, payload.assessment_type_id,
                          current.school_id)
    if atype.status != "active":
        raise ApiError(422, "validation_error",
                       "Assessment type is inactive.",
                       {"assessment_type_id": ["inactive"]})
    term = _resolve_term(db, current, payload.term_id)
    assessment = Assessment(
        school_id=current.school_id, section_id=payload.section_id,
        subject_id=payload.subject_id, term_id=term.id,
        assessment_type_id=atype.id, title=payload.title,
        max_marks=payload.max_marks,
        assessment_date=payload.assessment_date, status="draft",
        created_by_user_id=current.id)
    db.add(assessment)
    db.flush()
    record_audit(db, current, "assessment.create", "assessment",
                 assessment.id,
                 {"section_id": payload.section_id,
                  "subject_id": payload.subject_id, "term_id": term.id,
                  "max_marks": payload.max_marks}, request)
    db.commit()
    db.refresh(assessment)
    return _detail(db, assessment)


@router.get("/assessments")
def list_assessments(section_id: str = "", subject_id: str = "",
                     term_id: str = "",
                     status: str = Query("", pattern="^(|draft|submitted|approved|published)$"),
                     current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    if current.active_role in ("accounts", "student", "guardian"):
        raise forbidden("Assessments are a staff surface; "
                        "students/guardians read published results.")
    rows = db.scalars(select(Assessment).where(
        Assessment.school_id == current.school_id)
        .order_by(Assessment.created_at.desc())).all()
    if current.active_role == "teacher":
        pairs = set(teacher_assignment_pairs(db, current.id))
        rows = [a for a in rows
                if (a.section_id, a.subject_id) in pairs]
    if section_id:
        rows = [a for a in rows if a.section_id == section_id]
    if subject_id:
        rows = [a for a in rows if a.subject_id == subject_id]
    if term_id:
        rows = [a for a in rows if a.term_id == term_id]
    if status:
        rows = [a for a in rows if a.status == status]
    return {"assessments": [assessment_out(db, a) for a in rows]}


@router.get("/assessments/{assessment_id}")
def get_assessment(assessment_id: str,
                   current: CurrentUser = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    return _detail(db, _get_assessment(db, current, assessment_id))


@router.patch("/assessments/{assessment_id}")
def patch_assessment(assessment_id: str, payload: AssessmentPatchIn,
                     request: Request,
                     current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    assessment = _get_assessment(db, current, assessment_id, write=True)
    if assessment.status != "draft":
        raise conflict("Only draft assessments can be edited.")
    changes = payload.model_dump(exclude_unset=True)
    if "term_id" in changes and changes["term_id"]:
        changes["term_id"] = _resolve_term(
            db, current, changes["term_id"]).id
    if "assessment_type_id" in changes and changes["assessment_type_id"]:
        get_in_school(db, AssessmentType, changes["assessment_type_id"],
                      current.school_id)
    if "max_marks" in changes and changes["max_marks"] is not None:
        over = [e for e in _entries_map(db, assessment.id).values()
                if e.state == "present"
                and e.marks_obtained is not None
                and e.marks_obtained > changes["max_marks"]]
        if over:
            raise ApiError(
                422, "validation_error",
                "Existing marks exceed the new max_marks.",
                {"max_marks": ["below already-entered marks"]})
    for key, value in changes.items():
        if value is not None:
            setattr(assessment, key, value)
    record_audit(db, current, "assessment.update", "assessment",
                 assessment.id,
                 {k: (v.isoformat() if hasattr(v, "isoformat") else v)
                  for k, v in changes.items()}, request)
    db.commit()
    db.refresh(assessment)
    return _detail(db, assessment)


def _validate_marks(db: Session, assessment: Assessment,
                    marks: list[MarkIn]) -> list[tuple[Student, str,
                                                        float | None]]:
    enrolled = {s.id: s for s in enrolled_students(db, assessment.section_id)}
    seen: set[str] = set()
    validated = []
    for mark in marks:
        if mark.student_id in seen:
            raise ApiError(422, "validation_error",
                           "Duplicate student in marks.",
                           {"marks": [f"duplicate student_id: "
                                      f"{mark.student_id}"]})
        seen.add(mark.student_id)
        student = enrolled.get(mark.student_id)
        if student is None:
            raise ApiError(422, "validation_error",
                           "Student is not enrolled in this section.",
                           {"marks": [f"not enrolled: {mark.student_id}"]})
        if mark.absent and mark.exempt:
            raise ApiError(422, "validation_error",
                           "A student cannot be both absent and exempt.",
                           {"marks": [f"absent+exempt: {mark.student_id}"]})
        state = ("absent" if mark.absent else
                 "exempt" if mark.exempt else "present")
        if state != "present":
            if mark.marks_obtained is not None:
                raise ApiError(
                    422, "validation_error",
                    "Absent/exempt students must not carry marks "
                    "(absent is distinct from 0).",
                    {"marks": [f"marks for {state} student: "
                               f"{mark.student_id}"]})
            validated.append((student, state, None))
        else:
            if mark.marks_obtained is None:
                raise ApiError(
                    422, "validation_error",
                    "marks_obtained is required unless absent/exempt.",
                    {"marks": [f"missing marks: {mark.student_id}"]})
            if not 0 <= mark.marks_obtained <= assessment.max_marks:
                raise ApiError(
                    422, "validation_error",
                    f"Marks must be between 0 and {assessment.max_marks}.",
                    {"marks": [f"out of range for {mark.student_id}: "
                               f"{mark.marks_obtained}"]})
            validated.append((student, state, float(mark.marks_obtained)))
    return validated


def _apply_marks(db: Session, current: CurrentUser,
                 assessment: Assessment,
                 validated: list[tuple[Student, str, float | None]]
                 ) -> dict[str, dict]:
    """Upsert working entries; returns before-state per student id."""
    entries = _entries_map(db, assessment.id)
    before: dict[str, dict] = {}
    for student, state, marks in validated:
        entry = entries.get(student.id)
        before[student.id] = ({"state": entry.state,
                               "marks_obtained": entry.marks_obtained}
                              if entry else {"state": None,
                                             "marks_obtained": None})
        if entry is None:
            entry = MarkEntry(school_id=assessment.school_id,
                              assessment_id=assessment.id,
                              student_id=student.id)
            db.add(entry)
            entries[student.id] = entry
        entry.state = state
        entry.marks_obtained = marks
        entry.entered_by_user_id = current.id
    db.flush()
    return before


@router.put("/assessments/{assessment_id}/marks")
def put_marks(assessment_id: str, payload: MarksIn, request: Request,
              current: CurrentUser = Depends(get_current_user),
              db: Session = Depends(get_db)):
    assessment = _get_assessment(db, current, assessment_id, write=True)
    if assessment.status != "draft":
        raise conflict(
            f"Marks can only be edited in draft (current: "
            f"{assessment.status}).")
    validated = _validate_marks(db, assessment, payload.marks)
    _apply_marks(db, current, assessment, validated)
    record_audit(db, current, "assessment.marks_draft", "assessment",
                 assessment.id, {"entries": len(validated)}, request)
    db.commit()
    db.refresh(assessment)
    return _detail(db, assessment)


@router.post("/assessments/{assessment_id}/submit-review")
def submit_review(assessment_id: str, request: Request,
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    assessment = _get_assessment(db, current, assessment_id, write=True)
    if assessment.status == "submitted":
        return _detail(db, assessment)  # idempotent
    if assessment.status != "draft":
        raise conflict(
            f"Only a draft can be submitted for review (current: "
            f"{assessment.status}).")
    roster = enrolled_students(db, assessment.section_id)
    entries = _entries_map(db, assessment.id)
    missing = [s.id for s in roster if s.id not in entries]
    if missing:
        raise ApiError(
            422, "validation_error",
            "Every enrolled student needs marks, absent or exempt "
            "before submission.",
            {"missing_student_ids": missing})
    assessment.status = "submitted"
    assessment.submitted_by_user_id = current.id
    assessment.submitted_at = utcnow()
    assessment.return_remarks = None
    record_audit(db, current, "assessment.submit_review", "assessment",
                 assessment.id, {"entries": len(entries)}, request)
    db.commit()
    db.refresh(assessment)
    return _detail(db, assessment)


def _admin_assessment(db: Session, current: CurrentUser,
                      assessment_id: str) -> Assessment:
    assessment = _get_assessment(db, current, assessment_id, write=True)
    if current.active_role != "school_admin":
        raise forbidden(
            "Only school_admin approves, publishes and corrects results "
            "(principal is read-only).")
    return assessment


@router.post("/assessments/{assessment_id}/approve")
def approve_assessment(assessment_id: str, request: Request,
                       current: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    assessment = _admin_assessment(db, current, assessment_id)
    if assessment.status == "approved":
        return _detail(db, assessment)  # idempotent
    if assessment.status != "submitted":
        raise conflict(
            f"Only a submitted assessment can be approved (current: "
            f"{assessment.status}).")
    assessment.status = "approved"
    assessment.approved_by_user_id = current.id
    assessment.approved_at = utcnow()
    record_audit(db, current, "assessment.approve", "assessment",
                 assessment.id, {}, request)
    db.commit()
    db.refresh(assessment)
    return _detail(db, assessment)


@router.post("/assessments/{assessment_id}/return")
def return_assessment(assessment_id: str, payload: AssessmentReturnIn,
                      request: Request,
                      current: CurrentUser = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    assessment = _admin_assessment(db, current, assessment_id)
    if assessment.status not in ("submitted", "approved"):
        raise conflict(
            f"Only submitted/approved assessments can be returned "
            f"(current: {assessment.status}).")
    assessment.status = "draft"
    assessment.return_remarks = payload.remarks
    assessment.approved_by_user_id = None
    assessment.approved_at = None
    record_audit(db, current, "assessment.return", "assessment",
                 assessment.id, {"remarks": payload.remarks}, request)
    db.commit()
    db.refresh(assessment)
    return _detail(db, assessment)


def _snapshot(db: Session, current: CurrentUser, assessment: Assessment,
              *, is_correction: bool,
              reason: str | None) -> ResultPublication:
    """Write the next immutable publication snapshot from working entries."""
    version = assessment.publication_version + 1
    publication = ResultPublication(
        school_id=assessment.school_id, assessment_id=assessment.id,
        version=version, published_by_user_id=current.id,
        published_at=utcnow(), is_correction=is_correction,
        correction_reason=reason)
    db.add(publication)
    db.flush()
    for entry in _entries_map(db, assessment.id).values():
        db.add(PublishedMark(
            school_id=assessment.school_id, publication_id=publication.id,
            assessment_id=assessment.id, student_id=entry.student_id,
            state=entry.state, marks_obtained=entry.marks_obtained,
            max_marks=assessment.max_marks))
    assessment.publication_version = version
    db.flush()
    return publication


def _notify_result(db: Session, current: CurrentUser,
                   assessment: Assessment, version: int,
                   correction: bool) -> int:
    return notify_section_families(
        db, school_id=assessment.school_id,
        section_id=assessment.section_id, category="result",
        title=("Result corrected" if correction else "Result published"),
        body=("A published result has been corrected. "
              "Open the portal to view it." if correction else
              "A result has been published. Open the portal to view it."),
        related_type="assessment", related_id=assessment.id,
        dedupe_key=f"assessment:{assessment.id}:published:v{version}",
        exclude_user_id=current.id)


@router.post("/assessments/{assessment_id}/publish")
def publish_assessment(assessment_id: str, request: Request,
                       current: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    assessment = _admin_assessment(db, current, assessment_id)
    if assessment.status == "published":
        return _detail(db, assessment)  # idempotent, no duplicate snapshot
    if assessment.status != "approved":
        raise conflict(
            f"Only an approved assessment can be published (current: "
            f"{assessment.status}). Approval and publication are "
            f"separate steps.")
    publication = _snapshot(db, current, assessment,
                            is_correction=False, reason=None)
    assessment.status = "published"
    assessment.published_by_user_id = current.id
    assessment.published_at = publication.published_at
    created = _notify_result(db, current, assessment, publication.version,
                             correction=False)
    record_audit(db, current, "assessment.publish", "assessment",
                 assessment.id,
                 {"version": publication.version,
                  "notifications_created": created}, request)
    db.commit()
    db.refresh(assessment)
    return _detail(db, assessment)


@router.post("/assessments/{assessment_id}/corrections")
def correct_assessment(assessment_id: str, payload: MarksCorrectionIn,
                       request: Request,
                       current: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    assessment = _admin_assessment(db, current, assessment_id)
    if assessment.status != "published":
        raise conflict(
            "Corrections apply only after publication; edit draft marks "
            "directly.")
    validated = _validate_marks(db, assessment, payload.marks)
    before = _apply_marks(db, current, assessment, validated)
    publication = _snapshot(db, current, assessment,
                            is_correction=True, reason=payload.reason)
    created = _notify_result(db, current, assessment, publication.version,
                             correction=True)
    record_audit(db, current, "assessment.correction", "assessment",
                 assessment.id,
                 {"reason": payload.reason,
                  "version": publication.version,
                  "before": before,
                  "after": {s.id: {"state": state,
                                   "marks_obtained": marks}
                            for s, state, marks in validated},
                  "notifications_created": created}, request)
    db.commit()
    db.refresh(assessment)
    out = _detail(db, assessment)
    out["correction"] = {"version": publication.version,
                         "reason": payload.reason}
    return out


@router.get("/assessments/{assessment_id}/versions")
def list_versions(assessment_id: str,
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    assessment = _get_assessment(db, current, assessment_id)
    publications = db.scalars(select(ResultPublication).where(
        ResultPublication.assessment_id == assessment.id)
        .order_by(ResultPublication.version)).all()
    versions = []
    for publication in publications:
        marks = db.scalars(select(PublishedMark).where(
            PublishedMark.publication_id == publication.id)).all()
        publisher = db.get(User, publication.published_by_user_id or "")
        versions.append({
            "version": publication.version,
            "is_correction": publication.is_correction,
            "correction_reason": publication.correction_reason,
            "published_by_user_id": publication.published_by_user_id,
            "published_by": publisher.display_name if publisher else None,
            "published_at": iso(publication.published_at),
            "marks": [{
                "student_id": m.student_id,
                **_mark_out(m.state, m.marks_obtained, m.max_marks),
            } for m in sorted(marks, key=lambda m: m.student_id)],
        })
    return {"assessment_id": assessment.id,
            "current_version": assessment.publication_version,
            "versions": versions}


# ------------------------------------------------- published results/report
def _latest_published(db: Session, student: Student,
                      term_id: str | None = None
                      ) -> list[tuple[Assessment, PublishedMark,
                                      ResultPublication]]:
    """Latest snapshot mark per published assessment for this student."""
    query = (select(Assessment, PublishedMark, ResultPublication)
             .join(PublishedMark,
                   PublishedMark.assessment_id == Assessment.id)
             .join(ResultPublication,
                   ResultPublication.id == PublishedMark.publication_id)
             .where(Assessment.school_id == student.school_id,
                    Assessment.status == "published",
                    PublishedMark.student_id == student.id,
                    ResultPublication.version
                    == Assessment.publication_version))
    if term_id:
        query = query.where(Assessment.term_id == term_id)
    rows = db.execute(query.order_by(Assessment.created_at)).all()
    return [(a, m, p) for a, m, p in rows]


def _resolve_report_term(db: Session, current: CurrentUser,
                         student: Student,
                         term_id: str | None) -> Term | None:
    if term_id:
        return get_in_school(db, Term, term_id, current.school_id)
    published = _latest_published(db, student)
    term_ids = [a.term_id for a, _m, _p in published if a.term_id]
    if term_ids:
        terms = [db.get(Term, tid) for tid in dict.fromkeys(term_ids)]
        terms = [t for t in terms if t is not None]
        terms.sort(key=lambda t: (t.starts_on is not None, t.starts_on,
                                  t.created_at), reverse=True)
        return terms[0] if terms else None
    year = current_academic_year(db, current.school_id)
    if year is not None:
        return db.scalar(select(Term).where(
            Term.academic_year_id == year.id,
            Term.school_id == current.school_id)
            .order_by(Term.starts_on.desc(), Term.created_at.desc()))
    return None


def _result_item(db: Session, assessment: Assessment, mark: PublishedMark,
                 publication: ResultPublication) -> dict:
    subject = db.get(Subject, assessment.subject_id)
    atype = db.get(AssessmentType, assessment.assessment_type_id)
    pct = (percentage(mark.marks_obtained, mark.max_marks)
           if mark.state == "present" else None)
    grade, _demo = grade_for_percentage(db, assessment.school_id, pct)
    return {
        "assessment_id": assessment.id,
        "title": assessment.title,
        "subject_id": assessment.subject_id,
        "subject": subject.name if subject else None,
        "assessment_type": atype.name if atype else None,
        "assessment_type_code": atype.code if atype else None,
        "term_id": assessment.term_id,
        "assessment_date": (assessment.assessment_date.isoformat()
                            if assessment.assessment_date else None),
        **_mark_out(mark.state, mark.marks_obtained, mark.max_marks),
        "grade": grade,
        "publication_version": publication.version,
        "published_at": iso(publication.published_at),
    }


def _results_out(db: Session, student: Student,
                 term_id: str | None) -> dict:
    rows = _latest_published(db, student, term_id)
    user = db.get(User, student.user_id)
    enrollment = active_enrollment(db, student.id)
    section_name, grade_name = section_grade_names(
        db, enrollment.section_id if enrollment else None)
    return {
        "student_id": student.id,
        "display_name": user.display_name if user else "",
        "admission_no": student.admission_no,
        "section_id": enrollment.section_id if enrollment else None,
        "section": section_name, "grade": grade_name,
        "term_id": term_id,
        "results": [_result_item(db, a, m, p) for a, m, p in rows],
    }


@router.get("/results/me")
def my_results(term_id: str = "",
               current: CurrentUser = Depends(get_current_user),
               db: Session = Depends(get_db)):
    student = own_student(db, current)
    if term_id:
        get_in_school(db, Term, term_id, current.school_id)
    return _results_out(db, student, term_id or None)


@router.get("/results/students/{student_id}")
def student_results(student_id: str, term_id: str = "",
                    current: CurrentUser = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    student = student_access(db, current, student_id)
    if term_id:
        get_in_school(db, Term, term_id, current.school_id)
    return _results_out(db, student, term_id or None)


def report_card_out(db: Session, current: CurrentUser, student: Student,
                    term: Term | None) -> dict:
    """Per-term aggregate from published snapshots only.

    Subject totals sum scored assessments in the term; absent/exempt
    assessments are listed distinctly and excluded from numerator AND
    denominator (absent is not 0). Overall % is explicit null when the
    student has no scored published assessment in the term.
    """
    rows = _latest_published(db, student, term.id if term else None) \
        if term else []
    subjects: dict[str, dict] = {}
    for assessment, mark, publication in rows:
        item = _result_item(db, assessment, mark, publication)
        bucket = subjects.setdefault(assessment.subject_id, {
            "subject_id": assessment.subject_id,
            "subject": item["subject"],
            "assessments": [],
            "marks_obtained": 0.0, "max_marks": 0.0,
            "absent_count": 0, "exempt_count": 0,
        })
        bucket["assessments"].append(item)
        if mark.state == "present":
            bucket["marks_obtained"] += mark.marks_obtained or 0.0
            bucket["max_marks"] += mark.max_marks
        elif mark.state == "absent":
            bucket["absent_count"] += 1
        else:
            bucket["exempt_count"] += 1
    subject_rows = []
    total_obtained = total_max = 0.0
    for bucket in sorted(subjects.values(),
                         key=lambda b: b["subject"] or ""):
        pct = (percentage(bucket["marks_obtained"], bucket["max_marks"])
               if bucket["max_marks"] else None)
        grade, _demo = grade_for_percentage(db, student.school_id, pct)
        subject_rows.append({
            **bucket,
            "marks_obtained": (round(bucket["marks_obtained"], 2)
                               if bucket["max_marks"] else None),
            "max_marks": (round(bucket["max_marks"], 2)
                          if bucket["max_marks"] else None),
            "percentage": pct,
            "grade": grade,
        })
        total_obtained += bucket["marks_obtained"]
        total_max += bucket["max_marks"]
    overall_pct = percentage(total_obtained, total_max) if total_max else None
    overall_grade, bands_are_demo = grade_for_percentage(
        db, student.school_id, overall_pct)
    attendance = attendance_summary(
        db, student.id,
        date_from=term.starts_on if term else None,
        date_to=term.ends_on if term else None)
    user = db.get(User, student.user_id)
    enrollment = active_enrollment(db, student.id)
    section_name, grade_name = section_grade_names(
        db, enrollment.section_id if enrollment else None)
    return {
        "student_id": student.id,
        "display_name": user.display_name if user else "",
        "admission_no": student.admission_no,
        "section_id": enrollment.section_id if enrollment else None,
        "section": section_name, "grade": grade_name,
        "term": _term_out(db, term.id) if term else None,
        "subjects": subject_rows,
        "total_marks_obtained": (round(total_obtained, 2)
                                 if total_max else None),
        "total_max_marks": round(total_max, 2) if total_max else None,
        "overall_percentage": overall_pct,
        "overall_grade": overall_grade,
        "grade_bands_are_demo": bands_are_demo,
        "grade_bands_note": (
            "Demo grade bands - school grading policy not yet confirmed."
            if bands_are_demo else None),
        "attendance": attendance,
        "attendance_percentage": attendance["percentage"],
        # PRD PAR-04: no public class ranking; policy unconfirmed.
        "rank": None,
        "rank_status": "unavailable_policy_not_confirmed",
        "published_assessments": len(rows),
        "generated_at": iso(utcnow()),
    }


@router.get("/report-cards/me")
def my_report_card(term_id: str = "",
                   current: CurrentUser = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    student = own_student(db, current)
    term = _resolve_report_term(db, current, student, term_id or None)
    return report_card_out(db, current, student, term)


@router.get("/report-cards/students/{student_id}")
def student_report_card(student_id: str, term_id: str = "",
                        current: CurrentUser = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    student = student_access(db, current, student_id)
    term = _resolve_report_term(db, current, student, term_id or None)
    return report_card_out(db, current, student, term)


# ------------------------------------------------------- dashboard helpers
def latest_result_summary(db: Session, current: CurrentUser,
                          student: Student) -> dict | None:
    """Latest term with published results: overall % + grade, or null."""
    term = _resolve_report_term(db, current, student, None)
    if term is None:
        return None
    card = report_card_out(db, current, student, term)
    if card["published_assessments"] == 0:
        return None
    return {
        "term_id": term.id,
        "term": term.name,
        "overall_percentage": card["overall_percentage"],
        "overall_grade": card["overall_grade"],
        "grade_bands_are_demo": card["grade_bands_are_demo"],
        "published_assessments": card["published_assessments"],
    }


def teacher_assessment_summary(db: Session, current: CurrentUser) -> dict:
    pairs = set(teacher_assignment_pairs(db, current.id))
    rows = [a for a in db.scalars(select(Assessment).where(
        Assessment.school_id == current.school_id)).all()
        if (a.section_id, a.subject_id) in pairs]
    return {status: sum(1 for a in rows if a.status == status)
            for status in ("draft", "submitted", "approved", "published")}


def admin_academic_counts(db: Session, school_id: str) -> dict:
    from app.models import Homework  # local to avoid cycle noise
    homework = db.scalars(select(Homework).where(
        Homework.school_id == school_id)).all()
    assessments = db.scalars(select(Assessment).where(
        Assessment.school_id == school_id)).all()
    return {
        "homework": {
            status: sum(1 for h in homework if h.status == status)
            for status in ("draft", "published", "archived")},
        "assessments": {
            status: sum(1 for a in assessments if a.status == status)
            for status in ("draft", "submitted", "approved", "published")},
        "assessments_awaiting_approval": sum(
            1 for a in assessments if a.status == "submitted"),
        "assessments_awaiting_publication": sum(
            1 for a in assessments if a.status == "approved"),
    }
