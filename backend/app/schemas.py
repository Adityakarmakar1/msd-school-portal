"""Pydantic v2 request schemas (responses are plain dicts per contract)."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class LoginIn(BaseModel):
    identifier: str = Field(min_length=1)
    password: str = Field(min_length=1)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1)


class LogoutIn(BaseModel):
    refresh_token: str = Field(min_length=1)


class ActivateIn(BaseModel):
    token: str = Field(min_length=1)
    password: str = Field(min_length=8)


class SwitchRoleIn(BaseModel):
    role: str = Field(min_length=1)


class PersonIn(BaseModel):
    kind: str = Field(pattern="^(student|guardian|staff)$")
    display_name: str = Field(min_length=1)
    identifier: str = Field(min_length=1)
    email: str | None = None
    phone: str | None = None
    admission_no: str | None = None
    section_id: str | None = None
    roles: list[str] | None = None


class StudentCreateIn(BaseModel):
    kind: str = "student"
    display_name: str = Field(min_length=1)
    identifier: str = Field(min_length=1)
    email: str | None = None
    phone: str | None = None
    admission_no: str | None = None
    section_id: str | None = None
    roles: list[str] | None = None


class StudentPatchIn(BaseModel):
    display_name: str | None = None
    admission_no: str | None = None
    status: str | None = None
    section_id: str | None = None
    email: str | None = None
    phone: str | None = None


class GuardianLinkIn(BaseModel):
    guardian_id: str
    student_id: str
    relationship: str = "guardian"
    can_pay: bool = False
    can_pickup: bool = False


class GuardianLinkPatchIn(BaseModel):
    status: str | None = Field(default=None, pattern="^(active|inactive)$")
    can_pay: bool | None = None
    can_pickup: bool | None = None
    relationship: str | None = None


class ImportIn(BaseModel):
    csv_text: str = Field(min_length=1)


class AcademicYearIn(BaseModel):
    name: str = Field(min_length=1)
    starts_on: date | None = None
    ends_on: date | None = None
    is_current: bool = False


class AcademicYearPatchIn(BaseModel):
    name: str | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    is_current: bool | None = None


class TermIn(BaseModel):
    academic_year_id: str
    name: str = Field(min_length=1)
    starts_on: date | None = None
    ends_on: date | None = None


class TermPatchIn(BaseModel):
    academic_year_id: str | None = None
    name: str | None = None
    starts_on: date | None = None
    ends_on: date | None = None


class GradeIn(BaseModel):
    name: str = Field(min_length=1)
    sort_order: int = 0


class GradePatchIn(BaseModel):
    name: str | None = None
    sort_order: int | None = None


class SectionIn(BaseModel):
    grade_id: str
    name: str = Field(min_length=1)
    capacity: int | None = None


class SectionPatchIn(BaseModel):
    grade_id: str | None = None
    name: str | None = None
    capacity: int | None = None


class SubjectIn(BaseModel):
    name: str = Field(min_length=1)
    code: str = Field(min_length=1)


class SubjectPatchIn(BaseModel):
    name: str | None = None
    code: str | None = None


class TeacherAssignmentIn(BaseModel):
    teacher_user_id: str
    section_id: str
    subject_id: str
    is_class_teacher: bool = False


class PeriodIn(BaseModel):
    section_id: str
    subject_id: str
    teacher_user_id: str
    day_of_week: int = Field(ge=1, le=6)
    period_no: int = Field(ge=1, le=12)
    start_time: str
    end_time: str
    room: str | None = None

    @field_validator("start_time", "end_time")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        parts = v.split(":")
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            raise ValueError("time must be HH:MM")
        h, m = int(parts[0]), int(parts[1])
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError("time must be HH:MM")
        return f"{h:02d}:{m:02d}"


# --------------------------------------------------------------------- M3


class AttendanceSessionIn(BaseModel):
    section_id: str
    date: date


class AttendanceMarkIn(BaseModel):
    student_id: str
    status: str = Field(pattern="^(present|absent|late|leave)$")
    note: str | None = Field(default=None, max_length=500)


class AttendanceMarksIn(BaseModel):
    """Bulk upsert. With mark_all_present=true every enrolled student is
    first set present, then `marks` are applied as exceptions."""
    marks: list[AttendanceMarkIn] = []
    mark_all_present: bool = False


class AttendanceCorrectionIn(BaseModel):
    reason: str = Field(min_length=1)
    marks: list[AttendanceMarkIn] = Field(min_length=1)


class AttendanceUnlockIn(BaseModel):
    reason: str = Field(min_length=1)


class NoticeIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    body: str = ""
    category: str = Field(default="general", min_length=1, max_length=50)
    audience_type: str = Field(
        default="whole_school",
        pattern="^(whole_school|grade|section|role)$")
    audience_ref: str | None = None
    pinned: bool = False
    requires_ack: bool = False
    publish_at: datetime | None = None
    expires_at: datetime | None = None
    # Create directly as published (same scope rules as publish endpoint).
    publish: bool = False


class NoticePatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    body: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=50)
    audience_type: str | None = Field(
        default=None, pattern="^(whole_school|grade|section|role)$")
    audience_ref: str | None = None
    pinned: bool | None = None
    requires_ack: bool | None = None
    publish_at: datetime | None = None
    expires_at: datetime | None = None


class CalendarEventIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    category: str = Field(default="event", min_length=1, max_length=50)
    starts_at: datetime
    ends_at: datetime
    all_day: bool = False
    location: str | None = Field(default=None, max_length=300)
    audience_type: str = Field(
        default="whole_school",
        pattern="^(whole_school|grade|section|role)$")
    audience_ref: str | None = None
    status: str = Field(default="published", pattern="^(draft|published)$")


class CalendarEventPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=50)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    all_day: bool | None = None
    location: str | None = Field(default=None, max_length=300)
    audience_type: str | None = Field(
        default=None, pattern="^(whole_school|grade|section|role)$")
    audience_ref: str | None = None
    status: str | None = Field(default=None, pattern="^(draft|published)$")


# --------------------------------------------------------------------- M4


class HomeworkIn(BaseModel):
    section_id: str
    subject_id: str
    title: str = Field(min_length=1, max_length=300)
    description: str = ""
    due_date: date
    submission_type: str = Field(default="offline",
                                 pattern="^(offline|text)$")
    # Create directly as published (same scope rules as publish endpoint).
    publish: bool = False


class HomeworkPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    due_date: date | None = None
    submission_type: str | None = Field(default=None,
                                        pattern="^(offline|text)$")


class HomeworkSubmitIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class AssessmentTypeIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=30)
    description: str | None = Field(default=None, max_length=500)


class AssessmentTypePatchIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    status: str | None = Field(default=None, pattern="^(active|inactive)$")


class GradeBandIn(BaseModel):
    grade_label: str = Field(min_length=1, max_length=20)
    min_percentage: float = Field(ge=0, le=100)
    max_percentage: float = Field(ge=0, le=100)
    sort_order: int = 0
    # Admin-created bands are real configuration, not demo, by default.
    is_demo: bool = False


class GradeBandPatchIn(BaseModel):
    grade_label: str | None = Field(default=None, min_length=1, max_length=20)
    min_percentage: float | None = Field(default=None, ge=0, le=100)
    max_percentage: float | None = Field(default=None, ge=0, le=100)
    sort_order: int | None = None
    is_demo: bool | None = None
    status: str | None = Field(default=None, pattern="^(active|inactive)$")


class AssessmentIn(BaseModel):
    section_id: str
    subject_id: str
    assessment_type_id: str
    title: str = Field(min_length=1, max_length=300)
    max_marks: float = Field(gt=0, le=10000)
    term_id: str | None = None
    assessment_date: date | None = None


class AssessmentPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    max_marks: float | None = Field(default=None, gt=0, le=10000)
    term_id: str | None = None
    assessment_type_id: str | None = None
    assessment_date: date | None = None


class MarkIn(BaseModel):
    student_id: str
    # Required when present; must be null/omitted when absent or exempt
    # (absent/exempt is distinct from a scored 0).
    marks_obtained: float | None = None
    absent: bool = False
    exempt: bool = False


class MarksIn(BaseModel):
    marks: list[MarkIn] = Field(min_length=1)


class AssessmentReturnIn(BaseModel):
    remarks: str = Field(min_length=1, max_length=1000)


class MarksCorrectionIn(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)
    marks: list[MarkIn] = Field(min_length=1)


# --------------------------------------------------------------------- M5
# Finance. All amounts are integer paise (INR); pydantic rejects floats
# for int fields with fractional parts, and gt/ge bounds reject negatives.

class FeeHeadIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=30)
    description: str | None = Field(default=None, max_length=500)
    is_demo: bool = False


class FeeHeadPatchIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    is_demo: bool | None = None
    status: str | None = Field(default=None, pattern="^(active|inactive)$")


class FeeStructureItemIn(BaseModel):
    fee_head_id: str
    amount_paise: int = Field(ge=0, le=100_000_000_00)


class FeeStructureIn(BaseModel):
    grade_id: str
    term_id: str
    name: str = Field(default="", max_length=200)
    due_date: date
    items: list[FeeStructureItemIn] = Field(min_length=1)
    # Late fee is OFF by default; only a configured structure enables it.
    late_fee_enabled: bool = False
    late_fee_amount_paise: int = Field(default=0, ge=0, le=100_000_000_00)
    late_fee_grace_days: int = Field(default=0, ge=0, le=365)
    is_demo: bool = False


class FeeStructurePatchIn(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    due_date: date | None = None
    items: list[FeeStructureItemIn] | None = Field(default=None, min_length=1)
    late_fee_enabled: bool | None = None
    late_fee_amount_paise: int | None = Field(default=None, ge=0,
                                              le=100_000_000_00)
    late_fee_grace_days: int | None = Field(default=None, ge=0, le=365)
    is_demo: bool | None = None
    status: str | None = Field(default=None, pattern="^(active|inactive)$")


class FeeConcessionIn(BaseModel):
    student_id: str
    term_id: str | None = None
    fee_head_id: str | None = None
    concession_type: str = Field(default="fixed",
                                 pattern="^(fixed|percentage)$")
    amount_paise: int = Field(default=0, ge=0, le=100_000_000_00)
    # Basis points: 10000 = 100%.
    percent_bps: int = Field(default=0, ge=0, le=10000)
    reason: str = Field(min_length=1, max_length=1000)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class InvoiceGenerateIn(BaseModel):
    term_id: str
    student_id: str | None = None
    section_id: str | None = None
    grade_id: str | None = None
    fee_structure_id: str | None = None
    due_date: date | None = None
    # Allow a second open invoice for the same student+term from a
    # different structure version (default: skipped, anti-double-billing).
    allow_additional: bool = False


class ManualPaymentIn(BaseModel):
    invoice_id: str
    amount_paise: int = Field(gt=0, le=100_000_000_00)
    mode: str = Field(pattern="^(cash|cheque|upi_office|bank_transfer)$")
    reference: str | None = Field(default=None, max_length=200)
    idempotency_key: str = Field(min_length=1, max_length=200)
    paid_on: date | None = None


class OnlinePaymentInitiateIn(BaseModel):
    invoice_id: str
    amount_paise: int | None = Field(default=None, gt=0, le=100_000_000_00)
