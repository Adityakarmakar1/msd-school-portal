"""Notices (PRD ADM-07 / COMMON-02).

- school_admin creates/publishes for any audience (whole school, grade,
  section, role). Teacher may create/publish ONLY for a section they are
  assigned to (authorized-staff reading of ADM-07, enforced strictly:
  other audience types 403, unassigned section 404). Principal is
  read-only; student/guardian/accounts cannot author.
- Inbox resolves audience against the caller's active role, enrollments
  and active guardian links. Expired and not-yet-due (scheduled) notices
  are excluded from the inbox. Per-user read/acknowledge state.
- Publishing a live notice creates in-app notifications for the primary
  audience (push_disabled; no push provider). Scheduled notices become
  visible at publish_at but generate no notification then — there is no
  scheduler yet (labelled gap).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import (CurrentUser, get_current_user, require_admin_read)
from app.core.errors import ApiError, conflict, forbidden, not_found
from app.core.security import as_aware, utcnow
from app.models import Notice, NoticeRead
from app.modules.audit import record_audit
from app.modules.notifications import create_notification
from app.modules.scope import (audience_recipient_user_ids,
                               audience_visible, notice_is_live, notice_out,
                               notice_reads_map, teacher_assigned,
                               unread_notice_count, validate_audience,
                               visible_notices)
from app.schemas import NoticeIn, NoticePatchIn

router = APIRouter(tags=["notices"])


def _check_author_scope(db: Session, current: CurrentUser,
                        audience_type: str, audience_ref: str | None) -> str | None:
    """Validate audience + author permission; returns normalised ref."""
    if current.active_role == "school_admin":
        return validate_audience(db, current.school_id, audience_type,
                                 audience_ref)
    if current.active_role == "teacher":
        if audience_type != "section":
            raise forbidden(
                "Teachers may only publish notices to their assigned sections.")
        ref = validate_audience(db, current.school_id, audience_type,
                                audience_ref)
        if not teacher_assigned(db, current.id, ref):
            raise not_found()
        return ref
    raise forbidden("You cannot author notices.")


def _publish(db: Session, current: CurrentUser, notice: Notice,
             request: Request) -> int:
    """draft -> published (idempotent). Returns notifications created."""
    if notice.status == "published":
        return 0
    now = utcnow()
    notice.status = "published"
    notice.published_at = now
    if notice.publish_at is None:
        notice.publish_at = now
    created = 0
    if notice_is_live(notice, now):
        for user_id in audience_recipient_user_ids(
                db, notice.school_id, notice.audience_type,
                notice.audience_ref, exclude_user_id=notice.author_user_id):
            if create_notification(
                    db, school_id=notice.school_id, user_id=user_id,
                    category="notice", title=notice.title,
                    body=notice.body[:500], related_type="notice",
                    related_id=notice.id,
                    dedupe_key=f"notice:{notice.id}") is not None:
                created += 1
    record_audit(db, current, "notice.publish", "notice", notice.id,
                 {"audience_type": notice.audience_type,
                  "audience_ref": notice.audience_ref,
                  "notifications_created": created,
                  "scheduled": not notice_is_live(notice, now)}, request)
    return created


def _get_notice(db: Session, current: CurrentUser, notice_id: str) -> Notice:
    notice = db.get(Notice, notice_id)
    if notice is None or notice.school_id != current.school_id:
        raise not_found()
    return notice


def _can_read(db: Session, current: CurrentUser, notice: Notice) -> bool:
    if current.active_role in ("school_admin", "principal"):
        return True
    if notice.author_user_id == current.id:
        return True
    if notice.status != "published":
        return False
    if notice.publish_at is not None and as_aware(notice.publish_at) > utcnow():
        return False  # scheduled: not visible to audience yet
    return audience_visible(db, current, notice.audience_type,
                            notice.audience_ref)


def _out(db: Session, current: CurrentUser, notice: Notice) -> dict:
    read = notice_reads_map(db, current.id, [notice.id]).get(notice.id)
    return notice_out(db, notice, read)


@router.get("/notices")
def notice_inbox(unread: bool = False, category: str = "",
                 current: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    notices = visible_notices(db, current)
    if category:
        notices = [n for n in notices if n.category == category]
    reads = notice_reads_map(db, current.id, [n.id for n in notices])
    out = [notice_out(db, n, reads.get(n.id)) for n in notices]
    if unread:
        out = [n for n in out if not n["is_read"]]
    return {"notices": out,
            "unread_count": unread_notice_count(db, current)}


@router.get("/notices/authored")
def authored_notices(current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    if current.active_role not in ("school_admin", "teacher"):
        raise forbidden("You cannot author notices.")
    rows = db.scalars(select(Notice).where(
        Notice.school_id == current.school_id,
        Notice.author_user_id == current.id)
        .order_by(Notice.created_at.desc())).all()
    return {"notices": [_out(db, current, n) for n in rows]}


@router.get("/admin/notices")
def admin_notices(status: str = "",
                  current: CurrentUser = Depends(require_admin_read),
                  db: Session = Depends(get_db)):
    """All notices incl. drafts/scheduled/expired (admin + principal)."""
    query = select(Notice).where(Notice.school_id == current.school_id)
    if status:
        query = query.where(Notice.status == status)
    rows = db.scalars(query.order_by(Notice.created_at.desc())).all()
    reads = notice_reads_map(db, current.id, [n.id for n in rows])
    return {"notices": [notice_out(db, n, reads.get(n.id)) for n in rows]}


@router.post("/notices", status_code=201)
def create_notice(payload: NoticeIn, request: Request,
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    ref = _check_author_scope(db, current, payload.audience_type,
                              payload.audience_ref)
    if (payload.expires_at is not None and payload.publish_at is not None
            and as_aware(payload.expires_at) <= as_aware(payload.publish_at)):
        raise ApiError(422, "validation_error",
                       "expires_at must be after publish_at.",
                       {"expires_at": ["must be after publish_at"]})
    notice = Notice(
        school_id=current.school_id, author_user_id=current.id,
        title=payload.title.strip(), body=payload.body,
        category=payload.category, audience_type=payload.audience_type,
        audience_ref=ref, status="draft", pinned=payload.pinned,
        requires_ack=payload.requires_ack, publish_at=payload.publish_at,
        expires_at=payload.expires_at)
    db.add(notice)
    db.flush()
    record_audit(db, current, "notice.create", "notice", notice.id,
                 {"audience_type": notice.audience_type,
                  "audience_ref": ref}, request)
    if payload.publish:
        _publish(db, current, notice, request)
    db.commit()
    return _out(db, current, notice)


@router.get("/notices/{notice_id}")
def get_notice(notice_id: str,
               current: CurrentUser = Depends(get_current_user),
               db: Session = Depends(get_db)):
    notice = _get_notice(db, current, notice_id)
    if not _can_read(db, current, notice):
        raise not_found()
    return _out(db, current, notice)


@router.patch("/notices/{notice_id}")
def patch_notice(notice_id: str, payload: NoticePatchIn, request: Request,
                 current: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    notice = _get_notice(db, current, notice_id)
    if current.active_role == "school_admin":
        pass
    elif (current.active_role == "teacher"
          and notice.author_user_id == current.id):
        pass
    else:
        raise not_found() if current.active_role == "teacher" else forbidden()
    if notice.status != "draft":
        raise conflict("Only draft notices can be edited.")
    data = payload.model_dump(exclude_unset=True)
    audience_type = data.get("audience_type", notice.audience_type)
    audience_ref = data.get("audience_ref", notice.audience_ref)
    notice.audience_ref = _check_author_scope(
        db, current, audience_type, audience_ref)
    notice.audience_type = audience_type
    for field in ("title", "body", "category", "pinned", "requires_ack",
                  "publish_at", "expires_at"):
        if field in data and data[field] is not None:
            setattr(notice, field, data[field])
    record_audit(db, current, "notice.update", "notice", notice.id, {}, request)
    db.commit()
    return _out(db, current, notice)


@router.delete("/notices/{notice_id}", status_code=204)
def delete_notice(notice_id: str, request: Request,
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    notice = _get_notice(db, current, notice_id)
    if not (current.active_role == "school_admin"
            or (current.active_role == "teacher"
                and notice.author_user_id == current.id)):
        raise not_found() if current.active_role == "teacher" else forbidden()
    if notice.status != "draft":
        raise conflict("Only draft notices can be deleted.")
    record_audit(db, current, "notice.delete", "notice", notice.id, {}, request)
    db.delete(notice)
    db.commit()
    return Response(status_code=204)


@router.post("/notices/{notice_id}/publish")
def publish_notice(notice_id: str, request: Request,
                   current: CurrentUser = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    notice = _get_notice(db, current, notice_id)
    if current.active_role == "school_admin":
        pass
    elif (current.active_role == "teacher"
          and notice.author_user_id == current.id):
        _check_author_scope(db, current, notice.audience_type,
                            notice.audience_ref)
    else:
        raise not_found() if current.active_role == "teacher" else forbidden()
    _publish(db, current, notice, request)  # idempotent re-publish
    db.commit()
    return _out(db, current, notice)


def _mark(db: Session, current: CurrentUser, notice_id: str,
          acknowledge: bool) -> dict:
    notice = _get_notice(db, current, notice_id)
    if not notice_is_live(notice) or not _can_read(db, current, notice):
        raise not_found()
    read = db.scalar(select(NoticeRead).where(
        NoticeRead.notice_id == notice.id,
        NoticeRead.user_id == current.id))
    now = utcnow()
    if read is None:
        read = NoticeRead(school_id=current.school_id, notice_id=notice.id,
                          user_id=current.id)
        db.add(read)
    if read.read_at is None:
        read.read_at = now
    if acknowledge and read.acknowledged_at is None:
        read.acknowledged_at = now
    db.commit()
    return notice_out(db, notice, read)


@router.post("/notices/{notice_id}/read")
def mark_notice_read(notice_id: str,
                     current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    return _mark(db, current, notice_id, acknowledge=False)


@router.post("/notices/{notice_id}/ack")
def acknowledge_notice(notice_id: str,
                       current: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Explicit acknowledgement (also marks read). Meaningful when
    requires_ack=true; allowed regardless, never treated as consent."""
    return _mark(db, current, notice_id, acknowledge=True)
