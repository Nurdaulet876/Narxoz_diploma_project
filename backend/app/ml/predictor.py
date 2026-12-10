"""Загрузка обученной модели и расчёт прогноза.

Сайт НЕ содержит собственной модели. Он ждёт два файла в папке MODEL_DIR
(по умолчанию backend/model_artifacts/), которые создаёт ml_training/train.py:

  model.joblib     — обученный классификатор scikit-learn с методом predict_proba().
                     Класс 1 = «в зоне риска» (Fail/Withdrawn), класс 0 = «сдаст».
                     Можно сохранить Pipeline (например, StandardScaler + LogisticRegression).
  model_meta.json  — описание модели (формат — в ml_training/CONTRACT.md):
                     version, algorithm, trained_at, feature_names, feature_means, metrics.

Пока файлов нет, get_predictor() бросает ModelNotReady, а сайт честно пишет
«модель не обучена» вместо выдуманных чисел.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.errors import ModelNotReady
from app.ml.features import FEATURE_NAMES, to_vector

MODEL_FILE = "model.joblib"
META_FILE = "model_meta.json"


@dataclass
class PredictionResult:
    probability: float
    risk_level: str
    factors: list[dict[str, Any]]


def risk_level(p: float) -> str:
    s = get_settings()
    if p < s.risk_low_max:
        return "low"
    if p < s.risk_high_min:
        return "medium"
    return "high"


class Predictor:
    def __init__(self, model: Any, meta: dict):
        self.model = model
        self.meta = meta
        names = meta.get("feature_names")
        if names != FEATURE_NAMES:
            raise ModelNotReady(
                "Признаки модели не совпадают с app/ml/features.py. "
                "Переобучите модель с актуальным FEATURE_NAMES.",
                {"expected": FEATURE_NAMES, "got": names},
            )
        self.means: dict[str, float] = meta.get("feature_means") or {}

    @property
    def version(self) -> str:
        return str(self.meta.get("version", "unknown"))

    def _proba(self, rows: list[list[float]]) -> list[float]:
        import numpy as np

        return [float(p) for p in self.model.predict_proba(np.asarray(rows, dtype=float))[:, 1]]

    def predict(self, features: dict[str, float]) -> PredictionResult:
        x = to_vector(features)
        p = self._proba([x])[0]
        return PredictionResult(probability=p, risk_level=risk_level(p), factors=self.explain(features, x, p))

    def explain(self, features: dict[str, float], x: list[float], p: float, top: int = 6) -> list[dict[str, Any]]:
        """Вклад каждого признака: насколько изменятся log-odds риска, если заменить
        признак студента на среднее значение из обучающей выборки.
        Положительный вклад — признак повышает риск. Работает для любой модели.
        Log-odds вместо вероятности — чтобы объяснение работало и при риске 99%."""
        import math

        def logit(q: float) -> float:
            q = min(max(q, 1e-6), 1 - 1e-6)
            return math.log(q / (1 - q))

        if not self.means:
            return []
        rows, idx = [], []
        for i, name in enumerate(FEATURE_NAMES):
            if name in self.means and x[i] != self.means[name]:
                row = list(x)
                row[i] = float(self.means[name])
                rows.append(row)
                idx.append(i)
        if not rows:
            return []
        out = []
        for i, p_mean in zip(idx, self._proba(rows)):
            name = FEATURE_NAMES[i]
            contribution = logit(p) - logit(p_mean)
            if abs(contribution) >= 0.05:
                out.append({"feature": name, "value": round(features[name], 3), "mean": round(float(self.means[name]), 3),
                            "contribution": round(contribution, 4)})
        out.sort(key=lambda f: abs(f["contribution"]), reverse=True)
        return out[:top]


_lock = threading.Lock()
_cached: tuple[float, Predictor] | None = None


def _paths() -> tuple[Path, Path]:
    d = Path(get_settings().model_dir)
    return d / MODEL_FILE, d / META_FILE


def model_files_exist() -> bool:
    m, j = _paths()
    return m.exists() and j.exists()


def read_meta() -> dict | None:
    _, j = _paths()
    if not j.exists():
        return None
    return json.loads(j.read_text(encoding="utf-8"))


def get_predictor(reload: bool = False) -> Predictor:
    """Возвращает загруженную модель (с кэшем; перечитывает файл, если он изменился)."""
    global _cached
    m, j = _paths()
    if not (m.exists() and j.exists()):
        raise ModelNotReady(
            "Модель ещё не обучена: положите model.joblib и model_meta.json в папку model_artifacts",
            {"model_dir": str(m.parent)},
        )
    mtime = max(m.stat().st_mtime, j.stat().st_mtime)
    with _lock:
        if reload or _cached is None or _cached[0] != mtime:
            import joblib

            try:
                model = joblib.load(m)
                meta = json.loads(j.read_text(encoding="utf-8"))
            except Exception as exc:  # повреждённый файл не должен ронять сервер
                raise ModelNotReady(f"Не удалось загрузить модель: {exc}") from exc
            if not hasattr(model, "predict_proba"):
                raise ModelNotReady("У модели нет метода predict_proba()")
            _cached = (mtime, Predictor(model, meta))
        return _cached[1]


def reset_cache() -> None:
    global _cached
    with _lock:
        _cached = None
