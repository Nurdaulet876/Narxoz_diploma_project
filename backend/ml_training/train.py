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
import pandas as pd

from app.ml.features import FEATURE_NAMES, compute_features, to_vector

# Метка: 1 = в зоне риска (Fail или Withdrawn), 0 = сдаст (Pass или Distinction)
RISK_RESULTS = {"Fail", "Withdrawn"}
KEY = ["code_module", "code_presentation", "id_student"]
MAX_WEEK = 15                         # сайт принимает недели 1–20, берём первые 15
CUTOFFS = [3, 5, 7, 9, 11, 13, 15]   # недели, на которых модель учится прогнозировать
COUNT_COLS = ["clicks", "active_days", "forum_clicks", "quiz_clicks", "submitted", "late", "missed"]


# ----------------------------------------------------------------------------- TODO 1
def load_oulad(data_dir: Path) -> dict:
    """Читает 6 таблиц OULAD. Пропуски в OULAD записаны как '?'."""
    def read(name, **kw):
        return pd.read_csv(data_dir / f"{name}.csv", na_values=["?", ""], **kw)

    return {
        "studentVle": read("studentVle", dtype={"code_module": "category", "code_presentation": "category",
                                                "id_student": "int32", "id_site": "int32",
                                                "date": "int16", "sum_click": "int32"}),
        "vle": read("vle", usecols=["id_site", "activity_type"]),
        "assessments": read("assessments"),
        "studentAssessment": read("studentAssessment"),
        "studentInfo": read("studentInfo", usecols=KEY + ["final_result"]),
        "studentRegistration": read("studentRegistration", usecols=KEY + ["date_unregistration"]),
    }


# ----------------------------------------------------------------------------- TODO 2
def build_weekly_records(t: dict) -> pd.DataFrame:
    """Одна строка = одна неделя одного студента на одном курсе, недели 1..MAX_WEEK без пропусков."""
    # 1) клики по неделям
    sv = t["studentVle"]
    sv = sv[(sv["date"] >= 0) & (sv["date"] < MAX_WEEK * 7)]
    sv = sv.merge(t["vle"].drop_duplicates("id_site"), on="id_site", how="left")
    sv["week"] = sv["date"] // 7 + 1
    sv["forum"] = sv["sum_click"].where(sv["activity_type"] == "forumng", 0)
    sv["quiz"] = sv["sum_click"].where(sv["activity_type"].isin(["quiz", "externalquiz"]), 0)
    clicks = sv.groupby(KEY + ["week"], observed=True).agg(
        clicks=("sum_click", "sum"), active_days=("date", "nunique"),
        forum_clicks=("forum", "sum"), quiz_clicks=("quiz", "sum")).reset_index()
    clicks[["code_module", "code_presentation"]] = clicks[["code_module", "code_presentation"]].astype(str)

    # 2) задания: каждому студенту — все задания его курса, дедлайн → неделя
    a = t["assessments"]
    a = a[a["assessment_type"].isin(["TMA", "CMA"]) & a["date"].notna() & (a["date"] < MAX_WEEK * 7)].copy()
    a["week"] = a["date"].astype(int) // 7 + 1
    students = t["studentInfo"][KEY]
    due = students.merge(a[["code_module", "code_presentation", "id_assessment", "date", "week"]],
                         on=["code_module", "code_presentation"])
    sa = t["studentAssessment"]
    sa = sa[sa["is_banked"] == 0][["id_assessment", "id_student", "date_submitted", "score"]]
    due = due.merge(sa, on=["id_assessment", "id_student"], how="left")
    due["submitted"] = due["date_submitted"].notna().astype(int)
    due["late"] = (due["date_submitted"] > due["date"]).astype(int)
    due["missed"] = 1 - due["submitted"]
    tasks = due.groupby(KEY + ["week"]).agg(submitted=("submitted", "sum"), late=("late", "sum"),
                                            missed=("missed", "sum"), score=("score", "mean")).reset_index()

    # 3) полная сетка недель: неделя без кликов = строка с нулями
    grid = students.merge(pd.DataFrame({"week": range(1, MAX_WEEK + 1)}), how="cross")
    weekly = grid.merge(clicks, on=KEY + ["week"], how="left").merge(tasks, on=KEY + ["week"], how="left")
    weekly[COUNT_COLS] = weekly[COUNT_COLS].fillna(0).astype(int)
    return weekly  # score остаётся NaN, если оценки на неделе не было


# ----------------------------------------------------------------------------- TODO 3
def build_dataset(weekly: pd.DataFrame, t: dict, cutoffs=CUTOFFS):
    """X — признаки на неделе cutoff, y — метка, groups — id студента, weeks — неделя cutoff."""
    info = t["studentInfo"]
    label = {k: int(r in RISK_RESULTS) for k, r in zip(map(tuple, info[KEY].values), info["final_result"])}
    reg = t["studentRegistration"]
    unreg = dict(zip(map(tuple, reg[KEY].values), reg["date_unregistration"]))
    X, y, groups, weeks = [], [], [], []
    for key, g in weekly.groupby(KEY, sort=False):
        records = g[["week", *COUNT_COLS, "score"]].to_dict("records")
        for r in records:
            r["score"] = None if pd.isna(r["score"]) else float(r["score"])
        left = unreg.get(key)
        for c in cutoffs:
            if left is not None and pd.notna(left) and left < c * 7:
                continue  # к этой неделе студент уже отчислился — прогнозировать нечего
            X.append(to_vector(compute_features(records, upto_week=c)))
            y.append(label[key])
            groups.append(key[2])
            weeks.append(c)
    return np.array(X), np.array(y), np.array(groups), np.array(weeks)


# ----------------------------------------------------------------------------- TODO 4
def make_model():
    from sklearn.ensemble import RandomForestClassifier

    return RandomForestClassifier(n_estimators=300, min_samples_leaf=5, class_weight="balanced",
                                  n_jobs=-1, random_state=42)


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
    from sklearn.model_selection import GroupShuffleSplit

    parser = argparse.ArgumentParser(description="Обучение модели EduPredict на OULAD")
    parser.add_argument("--data", type=Path, required=True, help="папка с CSV OULAD")
    parser.add_argument("--out", type=Path, default=Path("model_artifacts"))
    args = parser.parse_args()

    tables = load_oulad(args.data)
    weekly = build_weekly_records(tables)
    X, y, groups, weeks = build_dataset(weekly, tables)
    print(f"Примеров: {len(y)}, доля риска: {y.mean():.1%}, студентов: {len(set(groups))}")

    train_idx, test_idx = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42).split(X, y, groups))
    model = make_model().fit(X[train_idx], y[train_idx])
    metrics = evaluate(model, X[test_idx], y[test_idx], weeks[test_idx])
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    save_artifacts(model, X[train_idx], metrics, algorithm="RandomForest", out_dir=args.out,
                   n_train=len(train_idx))


if __name__ == "__main__":
    main()