"""Дашборды, уведомления, журналы и управление моделью."""
from sqlalchemy.orm import Session

from app.core.errors import ModelNotReady, NotFound
from app.ml.features import FEATURE_NAMES, compute_features
from app.ml.predictor import get_predictor, read_meta, reset_cache
from app.models import ModelVersion, User
from app.repositories.repos import CourseRepo, EnrollmentRepo, MiscRepo, PredictionRepo, UserRepo
from app.schemas.schemas import (
    AdminDashboardOut,
    AttentionRow,
    AuditOut,
    ModelInfoOut,
    ModelVersionOut,
    NotificationOut,
    TeacherDashboardOut,
)
from app.services import prediction_service as ps
from app.services.common import audit, risk_stats
from app.services.course_service import course_out


def teacher_dashboard(db: Session, user: User) -> TeacherDashboardOut:
    courses = CourseRepo(db).for_teacher(None if user.role == "admin" else user.id)
    enrollments = EnrollmentRepo(db).for_courses([c.id for c in courses])
    latest = PredictionRepo(db).latest_map([e.id for e in enrollments])
    scores, attention = [], []
    for e in enrollments:
        f = compute_features(e.activities)
        if f and f["n_scored"]:
            scores.append(f["avg_score"])
        p = latest.get(e.id)
        if p and p.risk_level in ("high", "medium"):
            attention.append(AttentionRow(enrollment_id=e.id, full_name=e.student.full_name, course_code=e.course.code,
                                          probability=p.probability, risk_level=p.risk_level))
    attention.sort(key=lambda r: -r.probability)
    return TeacherDashboardOut(
        total=len(enrollments), stats=risk_stats(db, [e.id for e in enrollments]),
        avg_score=round(sum(scores) / len(scores), 1) if scores else None,
        courses=[course_out(db, c) for c in courses], attention=attention[:8],
        notifications=[NotificationOut.model_validate(n) for n in MiscRepo(db).notifications(user.id, 4)],
        model_ready=ps.model_ready(),
    )


def admin_dashboard(db: Session) -> AdminDashboardOut:
    users = UserRepo(db)
    all_e = EnrollmentRepo(db).all()
    active = next((v for v in MiscRepo(db).model_versions() if v.is_active), None)
    return AdminDashboardOut(
        users=users.count(), teachers=users.count("teacher"), students=users.count("student"), blocked=users.count(active=False),
        courses=len(CourseRepo(db).for_teacher(None)), predictions=PredictionRepo(db).count(),
        stats=risk_stats(db, [e.id for e in all_e]), model_ready=ps.model_ready(), model_version=active.version if active else None,
        recent_audit=[AuditOut.model_validate(a) for a in MiscRepo(db).recent_audit(6)],
    )


def mark_read(db: Session, user: User, notification_id: int | None) -> None:
    items = MiscRepo(db).notifications(user.id)
    if notification_id is not None:
        items = [n for n in items if n.id == notification_id]
        if not items:
            raise NotFound("Уведомление не найдено")
    for n in items:
        n.is_read = True
    db.commit()


def model_info(db: Session) -> ModelInfoOut:
    versions = [ModelVersionOut.model_validate(v) for v in MiscRepo(db).model_versions()]
    try:
        get_predictor()
        return ModelInfoOut(ready=True, message="Модель загружена", meta=read_meta(), versions=versions, feature_names=FEATURE_NAMES)
    except ModelNotReady as exc:
        return ModelInfoOut(ready=False, message=exc.message, meta=None, versions=versions, feature_names=FEATURE_NAMES)


def reload_model(db: Session, admin: User) -> tuple[str, int]:
    """Перечитывает файлы модели, регистрирует версию и пересчитывает все прогнозы."""
    reset_cache()
    predictor = get_predictor(reload=True)
    misc = MiscRepo(db)
    for v in misc.model_versions():
        v.is_active = False
    mv = misc.model_version(predictor.version)
    meta = predictor.meta
    if mv is None:
        mv = ModelVersion(version=predictor.version, algorithm=str(meta.get("algorithm", "unknown")), metrics=meta.get("metrics", {}))
        db.add(mv)
    mv.is_active = True
    mv.metrics = meta.get("metrics", {})
    db.flush()
    updated, _ = ps.predict_many(db, EnrollmentRepo(db).all())
    audit(db, admin, "Загружена модель", f"{predictor.version}, пересчитано {updated} прогнозов")
    db.commit()
    return predictor.version, updated


def notification_list(db: Session, user: User) -> list[NotificationOut]:
    return [NotificationOut.model_validate(n) for n in MiscRepo(db).notifications(user.id)]

