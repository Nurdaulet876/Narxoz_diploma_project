"""Общие сервисные функции: журнал действий, проверка доступа, статистика риска."""
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, NotFound
from app.models import AuditLog, Course, Enrollment, User
from app.repositories.repos import CourseRepo, EnrollmentRepo, PredictionRepo
from app.schemas.schemas import RiskStats


def audit(db: Session, user: User | None, action: str, detail: str = "") -> None:
    db.add(AuditLog(user_id=user.id if user else None, user_name=user.full_name if user else "система",
                    action=action, detail=detail[:300]))


def require_role(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise Forbidden("Недостаточно прав для этого действия")


def can_manage_course(user: User, course: Course) -> bool:
    return user.role == "admin" or (user.role == "teacher" and course.teacher_id == user.id)


def get_course_for(db: Session, user: User, course_id: int) -> Course:
    course = CourseRepo(db).get(course_id)
    if not course:
        raise NotFound("Курс не найден")
    if not can_manage_course(user, course):
        raise Forbidden("Нет доступа к этому курсу")
    return course


def get_enrollment_for(db: Session, user: User, enrollment_id: int, write: bool = False) -> Enrollment:
    """Преподаватель — только свои курсы, админ — всё, студент — только свою запись и только чтение."""
    e = EnrollmentRepo(db).get(enrollment_id)
    if not e:
        raise NotFound("Запись о студенте на курсе не найдена")
    if can_manage_course(user, e.course):
        return e
    if not write and user.role == "student" and e.student_id == user.id:
        return e
    raise Forbidden("Нет доступа к этим данным")


def risk_stats(db: Session, enrollment_ids: list[int]) -> RiskStats:
    latest = PredictionRepo(db).latest_map(enrollment_ids)
    st = RiskStats(n=len(enrollment_ids))
    for eid in enrollment_ids:
        p = latest.get(eid)
        level = p.risk_level if p else "none"
        setattr(st, level, getattr(st, level) + 1)
    return st
