"""SQLAlchemy models for M2 (identity + admin core).

Every sensitive record carries school_id; UUID string primary keys;
created_at/updated_at on all tables; lifecycle status where relevant.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (Boolean, Date, DateTime, ForeignKey, Integer, String,
                        Text, UniqueConstraint)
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
NOTIFICATION_CATEGORIES = ("attendance_absence", "notice", "calendar", "system")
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
