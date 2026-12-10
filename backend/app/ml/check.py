"""Проверка артефактов модели: python -m app.ml.check

Загружает model.joblib и model_meta.json так же, как сайт, и считает пробный прогноз.
"""
import sys

from app.core.errors import ModelNotReady
from app.ml.features import WeeklyRecord, compute_features
from app.ml.predictor import get_predictor


def main() -> int:
    try:
        p = get_predictor(reload=True)
    except ModelNotReady as exc:
        print("ОШИБКА:", exc.message, exc.details or "")
        return 1
    good = [WeeklyRecord(week=w, clicks=80, active_days=5, forum_clicks=8, quiz_clicks=15, submitted=w % 2 == 0,
                         score=85 if w % 2 == 0 else None) for w in range(1, 9)]
    weak = [WeeklyRecord(week=w, clicks=max(0, 30 - 5 * w), active_days=1, missed=w % 2 == 0) for w in range(1, 9)]
    print(f"Модель {p.version} ({p.meta.get('algorithm')}) загружена.")
    for label, recs in (("активный студент", good), ("пассивный студент", weak)):
        r = p.predict(compute_features(recs))
        print(f"  {label}: риск {r.probability:.1%} ({r.risk_level}); факторов: {len(r.factors)}")
    if not p.means:
        print("ВНИМАНИЕ: в model_meta.json нет feature_means — объяснения прогноза не будут показаны.")
    print("Готово: можно нажать «Загрузить модель» на странице администратора.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
