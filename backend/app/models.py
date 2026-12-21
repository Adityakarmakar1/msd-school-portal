"""SQLAlchemy models for M2 (identity + admin core).

Every sensitive record carries school_id; UUID string primary keys;
created_at/updated_at on all tables; lifecycle status where relevant.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (Boolean, Date, DateTime, Float, ForeignKey, Integer,
                        String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.security import utcnow

ROLES = ("student", "guardian", "teacher", "school_admin", "principal", "accounts")
STAFF_ROLES = ("teacher", "school_admin", "principal", "accounts")


def _uuid() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class School(Base, TimestampMixin):
    __tablename__ = "schools"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(50), unique=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("school_id", "identifier",
                                       name="uq_user_identifier_per_school"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    identifier: Mapped[str] = mapped_column(String(200), index=True)
    display_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Null until the account is activated via an activation token.
    password_hash: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="pending_activation")  # pending_activation|active|disabled

    role_grants: Mapped[list["RoleGrant"]] = relationship(
        back_populates="user", cascade="all, delete-orphan")

    @property
    def roles(self) -> list[str]:
        return [g.role for g in sorted(self.role_grants, key=lambda g: g.created_at or utcnow())]


class RoleGrant(Base, TimestampMixin):
    __tablename__ = "role_grants"
    __table_args__ = (UniqueConstraint("user_id", "role", name="uq_role_per_user"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30), default="active")
    user: Mapped[User] = relationship(back_populates="role_grants")


class RefreshSession(Base, TimestampMixin):
    __tablename__ = "refresh_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    family_id: Mapped[str] = mapped_column(String(36), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    active_role: Mapped[str] = mapped_column(String(30))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class ActivationToken(Base, TimestampMixin):
    __tablename__ = "activation_tokens"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class Student(Base, TimestampMixin):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("school_id", "admission_no",
                                       name="uq_admission_per_school"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    admission_no: Mapped[str] = mapped_column(String(50), index=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class Guardian(Base, TimestampMixin):
    __tablename__ = "guardians"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class GuardianStudentLink(Base, TimestampMixin):
    __tablename__ = "guardian_student_links"
    __table_args__ = (UniqueConstraint("guardian_id", "student_id",
                                       name="uq_guardian_student_pair"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    guardian_id: Mapped[str] = mapped_column(ForeignKey("guardians.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    relationship: Mapped[str] = mapped_column(String(50), default="guardian")
    can_pay: Mapped[bool] = mapped_column(Boolean, default=False)
    can_pickup: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(30), default="active")  # active|inactive


class AcademicYear(Base, TimestampMixin):
    __tablename__ = "academic_years"
    __table_args__ = (UniqueConstraint("school_id", "name", name="uq_year_per_school"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    starts_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    ends_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(30), default="active")


class Term(Base, TimestampMixin):
    __tablename__ = "terms"
    __table_args__ = (UniqueConstraint("academic_year_id", "name",
                                       name="uq_term_per_year"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    academic_year_id: Mapped[str] = mapped_column(ForeignKey("academic_years.id"))
    name: Mapped[str] = mapped_column(String(50))
    starts_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    ends_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class Grade(Base, TimestampMixin):
    __tablename__ = "grades"
    __table_args__ = (UniqueConstraint("school_id", "name", name="uq_grade_per_school"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="active")


class Section(Base, TimestampMixin):
    __tablename__ = "sections"
    __table_args__ = (UniqueConstraint("grade_id", "name",
                                       name="uq_section_per_grade"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    grade_id: Mapped[str] = mapped_column(ForeignKey("grades.id"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class Subject(Base, TimestampMixin):
    __tablename__ = "subjects"
    __table_args__ = (UniqueConstraint("school_id", "name", name="uq_subject_per_school"),
                      UniqueConstraint("school_id", "code", name="uq_subject_code_per_school"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30), default="active")


class Enrollment(Base, TimestampMixin):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "section_id", "academic_year_id",
                                       name="uq_enrollment"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    section_id: Mapped[str] = mapped_column(ForeignKey("sections.id"), index=True)
    academic_year_id: Mapped[str | None] = mapped_column(
        ForeignKey("academic_years.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class StaffAssignment(Base, TimestampMixin):
    """TeacherClassSubject: a teacher assigned to a section for a subject."""
    __tablename__ = "staff_assignments"
    __table_args__ = (UniqueConstraint("teacher_user_id", "section_id", "subject_id",
                                       name="uq_teacher_section_subject"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    teacher_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    section_id: Mapped[str] = mapped_column(ForeignKey("sections.id"), index=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("subjects.id"))
    is_class_teacher: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(30), default="active")


class TimetableVersion(Base, TimestampMixin):
    __tablename__ = "timetable_versions"
    __table_args__ = (UniqueConstraint("school_id", "number",
                                       name="uq_timetable_version_number"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), default="draft")  # draft|published
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class Period(Base, TimestampMixin):
    __tablename__ = "timetable_periods"
    __table_args__ = (
        UniqueConstraint("version_id", "section_id", "day_of_week", "period_no",
                         name="uq_period_section_slot"),
        UniqueConstraint("version_id", "teacher_user_id", "day_of_week", "period_no",
                         name="uq_period_teacher_slot"),
        UniqueConstraint("version_id", "room", "day_of_week", "period_no",
                         name="uq_period_room_slot"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("timetable_versions.id"), index=True)
    section_id: Mapped[str] = mapped_column(ForeignKey("sections.id"), index=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("subjects.id"))
    teacher_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    day_of_week: Mapped[int] = mapped_column(Integer)  # 1=Mon .. 6=Sat
    period_no: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[str] = mapped_column(String(5))  # "HH:MM"
    end_time: Mapped[str] = mapped_column(String(5))
    room: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class AuditEvent(Base, TimestampMixin):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    actor_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True)
    actor_label: Mapped[str] = mapped_column(String(200), default="")
    action: Mapped[str] = mapped_column(String(100), index=True)
    target_type: Mapped[str] = mapped_column(String(100), default="")
    target_id: Mapped[str] = mapped_column(String(100), default="")
    meta: Mapped[str] = mapped_column("metadata", Text, default="{}")
    request_id: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(30), default="recorded")


# --------------------------------------------------------------------- M3
# Attendance, in-app notifications, notices, calendar (M3 step 1 backend).
# Push/SMS are NOT implemented: notifications are in-app records with
# delivery_status="push_disabled" until the school approves a provider.

ATTENDANCE_STATUSES = ("present", "absent", "late", "leave")
ATTENDANCE_SESSION_STATUSES = ("draft", "submitted", "locked")
NOTIFICATION_CATEGORIES = ("attendance_absence", "notice", "calendar", "system",
                           "homework", "result", "fee")
AUDIENCE_TYPES = ("whole_school", "grade", "section", "role")
# audience_ref for audience_type="role": one of ROLES, or "staff" for
# teacher+school_admin+principal+accounts.
AUDIENCE_ROLES = ROLES + ("staff",)


class AttendanceSession(Base, TimestampMixin):
    """One attendance register per section per date.

    Lifecycle: draft -> submitted -> locked. Admin may unlock
    (locked -> submitted, submitted -> draft) with a reason, and may
    correct records after submit/lock; both are audited. There is no
    school-approved auto-lock window yet: locking is manual by
    school_admin unless ATTENDANCE_LOCK_AFTER_HOURS is configured > 0
    (see app.core.config; labelled default, policy undecided in PRD).
    """
    __tablename__ = "attendance_sessions"
    __table_args__ = (UniqueConstraint(
        "school_id", "section_id", "session_date",
        name="uq_attendance_session_section_date"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    section_id: Mapped[str] = mapped_column(ForeignKey("sections.id"), index=True)
    session_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    created_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    submitted_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    locked_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class AttendanceRecord(Base, TimestampMixin):
    __tablename__ = "attendance_records"
    __table_args__ = (UniqueConstraint(
        "session_id", "student_id", name="uq_attendance_record_per_student"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("attendance_sessions.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    status: Mapped[str] = mapped_column(String(30))  # ATTENDANCE_STATUSES
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    marked_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)


class Notification(Base, TimestampMixin):
    """In-app inbox record. Push delivery is a disabled, labelled adapter:
    delivery_status stays "push_disabled"; nothing pretends a push was sent.
    dedupe_key makes re-submits/re-publishes idempotent per recipient.
    """
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint(
        "user_id", "dedupe_key", name="uq_notification_dedupe_per_user"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    category: Mapped[str] = mapped_column(String(50), index=True)
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    related_type: Mapped[str] = mapped_column(String(50), default="")
    related_id: Mapped[str] = mapped_column(String(100), default="")
    student_id: Mapped[str | None] = mapped_column(
        ForeignKey("students.id"), nullable=True, index=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    delivery_status: Mapped[str] = mapped_column(
        String(30), default="push_disabled")
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class Notice(Base, TimestampMixin):
    """Audience-scoped notice. audience_ref holds a grade id, section id or
    role name depending on audience_type; null for whole_school.
    status draft|published; a future publish_at means scheduled (not yet
    visible in inboxes); expires_at removes it from inboxes.
    """
    __tablename__ = "notices"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    author_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(50), default="general")
    audience_type: Mapped[str] = mapped_column(String(30), default="whole_school")
    audience_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_ack: Mapped[bool] = mapped_column(Boolean, default=False)
    publish_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class NoticeRead(Base, TimestampMixin):
    __tablename__ = "notice_reads"
    __table_args__ = (UniqueConstraint(
        "notice_id", "user_id", name="uq_notice_read_per_user"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    notice_id: Mapped[str] = mapped_column(ForeignKey("notices.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class CalendarEvent(Base, TimestampMixin):
    """Audience-scoped calendar event (same audience rules as Notice).
    status draft|published; only school_admin writes, principal reads.
    """
    __tablename__ = "calendar_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    author_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="event")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    all_day: Mapped[bool] = mapped_column(Boolean, default=False)
    location: Mapped[str | None] = mapped_column(String(300), nullable=True)
    audience_type: Mapped[str] = mapped_column(String(30), default="whole_school")
    audience_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="published")


# --------------------------------------------------------------------- M4
# Homework, assessments/marks, report cards (M4 step 1 backend).
# No file storage exists yet: homework attachments are a labelled disabled
# placeholder in API output, never a fake upload. Grading scheme is
# configurable data (GradeBand rows); seeded bands/types are demo-labelled
# (is_demo=True) until the school confirms its policy (PRD section 16).

HOMEWORK_STATUSES = ("draft", "published", "archived")
HOMEWORK_SUBMISSION_TYPES = ("offline", "text")
HOMEWORK_STUDENT_STATUSES = ("pending", "done")
ASSESSMENT_STATUSES = ("draft", "submitted", "approved", "published")
MARK_STATES = ("present", "absent", "exempt")


class Homework(Base, TimestampMixin):
    """Teacher homework for one section+subject (PRD TCH-05 / STU-04).

    Lifecycle: draft -> published -> archived (archive, never hard-delete
    once published). submission_type offline = student marks done;
    text = student submits text in-app. File upload is NOT implemented
    (no object storage): the API reports attachments as disabled.
    """
    __tablename__ = "homework"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    section_id: Mapped[str] = mapped_column(ForeignKey("sections.id"), index=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("subjects.id"), index=True)
    teacher_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[date] = mapped_column(Date, index=True)
    submission_type: Mapped[str] = mapped_column(String(20), default="offline")
    status: Mapped[str] = mapped_column(String(30), default="draft")
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class HomeworkStudentStatus(Base, TimestampMixin):
    """Per-student completion. No row = pending. Text submissions keep the
    latest text + version count; done_at/submitted_at are server stamps."""
    __tablename__ = "homework_student_statuses"
    __table_args__ = (UniqueConstraint(
        "homework_id", "student_id", name="uq_homework_status_per_student"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    homework_id: Mapped[str] = mapped_column(ForeignKey("homework.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    submission_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    submission_version: Mapped[int] = mapped_column(Integer, default=0)
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    done_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class AssessmentType(Base, TimestampMixin):
    """Configurable assessment kind (unit test, term exam, ...).

    Seeded rows are demo-labelled; admin manages the real list. No
    weighting policy is implied (PRD section 16: unconfirmed).
    """
    __tablename__ = "assessment_types"
    __table_args__ = (UniqueConstraint(
        "school_id", "code", name="uq_assessment_type_code_per_school"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(30), default="active")


class GradeBand(Base, TimestampMixin):
    """Configurable grade band over percentage (inclusive bounds).

    Seeded bands are DEMO ONLY (is_demo=True): the school has not
    confirmed a grading scheme (PRD section 16), so report cards label
    demo bands explicitly until admin replaces them.
    """
    __tablename__ = "grade_bands"
    __table_args__ = (UniqueConstraint(
        "school_id", "grade_label", name="uq_grade_band_label_per_school"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    grade_label: Mapped[str] = mapped_column(String(20))
    min_percentage: Mapped[float] = mapped_column(Float)
    max_percentage: Mapped[float] = mapped_column(Float)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(30), default="active")


class Assessment(Base, TimestampMixin):
    """One assessment for a section+subject in a term (PRD TCH-07/ADM-05).

    Workflow: draft -> submitted -> approved -> published. Publication
    writes an immutable ResultPublication snapshot; corrections after
    publication create a NEW snapshot version (admin only, reason +
    audit). Students/guardians only ever read the latest snapshot.
    Principal stays read-only (M2/M3 convention); school_admin approves
    and publishes - see docs/M4_API_CONTRACT.md decision note.
    """
    __tablename__ = "assessments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    section_id: Mapped[str] = mapped_column(ForeignKey("sections.id"), index=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("subjects.id"), index=True)
    term_id: Mapped[str | None] = mapped_column(
        ForeignKey("terms.id"), nullable=True, index=True)
    assessment_type_id: Mapped[str] = mapped_column(
        ForeignKey("assessment_types.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    max_marks: Mapped[float] = mapped_column(Float)
    assessment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    submitted_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    approved_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    published_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    return_remarks: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    # Latest publication snapshot version (0 = never published).
    publication_version: Mapped[int] = mapped_column(Integer, default=0)


class MarkEntry(Base, TimestampMixin):
    """Working marks row (draft entry; after publication it mirrors the
    latest snapshot and can only change via admin correction).

    state absent/exempt is distinct from a scored 0: marks_obtained is
    null for absent/exempt and excluded from report-card denominators.
    """
    __tablename__ = "mark_entries"
    __table_args__ = (UniqueConstraint(
        "assessment_id", "student_id", name="uq_mark_entry_per_student"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    assessment_id: Mapped[str] = mapped_column(
        ForeignKey("assessments.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    state: Mapped[str] = mapped_column(String(20), default="present")
    marks_obtained: Mapped[float | None] = mapped_column(Float, nullable=True)
    entered_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)


class ResultPublication(Base, TimestampMixin):
    """Immutable publication snapshot header (one per version)."""
    __tablename__ = "result_publications"
    __table_args__ = (UniqueConstraint(
        "assessment_id", "version", name="uq_publication_version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    assessment_id: Mapped[str] = mapped_column(
        ForeignKey("assessments.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    published_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow)
    is_correction: Mapped[bool] = mapped_column(Boolean, default=False)
    correction_reason: Mapped[str | None] = mapped_column(
        String(1000), nullable=True)


class PublishedMark(Base, TimestampMixin):
    """One student's mark inside a publication snapshot. Never updated."""
    __tablename__ = "published_marks"
    __table_args__ = (UniqueConstraint(
        "publication_id", "student_id", name="uq_published_mark_per_student"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    publication_id: Mapped[str] = mapped_column(
        ForeignKey("result_publications.id"), index=True)
    assessment_id: Mapped[str] = mapped_column(
        ForeignKey("assessments.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    state: Mapped[str] = mapped_column(String(20), default="present")
    marks_obtained: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_marks: Mapped[float] = mapped_column(Float)


# --------------------------------------------------------------------- M5
# Finance: fee heads/structures, concessions, invoices, payments ledger,
# receipts, online-payment webhook scaffold (M5 step 1 backend).
# Money is ALWAYS integer paise (INR); floats never touch amounts.
# There is NO real payment gateway: online initiation is a disabled,
# labelled adapter; settlement can only come from a signature-verified
# webhook (PAYMENT_WEBHOOK_SECRET) or staff-recorded manual payment.
# Seeded amounts/structures are demo-labelled (is_demo=True): the school
# fee policy is unconfirmed (PRD section 16).

FEE_STRUCTURE_STATUSES = ("active", "inactive", "superseded")
INVOICE_STATUSES = ("unpaid", "partially_paid", "paid", "waived", "cancelled")
INVOICE_LINE_KINDS = ("fee", "concession")
CONCESSION_TYPES = ("fixed", "percentage")
CONCESSION_STATUSES = ("active", "applied", "revoked")
PAYMENT_CHANNELS = ("manual", "online")
PAYMENT_MODES = ("cash", "cheque", "upi_office", "bank_transfer", "online")
MANUAL_PAYMENT_MODES = ("cash", "cheque", "upi_office", "bank_transfer")
PAYMENT_STATUSES = ("pending", "recorded", "reversed", "failed")
WEBHOOK_EVENT_STATUSES = ("processed", "rejected")


class FeeHead(Base, TimestampMixin):
    """Configurable fee head (tuition, transport, ...). Seeded heads are
    demo-labelled; admin/accounts manage the real list."""
    __tablename__ = "fee_heads"
    __table_args__ = (UniqueConstraint(
        "school_id", "code", name="uq_fee_head_code_per_school"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(30), default="active")


class FeeStructure(Base, TimestampMixin):
    """Fee structure for one grade + term, versioned.

    Creating a structure for a grade+term that already has an active one
    supersedes it (version = previous max + 1); invoices keep pointing at
    the exact version they were generated from and snapshot its amounts,
    so later structure changes never rewrite issued invoices. Late fee is
    OFF unless configured here (flat amount + grace days); no late-fee
    policy is implied by the seed (demo-labelled where enabled).
    """
    __tablename__ = "fee_structures"
    __table_args__ = (UniqueConstraint(
        "school_id", "grade_id", "term_id", "version",
        name="uq_fee_structure_version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    grade_id: Mapped[str] = mapped_column(ForeignKey("grades.id"), index=True)
    term_id: Mapped[str] = mapped_column(ForeignKey("terms.id"), index=True)
    academic_year_id: Mapped[str | None] = mapped_column(
        ForeignKey("academic_years.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    due_date: Mapped[date] = mapped_column(Date)
    late_fee_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    late_fee_amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    late_fee_grace_days: Mapped[int] = mapped_column(Integer, default=0)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(30), default="active")
    created_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)


class FeeStructureItem(Base, TimestampMixin):
    __tablename__ = "fee_structure_items"
    __table_args__ = (UniqueConstraint(
        "fee_structure_id", "fee_head_id", name="uq_fee_structure_item_head"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    fee_structure_id: Mapped[str] = mapped_column(
        ForeignKey("fee_structures.id"), index=True)
    fee_head_id: Mapped[str] = mapped_column(ForeignKey("fee_heads.id"), index=True)
    amount_paise: Mapped[int] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class FeeConcession(Base, TimestampMixin):
    """Per-student concession/discount (admin/accounts, reason + audit).

    fixed: amount_paise off. percentage: percent_bps (basis points,
    10000 = 100%) off the invoice subtotal (or off one fee head's line
    when fee_head_id is set), rounded half-up to whole paise.
    Lifecycle: active (awaiting invoice generation) -> applied (snapshot
    on an invoice) -> revoked (effect removed from an open invoice).
    term_id null = applies to the next generated invoice any term.
    """
    __tablename__ = "fee_concessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    term_id: Mapped[str | None] = mapped_column(
        ForeignKey("terms.id"), nullable=True, index=True)
    fee_head_id: Mapped[str | None] = mapped_column(
        ForeignKey("fee_heads.id"), nullable=True)
    concession_type: Mapped[str] = mapped_column(String(20), default="fixed")
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    percent_bps: Mapped[int] = mapped_column(Integer, default=0)
    applied_amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    reason: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(30), default="active")
    applied_invoice_id: Mapped[str | None] = mapped_column(
        ForeignKey("fee_invoices.id"), nullable=True, index=True)
    created_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    revoked_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class FeeInvoice(Base, TimestampMixin):
    """One student's invoice for a term, generated from a structure version.

    Amounts are integer paise snapshots: subtotal (fee lines) minus
    concessions plus any assessed late fee = total. paid_paise is
    recomputed from recorded (non-reversed) payments on every change.
    status unpaid|partially_paid|paid is derived from balance;
    waived/cancelled are explicit staff actions with reason + audit.
    Overdue is derived (open + balance > 0 + due_date before school
    today), never stored. Unique (student, term, structure) makes
    regeneration from the same structure version idempotent.
    """
    __tablename__ = "fee_invoices"
    __table_args__ = (UniqueConstraint(
        "student_id", "term_id", "fee_structure_id",
        name="uq_invoice_student_term_structure"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    term_id: Mapped[str] = mapped_column(ForeignKey("terms.id"), index=True)
    academic_year_id: Mapped[str | None] = mapped_column(
        ForeignKey("academic_years.id"), nullable=True)
    fee_structure_id: Mapped[str] = mapped_column(
        ForeignKey("fee_structures.id"), index=True)
    structure_version: Mapped[int] = mapped_column(Integer, default=1)
    invoice_number: Mapped[str] = mapped_column(String(50), index=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    due_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(30), default="unpaid")
    subtotal_paise: Mapped[int] = mapped_column(Integer, default=0)
    concession_paise: Mapped[int] = mapped_column(Integer, default=0)
    late_fee_paise: Mapped[int] = mapped_column(Integer, default=0)
    total_paise: Mapped[int] = mapped_column(Integer, default=0)
    paid_paise: Mapped[int] = mapped_column(Integer, default=0)
    waived_paise: Mapped[int] = mapped_column(Integer, default=0)
    # Late-fee config snapshot from the structure at generation time.
    late_fee_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    late_fee_amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    late_fee_grace_days: Mapped[int] = mapped_column(Integer, default=0)
    late_fee_assessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    generated_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    waived_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    waived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    waive_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    cancelled_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class FeeInvoiceLine(Base, TimestampMixin):
    """Snapshot line: fee-head label + amount frozen at generation.
    Concession lines carry a negative amount and link the concession."""
    __tablename__ = "fee_invoice_lines"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    invoice_id: Mapped[str] = mapped_column(
        ForeignKey("fee_invoices.id"), index=True)
    fee_head_id: Mapped[str | None] = mapped_column(
        ForeignKey("fee_heads.id"), nullable=True)
    concession_id: Mapped[str | None] = mapped_column(
        ForeignKey("fee_concessions.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(20), default="fee")
    label: Mapped[str] = mapped_column(String(200))
    amount_paise: Mapped[int] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class FeePayment(Base, TimestampMixin):
    """Payments ledger entry allocated to exactly one invoice.

    Manual payments are recorded by accounts/admin (cash/cheque/
    UPI-at-office/bank transfer) and settle immediately. Online payments
    start pending and can ONLY settle via a signature-verified webhook
    (never a client callback/redirect). idempotency_key is unique per
    school: replaying the same key returns the original entry.
    Reversal never deletes: status flips to reversed with reason + audit
    and the invoice balance is recomputed.
    """
    __tablename__ = "fee_payments"
    __table_args__ = (UniqueConstraint(
        "school_id", "idempotency_key", name="uq_payment_idempotency_per_school"),
        UniqueConstraint("school_id", "provider_transaction_id",
                         name="uq_payment_provider_txn_per_school"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    invoice_id: Mapped[str] = mapped_column(
        ForeignKey("fee_invoices.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    academic_year_id: Mapped[str | None] = mapped_column(
        ForeignKey("academic_years.id"), nullable=True)
    amount_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    channel: Mapped[str] = mapped_column(String(20), default="manual")
    mode: Mapped[str] = mapped_column(String(30), default="cash")
    reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(200), index=True)
    status: Mapped[str] = mapped_column(String(30), default="recorded")
    paid_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    recorded_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    provider_order_id: Mapped[str | None] = mapped_column(
        String(200), nullable=True, index=True)
    provider_transaction_id: Mapped[str | None] = mapped_column(
        String(200), nullable=True)
    reversed_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True)
    reversed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    reversal_reason: Mapped[str | None] = mapped_column(
        String(1000), nullable=True)


class FeeReceiptCounter(Base, TimestampMixin):
    """Sequential receipt/invoice numbering per school + academic year."""
    __tablename__ = "fee_receipt_counters"
    __table_args__ = (UniqueConstraint(
        "school_id", "academic_year_id", "kind",
        name="uq_fee_counter_per_year_kind"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    academic_year_id: Mapped[str | None] = mapped_column(
        ForeignKey("academic_years.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(20), default="receipt")
    next_number: Mapped[int] = mapped_column(Integer, default=1)


class FeeReceipt(Base, TimestampMixin):
    """Immutable receipt snapshot issued when a payment settles.
    Reversal does not delete or renumber it; the receipt view shows the
    payment's current status so a reversed receipt is visibly void."""
    __tablename__ = "fee_receipts"
    __table_args__ = (UniqueConstraint(
        "school_id", "receipt_number", name="uq_receipt_number_per_school"),
        UniqueConstraint("payment_id", name="uq_receipt_per_payment"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id"), index=True)
    payment_id: Mapped[str] = mapped_column(
        ForeignKey("fee_payments.id"), index=True)
    invoice_id: Mapped[str] = mapped_column(
        ForeignKey("fee_invoices.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    academic_year_id: Mapped[str | None] = mapped_column(
        ForeignKey("academic_years.id"), nullable=True)
    receipt_number: Mapped[str] = mapped_column(String(50), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    amount_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    mode: Mapped[str] = mapped_column(String(30))
    reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    student_name: Mapped[str] = mapped_column(String(200), default="")
    admission_no: Mapped[str] = mapped_column(String(50), default="")
    invoice_number: Mapped[str] = mapped_column(String(50), default="")
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow)


class PaymentWebhookEvent(Base, TimestampMixin):
    """Verified webhook deliveries, deduped by provider event id so a
    duplicate delivery allocates once and issues one receipt."""
    __tablename__ = "payment_webhook_events"
    __table_args__ = (UniqueConstraint(
        "provider_event_id", name="uq_webhook_event_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    school_id: Mapped[str | None] = mapped_column(
        ForeignKey("schools.id"), nullable=True, index=True)
    provider_event_id: Mapped[str] = mapped_column(String(200), index=True)
    event_type: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(30), default="processed")
    payment_id: Mapped[str | None] = mapped_column(
        ForeignKey("fee_payments.id"), nullable=True)
    payload_hash: Mapped[str] = mapped_column(String(64), default="")
    detail: Mapped[str] = mapped_column(String(500), default="")
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow)
