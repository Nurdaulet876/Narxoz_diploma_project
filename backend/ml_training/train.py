"""Обучение модели прогноза на OULAD — ШАБЛОН, ваша часть работы.

Запуск (из папки backend/):
    pip install -r ml_training/requirements.txt
    python -m ml_training.train --data ../oulad --out model_artifacts

Что уже готово (трогать не нужно):
  * app.ml.features.compute_features / FEATURE_NAMES — признаки, ровно как их считает сайт;
  * evaluate() — метрики в формате, который показывает страница «Модель»;
  * save_artifacts() — сохраняет model.joblib и model_meta.json по контракту.

Что нужно сделать вам (помечено TODO):
  1. load_oulad()            — прочитать нужные CSV;
  2. build_weekly_records()  — свернуть OULAD в недельные записи (формат как в CSV-импорте сайта);
  3. build_dataset()         — для каждого студента посчитать признаки на неделе cutoff и метку;
  4. make_model()            — выбрать алгоритм и гиперпараметры;
  5. main()                  — разбить на train/test, обучить, оценить, сохранить.

Подробности формата — в ml_training/CONTRACT.md.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np

from app.ml.features import FEATURE_NAMES, compute_features, to_vector  # noqa: F401  (понадобится в build_dataset)

# Метка: 1 = в зоне риска (Fail или Withdrawn), 0 = сдаст (Pass или Distinction)
RISK_RESULTS = {"Fail", "Withdrawn"}


# ----------------------------------------------------------------------------- TODO 1
def load_oulad(data_dir: Path) -> dict:
    """Прочитать таблицы OULAD. Нужны: studentVle, vle, studentAssessment, assessments,
    studentInfo, studentRegistration.

    Совет: studentVle.csv весит ~430 МБ — читайте с dtype (int32/int16), иначе pandas
    займёт несколько ГБ памяти.
    """
    raise NotImplementedError("TODO: прочитайте CSV из data_dir (pandas.read_csv)")


# ----------------------------------------------------------------------------- TODO 2
def build_weekly_records(tables: dict):
    """Свернуть дневные данные в недельные записи на каждого (code_module, code_presentation, id_student).

    Каждая запись должна иметь те же поля, что и CSV-импорт сайта:
        week, clicks, active_days, forum_clicks, quiz_clicks, submitted, late, missed, score
    где
        week        = date // 7 + 1 (только date >= 0),
        clicks      = сумма sum_click за неделю,
        active_days = число разных дней с кликами,
        forum_clicks / quiz_clicks = клики по activity_type 'forum' / 'quiz' (через vle.csv),
        submitted / late / missed / score — из studentAssessment + assessments
          (дедлайн задания попадает на неделю date // 7 + 1; late = сдано позже дедлайна;
           missed = дедлайн прошёл, сдачи нет).
    """
    raise NotImplementedError("TODO: соберите недельные записи (pandas groupby)")


# ----------------------------------------------------------------------------- TODO 3
def build_dataset(weekly, tables: dict, cutoff_week: int):
    """Собрать X (признаки) и y (метки).

    Для каждого студента на курсе:
        feats = compute_features(его_недельные_записи, upto_week=cutoff_week)
        X.append(to_vector(feats));  y.append(1 if final_result in RISK_RESULTS else 0)

    Важно: используйте upto_week — модель не должна «видеть» недели после cutoff,
    иначе точность будет завышена и на сайте прогноз окажется хуже.
    Совет: можно собрать примеры для нескольких cutoff (например, 3..12) — тогда модель
    научится прогнозировать на любой неделе курса (признак weeks_observed это учитывает).
    Также верните groups (id студента), чтобы один студент не попал и в train, и в test.
    """
    raise NotImplementedError("TODO: посчитайте признаки через compute_features")


# ----------------------------------------------------------------------------- TODO 4
def make_model():
    """Вернуть необученный классификатор scikit-learn с методом predict_proba.
    Например: RandomForestClassifier, GradientBoostingClassifier или
    Pipeline([StandardScaler(), LogisticRegression()]). Можно обернуть в CalibratedClassifierCV.
    """
    raise NotImplementedError("TODO: выберите алгоритм")


# ----------------------------------------------------------------------------- готово
def evaluate(model, X_test, y_test, weeks_test=None) -> dict:
    """Метрики в формате страницы «Модель». weeks_test — неделя cutoff для каждого примера
    (если передать, посчитается точность по неделям курса)."""
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score

    proba = model.predict_proba(X_test)[:, 1]
    pred = (proba >= 0.5).astype(int)
    m = {
        "accuracy": round(float(accuracy_score(y_test, pred)), 4),
        "precision": round(float(precision_score(y_test, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, proba)), 4),
        "confusion_matrix": confusion_matrix(y_test, pred, labels=[0, 1]).tolist(),  # [[TN, FP], [FN, TP]]
        "n_test": int(len(y_test)),
    }
    if weeks_test is not None:
        weeks_test = np.asarray(weeks_test)
        m["accuracy_by_week"] = {
            str(int(w)): round(float(accuracy_score(np.asarray(y_test)[weeks_test == w], pred[weeks_test == w])), 4)
            for w in sorted(set(weeks_test.tolist()))
        }
    importances = getattr(model, "feature_importances_", None)
    if importances is None and hasattr(model, "steps"):
        importances = getattr(model.steps[-1][1], "feature_importances_", None)
    if importances is not None:
        m["feature_importances"] = {n: round(float(v), 4) for n, v in zip(FEATURE_NAMES, importances)}
    return m


def save_artifacts(model, X_train, metrics: dict, algorithm: str, out_dir: Path, version: str | None = None,
                   n_train: int | None = None) -> None:
    """Сохранить model.joblib и model_meta.json так, как их ждёт сайт (app/ml/predictor.py)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    X_train = np.asarray(X_train, dtype=float)
    version = version or "v" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    meta = {
        "version": version,
        "algorithm": algorithm,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": "OULAD",
        "target": "1 = Fail/Withdrawn, 0 = Pass/Distinction",
        "feature_names": FEATURE_NAMES,
        "feature_means": {n: round(float(v), 4) for n, v in zip(FEATURE_NAMES, X_train.mean(axis=0))},
        "metrics": {**metrics, "n_train": int(n_train if n_train is not None else len(X_train))},
    }
    joblib.dump(model, out_dir / "model.joblib")
    (out_dir / "model_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Сохранено: {out_dir / 'model.joblib'}, {out_dir / 'model_meta.json'} (версия {version})")


# ----------------------------------------------------------------------------- TODO 5
def main() -> None:
    parser = argparse.ArgumentParser(description="Обучение модели EduPredict на OULAD")
    parser.add_argument("--data", type=Path, required=True, help="папка с CSV OULAD")
    parser.add_argument("--out", type=Path, default=Path("model_artifacts"))
    args = parser.parse_args()

    tables = load_oulad(args.data)
    weekly = build_weekly_records(tables)
    # TODO: X, y, groups, weeks = build_dataset(weekly, tables, cutoff_week=...)
    # TODO: разбейте на train/test (GroupShuffleSplit по студентам, стратификация по y)
    # TODO: model = make_model(); model.fit(X_train, y_train)
    # TODO: metrics = evaluate(model, X_test, y_test, weeks_test)
    # TODO: save_artifacts(model, X_train, metrics, algorithm="RandomForest", out_dir=args.out)
    raise NotImplementedError("TODO: соберите пайплайн обучения")


if __name__ == "__main__":
    main()
