"""Pydantic v2 request schemas (responses are plain dicts per contract)."""
from __future__ import annotations

from datetime import date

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
