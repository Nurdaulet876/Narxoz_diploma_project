"""Pydantic-схемы запросов и ответов API (серверная валидация)."""
import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, field_validator, model_validator

from app.models.entities import LMS_TYPES, NOTE_KINDS, NOTE_STATUSES
from app.schemas.common import ORM, v_email, v_name, v_password

Role = Literal["admin", "teacher", "student"]
TERMS = ("2026 весна", "2026 осень", "2027 весна")


# ---------- Auth / users ----------
class RegisterIn(BaseModel):
    full_name: str
    email: str
    password: str

    _n = field_validator("full_name")(v_name)
    _e = field_validator("email")(v_email)
    _p = field_validator("password")(v_password)


class LoginIn(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v_email(v)

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        if not v:
            raise ValueError("Введите пароль")
        return v


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime


class UserAdminOut(UserOut):
    links: int = 0  # курсов у преподавателя / записей у студента


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileIn(BaseModel):
    full_name: str
    _n = field_validator("full_name")(v_name)


class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str

    _p = field_validator("new_password")(v_password)


class UserCreateIn(BaseModel):
    full_name: str
    email: str
    role: Role
    password: str

    _n = field_validator("full_name")(v_name)
    _e = field_validator("email")(v_email)
    _p = field_validator("password")(v_password)


class UserUpdateIn(BaseModel):
    full_name: str
    email: str
    role: Role

    _n = field_validator("full_name")(v_name)
    _e = field_validator("email")(v_email)


# ---------- Courses ----------
class CourseIn(BaseModel):
    code: str
    title: str
    lms: str
    term: str
    teacher_id: int | None = None  # обязателен только для администратора

    @field_validator("code")
    @classmethod
    def _code(cls, v: str) -> str:
        v = (v or "").strip().upper()
        if not re.fullmatch(r"[A-Z]{3}-\d{4}[BJ]", v):
            raise ValueError("Формат кода: AAA-2014J (3 заглавные буквы, год, B или J)")
        return v

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        v = (v or "").strip()
        if not 3 <= len(v) <= 80:
            raise ValueError("Название: от 3 до 80 символов")
        return v

    @field_validator("lms")
    @classmethod
    def _lms(cls, v: str) -> str:
        if v not in LMS_TYPES:
            raise ValueError("LMS: Moodle или Canvas")
        return v

    @field_validator("term")
    @classmethod
    def _term(cls, v: str) -> str:
        if v not in TERMS:
            raise ValueError("Выберите семестр из списка")
        return v


class RiskStats(BaseModel):
    n: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    none: int = 0


class CourseOut(ORM):
    id: int
    code: str
    title: str
    lms: str
    term: str
    teacher_id: int
    teacher_name: str = ""
    stats: RiskStats = RiskStats()


class CourseDetailOut(CourseOut):
    weekly_avg_clicks: list[float | None] = []
    max_week: int = 0


class EnrollIn(BaseModel):
    email: str
    full_name: str | None = None

    _e = field_validator("email")(v_email)

    @field_validator("full_name")
    @classmethod
    def _n(cls, v):
        if v is None or not v.strip():
            return None
        return v_name(v)


# ---------- Activity ----------
class ActivityIn(BaseModel):
    week: int
    clicks: int
    active_days: int
    forum_clicks: int = 0
    quiz_clicks: int = 0
    submitted: int = 0
    late: int = 0
    missed: int = 0
    score: float | None = None

    @model_validator(mode="after")
    def _ranges(self):
        limits = {"week": (1, 20), "clicks": (0, 5000), "active_days": (0, 7), "forum_clicks": (0, 2000),
                  "quiz_clicks": (0, 2000), "submitted": (0, 5), "late": (0, 5), "missed": (0, 5)}
        errors = {k: f"Целое число от {lo} до {hi}" for k, (lo, hi) in limits.items() if not lo <= getattr(self, k) <= hi}
        if self.score is not None and not 0 <= self.score <= 100:
            errors["score"] = "Пусто или число от 0 до 100"
        if "late" not in errors and self.late > self.submitted:
            errors["late"] = "Не может быть больше, чем сдано"
        if errors:
            from app.core.errors import ValidationFailed

            raise ValidationFailed("Проверьте поля формы", errors)
        return self


class ActivityOut(ORM, ActivityIn):
    id: int
    enrollment_id: int


# ---------- Predictions ----------
class Factor(BaseModel):
    feature: str
    value: float
    mean: float
    contribution: float


class PredictionOut(ORM):
    id: int
    week: int
    probability: float
    risk_level: str
    model_version: str
    factors: list[Factor] = []
    created_at: datetime


class WhatIfIn(BaseModel):
    extra_clicks: int = 0
    submit_missed: int = 0
    score_boost: int = 0
    back_to_study: bool = False

    @model_validator(mode="after")
    def _ranges(self):
        if not (0 <= self.extra_clicks <= 500 and 0 <= self.submit_missed <= 20 and 0 <= self.score_boost <= 100):
            from app.core.errors import ValidationFailed

            raise ValidationFailed("Недопустимые параметры симуляции")
        return self


class WhatIfOut(BaseModel):
    current: float
    simulated: float
    current_level: str
    simulated_level: str


# ---------- Students / enrollments ----------
class StudentRow(BaseModel):
    enrollment_id: int
    student_id: int
    full_name: str
    email: str
    probability: float | None
    risk_level: str
    avg_score: float | None
    avg_clicks: float | None
    days_since_last: float | None


class NoteIn(BaseModel):
    kind: str
    status: str
    text: str

    @field_validator("kind")
    @classmethod
    def _k(cls, v):
        if v not in NOTE_KINDS:
            raise ValueError("Выберите тип из списка")
        return v

    @field_validator("status")
    @classmethod
    def _s(cls, v):
        if v not in NOTE_STATUSES:
            raise ValueError("Выберите статус из списка")
        return v

    @field_validator("text")
    @classmethod
    def _t(cls, v):
        v = (v or "").strip()
        if not 5 <= len(v) <= 500:
            raise ValueError("Текст: от 5 до 500 символов")
        return v


class NoteOut(ORM):
    id: int
    enrollment_id: int
    kind: str
    status: str
    text: str
    author_name: str | None = None
    created_at: datetime


class EnrollmentDetailOut(BaseModel):
    enrollment_id: int
    enrolled_at: datetime
    student: UserOut
    course: CourseOut
    activities: list[ActivityOut]
    features: dict[str, float] | None
    prediction: PredictionOut | None
    history: list[PredictionOut]
    weekly_avg_clicks: list[float | None]
    notes: list[NoteOut]
    model_ready: bool


class ImportResultOut(BaseModel):
    rows_ok: int
    rows_failed: int
    errors: list[str]
    students_updated: int
    students_created: int
    predictions_updated: int
    new_high_risk: int
    model_ready: bool


class RecalcOut(BaseModel):
    updated: int
    new_high_risk: int


# ---------- Dashboards / misc ----------
class AttentionRow(BaseModel):
    enrollment_id: int
    full_name: str
    course_code: str
    probability: float
    risk_level: str


class NotificationOut(ORM):
    id: int
    enrollment_id: int | None
    text: str
    is_read: bool
    created_at: datetime


class TeacherDashboardOut(BaseModel):
    total: int
    stats: RiskStats
    avg_score: float | None
    courses: list[CourseOut]
    attention: list[AttentionRow]
    notifications: list[NotificationOut]
    model_ready: bool


class AuditOut(ORM):
    id: int
    user_name: str
    action: str
    detail: str
    created_at: datetime


class ImportJobOut(ORM):
    id: int
    course_code: str
    user_name: str
    file_name: str
    rows_ok: int
    rows_failed: int
    status: str
    created_at: datetime


class ModelVersionOut(ORM):
    id: int
    version: str
    algorithm: str
    metrics: dict[str, Any]
    is_active: bool
    loaded_at: datetime


class ModelInfoOut(BaseModel):
    ready: bool
    message: str
    meta: dict[str, Any] | None
    versions: list[ModelVersionOut]
    feature_names: list[str]


class AdminDashboardOut(BaseModel):
    users: int
    teachers: int
    students: int
    blocked: int
    courses: int
    predictions: int
    stats: RiskStats
    model_ready: bool
    model_version: str | None
    recent_audit: list[AuditOut]


class StudentCourseOut(BaseModel):
    enrollment_id: int
    course: CourseOut
    activities: list[ActivityOut]
    features: dict[str, float] | None
    prediction: PredictionOut | None
    weekly_avg_clicks: list[float | None]
