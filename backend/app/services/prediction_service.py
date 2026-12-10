"""Бизнес-логика прогнозов: расчёт, сохранение, уведомления, симуляция «что если»."""
from sqlalchemy.orm import Session

from app.core.errors import ModelNotReady
from app.ml.features import compute_features, last_week
from app.ml.predictor import get_predictor, model_files_exist, risk_level
from app.models import Enrollment, Notification, Prediction
from app.repositories.repos import PredictionRepo
from app.schemas.schemas import WhatIfIn, WhatIfOut


def model_ready() -> bool:
    if not model_files_exist():
        return False
    try:
        get_predictor()
        return True
    except ModelNotReady:
        return False


def predict_enrollment(db: Session, e: Enrollment, notify: bool = True) -> Prediction | None:
    """Пересчитывает прогноз для одной записи. Возвращает None, если нет данных активности.
    Бросает ModelNotReady, если модель не обучена."""
    predictor = get_predictor()
    feats = compute_features(e.activities)
    if feats is None:
        return None
    prev = PredictionRepo(db).latest(e.id)
    res = predictor.predict(feats)
    pred = Prediction(enrollment_id=e.id, model_version=predictor.version, week=last_week(e.activities),
                      probability=res.probability, risk_level=res.risk_level, factors=res.factors)
    db.add(pred)
    if notify and res.risk_level == "high" and (prev is None or prev.risk_level != "high"):
        db.add(Notification(user_id=e.course.teacher_id, enrollment_id=e.id,
                            text=f"{e.student.full_name} ({e.course.code}) перешёл в зону высокого риска: "
                                 f"{round(res.probability * 100)}%"))
    db.flush()
    return pred


def predict_many(db: Session, enrollments: list[Enrollment]) -> tuple[int, int]:
    """Пересчёт для списка записей. Возвращает (обновлено, новых в высоком риске)."""
    updated = new_high = 0
    for e in enrollments:
        prev = PredictionRepo(db).latest(e.id)
        p = predict_enrollment(db, e)
        if p:
            updated += 1
            if p.risk_level == "high" and (prev is None or prev.risk_level != "high"):
                new_high += 1
    return updated, new_high


def try_predict_many(db: Session, enrollments: list[Enrollment]) -> tuple[int, int, bool]:
    """Как predict_many, но без ошибки, если модели ещё нет (для импорта и правки данных)."""
    if not model_ready():
        return 0, 0, False
    u, h = predict_many(db, enrollments)
    return u, h, True


def what_if(e: Enrollment, params: WhatIfIn) -> WhatIfOut:
    """Симуляция: как изменится риск, если студент изменит поведение.
    Изменения применяются к недельным данным, признаки пересчитываются тем же compute_features."""
    predictor = get_predictor()
    base = [
        {c: getattr(a, c) for c in ("week", "clicks", "active_days", "forum_clicks", "quiz_clicks", "submitted", "late", "missed", "score")}
        for a in e.activities
    ]
    f0 = compute_features(base)
    if f0 is None:
        raise ModelNotReady("Нет данных активности для симуляции")
    sim = [dict(r) for r in base]
    for r in sim:
        r["clicks"] += params.extra_clicks
    to_submit = params.submit_missed
    for r in sim:
        if to_submit and r["missed"]:
            k = min(r["missed"], to_submit)
            r["missed"] -= k
            r["submitted"] += k
            r["score"] = r["score"] if r["score"] is not None else 70.0
            to_submit -= k
    if params.score_boost:
        for r in sim:
            if r["score"] is not None:
                r["score"] = min(100.0, r["score"] + params.score_boost)
    if params.back_to_study:
        sim[-1]["clicks"] = max(sim[-1]["clicks"], 40)
        sim[-1]["active_days"] = max(sim[-1]["active_days"], 5)
    f1 = compute_features(sim)
    p0 = predictor.predict(f0).probability
    p1 = predictor.predict(f1).probability
    return WhatIfOut(current=p0, simulated=p1, current_level=risk_level(p0), simulated_level=risk_level(p1))
