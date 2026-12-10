"""Контракт признаков модели — ЕДИНЫЙ для сайта и для обучения.

Этот модуль импортируют и бэкенд (для прогноза), и скрипт обучения
(ml_training/train.py). Если признаки при обучении посчитать иначе, чем здесь,
модель на сайте будет ошибаться, поэтому считайте их только через compute_features().

Вход: список недельных записей активности одного студента на одном курсе
(те же поля, что в CSV-импорте и в таблице activity_records):
    week, clicks, active_days, forum_clicks, quiz_clicks,
    submitted, late, missed, score (None, если на неделе не было оценки)

Для OULAD эти недельные записи нужно сначала собрать из studentVle + vle
(клики, дни, форум, тесты) и studentAssessment + assessments (сдачи, просрочки, баллы).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from statistics import mean
from typing import Any

# Порядок важен: в этом порядке признаки подаются в модель.
FEATURE_NAMES: list[str] = [
    "avg_clicks",          # среднее число кликов в неделю
    "active_days_ratio",   # доля дней со входом: сумма active_days / (7 * недель)
    "forum_per_week",      # клики по форуму в неделю
    "quiz_per_week",       # клики по тестам в неделю
    "activity_trend",      # (среднее за 3 последние недели − за 3 первые) / max(первые, 10), от −1 до 1
    "days_since_last",     # дней без активности на конец периода (по недельным данным)
    "avg_score",           # средний балл за задания (0, если оценок ещё нет)
    "n_scored",            # сколько заданий уже оценено
    "late_ratio",          # доля сданных с опозданием
    "missed_count",        # сколько заданий не сдано
    "weeks_observed",      # сколько недель данных есть
]


@dataclass
class WeeklyRecord:
    week: int
    clicks: int = 0
    active_days: int = 0
    forum_clicks: int = 0
    quiz_clicks: int = 0
    submitted: int = 0
    late: int = 0
    missed: int = 0
    score: float | None = None


def _get(r: Any, name: str, default=0):
    if isinstance(r, dict):
        return r.get(name, default)
    return getattr(r, name, default)


def compute_features(records: Iterable[Any], upto_week: int | None = None) -> dict[str, float] | None:
    """Считает признаки по недельным записям. Возвращает None, если данных нет.

    upto_week — учитывать только недели <= upto_week (нужно для «раннего» прогноза
    и для честного обучения: модель на неделе N не должна видеть будущие недели).
    """
    recs = sorted(
        (r for r in records if upto_week is None or _get(r, "week") <= upto_week),
        key=lambda r: _get(r, "week"),
    )
    if not recs:
        return None
    n = len(recs)
    clicks = [float(_get(r, "clicks")) for r in recs]
    early, recent = mean(clicks[:3]), mean(clicks[-3:])
    trend = 0.0 if n < 4 else max(-1.0, min(1.0, (recent - early) / max(early, 10.0)))

    trailing_idle = 0
    for c in reversed(clicks):
        if c >= 3:
            break
        trailing_idle += 1
    last_days = int(_get(recs[-1], "active_days"))
    days_since_last = trailing_idle * 7 if trailing_idle else max(0, 7 - last_days)

    scores = [float(_get(r, "score", None)) for r in recs if _get(r, "score", None) is not None]
    submitted = sum(int(_get(r, "submitted")) for r in recs)
    late = sum(int(_get(r, "late")) for r in recs)

    return {
        "avg_clicks": mean(clicks),
        "active_days_ratio": sum(int(_get(r, "active_days")) for r in recs) / (7 * n),
        "forum_per_week": sum(int(_get(r, "forum_clicks")) for r in recs) / n,
        "quiz_per_week": sum(int(_get(r, "quiz_clicks")) for r in recs) / n,
        "activity_trend": trend,
        "days_since_last": float(days_since_last),
        "avg_score": mean(scores) if scores else 0.0,
        "n_scored": float(len(scores)),
        "late_ratio": late / submitted if submitted else 0.0,
        "missed_count": float(sum(int(_get(r, "missed")) for r in recs)),
        "weeks_observed": float(n),
    }


def to_vector(features: dict[str, float]) -> list[float]:
    """Признаки в виде списка в порядке FEATURE_NAMES (так их ждёт модель)."""
    return [float(features[name]) for name in FEATURE_NAMES]


def last_week(records: Iterable[Any]) -> int:
    weeks = [int(_get(r, "week")) for r in records]
    return max(weeks) if weeks else 0
