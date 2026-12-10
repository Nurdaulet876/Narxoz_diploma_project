"""Слой доступа к данным: все SQL-запросы собраны здесь (через ORM, без сырого SQL)."""
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    ActivityRecord,
    AuditLog,
    Course,
    Enrollment,
    ImportJob,
    ModelVersion,
    Note,
    Notification,
    Prediction,
    User,
)


def paginate(db: Session, stmt, page: int, size: int):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    pages = max(1, -(-total // size))
    page = min(max(1, page), pages)
    items = list(db.scalars(stmt.offset((page - 1) * size).limit(size)).unique())
    return items, total, page, pages


class UserRepo:
    def __init__(self, db: Session):
        self.db = db

    def get(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower()))

    def search(self, q: str | None, role: str | None):
        stmt = select(User)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(User.full_name).like(like), func.lower(User.email).like(like)))
        if role:
            stmt = stmt.where(User.role == role)
        return stmt.order_by(User.full_name)

    def count(self, role: str | None = None, active: bool | None = None) -> int:
        stmt = select(func.count(User.id))
        if role:
            stmt = stmt.where(User.role == role)
        if active is not None:
            stmt = stmt.where(User.is_active == active)
        return self.db.scalar(stmt) or 0

    def course_count(self, teacher_id: int) -> int:
        return self.db.scalar(select(func.count(Course.id)).where(Course.teacher_id == teacher_id)) or 0

    def enrollment_count(self, student_id: int) -> int:
        return self.db.scalar(select(func.count(Enrollment.id)).where(Enrollment.student_id == student_id)) or 0


class CourseRepo:
    def __init__(self, db: Session):
        self.db = db

    def get(self, course_id: int) -> Course | None:
        return self.db.get(Course, course_id)

    def by_code(self, code: str) -> Course | None:
        return self.db.scalar(select(Course).where(Course.code == code))

    def search(self, teacher_id: int | None, q: str | None, lms: str | None, sort: str):
        stmt = select(Course).options(selectinload(Course.teacher))
        if teacher_id is not None:
            stmt = stmt.where(Course.teacher_id == teacher_id)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(Course.code).like(like), func.lower(Course.title).like(like)))
        if lms:
            stmt = stmt.where(Course.lms == lms)
        order = {"title": Course.title, "-created": Course.created_at.desc()}.get(sort, Course.code)
        return stmt.order_by(order)

    def for_teacher(self, teacher_id: int | None) -> list[Course]:
        stmt = select(Course).options(selectinload(Course.teacher)).order_by(Course.code)
        if teacher_id is not None:
            stmt = stmt.where(Course.teacher_id == teacher_id)
        return list(self.db.scalars(stmt))


class EnrollmentRepo:
    def __init__(self, db: Session):
        self.db = db

    def get(self, enrollment_id: int) -> Enrollment | None:
        return self.db.get(Enrollment, enrollment_id)

    def find(self, student_id: int, course_id: int) -> Enrollment | None:
        return self.db.scalar(
            select(Enrollment).where(Enrollment.student_id == student_id, Enrollment.course_id == course_id)
        )

    def for_course(self, course_id: int) -> list[Enrollment]:
        return list(
            self.db.scalars(
                select(Enrollment)
                .where(Enrollment.course_id == course_id)
                .options(selectinload(Enrollment.student), selectinload(Enrollment.activities))
            )
        )

    def for_courses(self, course_ids: list[int]) -> list[Enrollment]:
        if not course_ids:
            return []
        return list(
            self.db.scalars(
                select(Enrollment)
                .where(Enrollment.course_id.in_(course_ids))
                .options(selectinload(Enrollment.student), selectinload(Enrollment.activities), selectinload(Enrollment.course))
            )
        )

    def for_student(self, student_id: int) -> list[Enrollment]:
        return list(
            self.db.scalars(
                select(Enrollment)
                .where(Enrollment.student_id == student_id)
                .options(selectinload(Enrollment.course).selectinload(Course.teacher), selectinload(Enrollment.activities))
            )
        )

    def all(self) -> list[Enrollment]:
        return list(self.db.scalars(select(Enrollment).options(selectinload(Enrollment.activities), selectinload(Enrollment.student), selectinload(Enrollment.course))))

    def course_weekly_avg(self, course_id: int) -> list[float | None]:
        rows = self.db.execute(
            select(ActivityRecord.week, func.avg(ActivityRecord.clicks))
            .join(Enrollment, Enrollment.id == ActivityRecord.enrollment_id)
            .where(Enrollment.course_id == course_id)
            .group_by(ActivityRecord.week)
        ).all()
        if not rows:
            return []
        by_week = {int(w): round(float(a), 1) for w, a in rows}
        return [by_week.get(w) for w in range(1, max(by_week) + 1)]


class PredictionRepo:
    def __init__(self, db: Session):
        self.db = db

    def latest(self, enrollment_id: int) -> Prediction | None:
        return self.db.scalar(
            select(Prediction).where(Prediction.enrollment_id == enrollment_id).order_by(Prediction.id.desc()).limit(1)
        )

    def latest_map(self, enrollment_ids: list[int]) -> dict[int, Prediction]:
        if not enrollment_ids:
            return {}
        sub = (
            select(func.max(Prediction.id))
            .where(Prediction.enrollment_id.in_(enrollment_ids))
            .group_by(Prediction.enrollment_id)
        )
        return {p.enrollment_id: p for p in self.db.scalars(select(Prediction).where(Prediction.id.in_(sub)))}

    def history(self, enrollment_id: int) -> list[Prediction]:
        return list(self.db.scalars(select(Prediction).where(Prediction.enrollment_id == enrollment_id).order_by(Prediction.id)))

    def count(self) -> int:
        return self.db.scalar(select(func.count(Prediction.id))) or 0


class MiscRepo:
    """Заметки, уведомления, журналы, версии модели."""

    def __init__(self, db: Session):
        self.db = db

    def notes(self, enrollment_id: int) -> list[Note]:
        return list(self.db.scalars(
            select(Note).where(Note.enrollment_id == enrollment_id).options(selectinload(Note.author)).order_by(Note.created_at.desc(), Note.id.desc())
        ))

    def notifications(self, user_id: int, limit: int | None = None) -> list[Notification]:
        stmt = select(Notification).where(Notification.user_id == user_id).order_by(Notification.id.desc())
        if limit:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt))

    def unread_count(self, user_id: int) -> int:
        return self.db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user_id, Notification.is_read.is_(False))) or 0

    def audit_search(self, q: str | None):
        stmt = select(AuditLog)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(AuditLog.user_name).like(like), func.lower(AuditLog.action).like(like), func.lower(AuditLog.detail).like(like)))
        return stmt.order_by(AuditLog.id.desc())

    def recent_audit(self, n: int) -> list[AuditLog]:
        return list(self.db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(n)))

    def imports(self) -> list[ImportJob]:
        return list(self.db.scalars(select(ImportJob).order_by(ImportJob.id.desc()).limit(200)))

    def model_versions(self) -> list[ModelVersion]:
        return list(self.db.scalars(select(ModelVersion).order_by(ModelVersion.id.desc())))

    def model_version(self, version: str) -> ModelVersion | None:
        return self.db.scalar(select(ModelVersion).where(ModelVersion.version == version))
