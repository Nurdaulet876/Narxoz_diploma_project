"""Unit-тесты: безопасность, пороги риска, парсер CSV, валидация схем."""
import jwt
import pytest
from pydantic import ValidationError

from app.core.errors import ValidationFailed
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.ml.predictor import risk_level
from app.schemas.schemas import CourseIn, RegisterIn
from app.services.import_service import parse_csv

HEADER = "email,name,week,clicks,active_days,forum_clicks,quiz_clicks,submitted,late,missed,score"


def test_password_hash_is_not_plain_and_verifies():
    h = hash_password("secret123")
    assert h != "secret123" and h.startswith("$2")
    assert verify_password("secret123", h)
    assert not verify_password("wrong123", h)


def test_jwt_roundtrip_and_tamper():
    t = create_access_token(7, "teacher")
    assert decode_access_token(t)["sub"] == "7"
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(t[:-2] + "xx")


@pytest.mark.parametrize("p,level", [(0.1, "low"), (0.39, "low"), (0.4, "medium"), (0.69, "medium"), (0.7, "high"), (0.99, "high")])
def test_risk_thresholds(p, level):
    assert risk_level(p) == level


def test_csv_valid_and_invalid_rows():
    text = "\n".join([HEADER, "a@x.kz,Анна,1,50,3,2,4,1,0,0,80", "bad,Б,1,50,9,0,0,1,2,0,105", "b@x.kz,Б,2,10,1,0,0,0,0,1,"])
    rows, errors = parse_csv(text)
    assert [r["email"] for r in rows] == ["a@x.kz", "b@x.kz"]
    assert rows[1]["score"] is None
    assert len(errors) == 1 and errors[0].startswith("Строка 3")


def test_csv_late_more_than_submitted():
    _, errors = parse_csv(HEADER + "\na@x.kz,А,1,5,1,0,0,0,1,0,")
    assert "late" in errors[0]


def test_csv_missing_columns():
    with pytest.raises(ValidationFailed) as exc:
        parse_csv("email,week\na@x.kz,1")
    assert "clicks" in exc.value.details["file"]


def test_course_code_normalized_and_validated():
    assert CourseIn(code="aaa-2014j", title="Курс", lms="Moodle", term="2026 осень").code == "AAA-2014J"
    with pytest.raises(ValidationError):
        CourseIn(code="AAA2014", title="Курс", lms="Moodle", term="2026 осень")


def test_weak_password_rejected():
    with pytest.raises(ValidationError):
        RegisterIn(full_name="Иван", email="i@x.kz", password="password")
