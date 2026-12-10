"""Общие фикстуры. Тесты используют отдельную SQLite-базу и временную папку модели."""
import os
import random
import shutil
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="edupredict-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{TMP / 'test.db'}"
os.environ["MODEL_DIR"] = str(TMP / "model")
os.environ["JWT_SECRET"] = "test-secret-key-that-is-long-enough-123456"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.ml.predictor import reset_cache  # noqa: E402
from app.models import ActivityRecord, Course, Enrollment, User  # noqa: E402

MODEL_DIR = Path(os.environ["MODEL_DIR"])


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    shutil.rmtree(MODEL_DIR, ignore_errors=True)
    reset_cache()
    yield


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


@pytest.fixture
def client():
    return TestClient(app)


def make_user(db, email, role, password="pass1234", name=None, active=True) -> User:
    u = User(email=email, full_name=name or email.split("@")[0].title(), role=role, password_hash=hash_password(password), is_active=active)
    db.add(u)
    db.commit()
    return u


def token(client, email, password="pass1234") -> dict:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def world(db, client):
    """Админ, два преподавателя, два студента, по курсу у каждого преподавателя, 6 недель активности."""
    admin = make_user(db, "admin@test.kz", "admin")
    t1 = make_user(db, "t1@test.kz", "teacher")
    t2 = make_user(db, "t2@test.kz", "teacher")
    s1 = make_user(db, "s1@test.kz", "student")
    s2 = make_user(db, "s2@test.kz", "student")
    c1 = Course(code="AAA-2014J", title="Программирование", lms="Moodle", term="2026 осень", teacher_id=t1.id)
    c2 = Course(code="BBB-2014J", title="Матанализ", lms="Canvas", term="2026 осень", teacher_id=t2.id)
    db.add_all([c1, c2])
    db.flush()
    e1 = Enrollment(student_id=s1.id, course_id=c1.id)
    e2 = Enrollment(student_id=s2.id, course_id=c2.id)
    e1.activities = [ActivityRecord(week=w, clicks=70, active_days=5, forum_clicks=6, quiz_clicks=12, submitted=w % 2 == 0,
                                    score=85.0 if w % 2 == 0 else None) for w in range(1, 7)]
    e2.activities = [ActivityRecord(week=w, clicks=max(0, 30 - 6 * w), active_days=1, missed=int(w % 2 == 0)) for w in range(1, 7)]
    db.add_all([e1, e2])
    db.commit()
    return {
        "admin": admin, "t1": t1, "t2": t2, "s1": s1, "s2": s2, "c1": c1, "c2": c2, "e1": e1, "e2": e2,
        "h_admin": token(client, "admin@test.kz"), "h_t1": token(client, "t1@test.kz"), "h_t2": token(client, "t2@test.kz"),
        "h_s1": token(client, "s1@test.kz"), "h_s2": token(client, "s2@test.kz"),
    }


@pytest.fixture
def trained_model():
    """Маленькая модель только для тестов: обучается на синтетике за доли секунды.
    Настоящую модель обучает ml_training/train.py на OULAD."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    from app.ml.features import compute_features, to_vector
    from app.seed import gen_weeks
    from ml_training.train import evaluate, save_artifacts

    rng = random.Random(1)
    X, y = [], []
    for _ in range(300):
        a = rng.random()
        X.append(to_vector(compute_features(gen_weeks(rng, a, weeks=rng.randint(3, 10)))))
        y.append(1 if a < 0.4 else 0)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(X[:240], y[:240])
    save_artifacts(model, X[:240], evaluate(model, X[240:], y[240:]), "LogisticRegression (test)", MODEL_DIR, version="test-v1")
    reset_cache()
    yield MODEL_DIR
