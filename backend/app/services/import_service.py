"""Импорт недельной активности из CSV-экспорта Moodle / Canvas."""
import csv
import io

from sqlalchemy.orm import Session

from app.core.errors import ValidationFailed
from app.core.security import hash_password
from app.models import ActivityRecord, Course, Enrollment, ImportJob, User
from app.repositories.repos import EnrollmentRepo, UserRepo
from app.schemas.common import EMAIL_RE
from app.schemas.schemas import ImportResultOut
from app.services import prediction_service as ps
from app.services.common import audit
from app.services.course_service import DEFAULT_STUDENT_PASSWORD

COLUMNS = ["email", "name", "week", "clicks", "active_days", "forum_clicks", "quiz_clicks", "submitted", "late", "missed", "score"]
LIMITS = {"week": (1, 20), "clicks": (0, 5000), "active_days": (0, 7), "forum_clicks": (0, 2000), "quiz_clicks": (0, 2000),
          "submitted": (0, 5), "late": (0, 5), "missed": (0, 5)}


def parse_csv(text: str) -> tuple[list[dict], list[str]]:
    """Разбирает CSV и проверяет каждую строку. Возвращает (корректные строки, список ошибок).
    Чистая функция без БД — покрыта unit-тестами."""
    text = text.lstrip("﻿").strip()
    if not text:
        raise ValidationFailed("Файл пуст", {"file": "Файл пуст"})
    reader = csv.DictReader(io.StringIO(text))
    header = [h.strip().lower() for h in (reader.fieldnames or [])]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise ValidationFailed("Неверный формат файла", {"file": "Не хватает колонок: " + ", ".join(missing)})
    reader.fieldnames = header
    rows, errors = [], []
    for i, raw in enumerate(reader, start=2):
        r = {k: (v or "").strip() for k, v in raw.items() if k}
        problems = []
        email = r.get("email", "").lower()
        if not EMAIL_RE.match(email):
            problems.append("email — некорректный")
        row = {"email": email, "name": r.get("name", "")}
        for col, (lo, hi) in LIMITS.items():
            v = r.get(col, "")
            if not v.isdigit() or not lo <= int(v) <= hi:
                problems.append(f"{col} — целое число от {lo} до {hi}")
            else:
                row[col] = int(v)
        score = r.get("score", "")
        if score == "":
            row["score"] = None
        else:
            try:
                row["score"] = float(score)
                if not 0 <= row["score"] <= 100:
                    raise ValueError
            except ValueError:
                problems.append("score — пусто или число от 0 до 100")
        if not problems and row["late"] > row["submitted"]:
            problems.append("late не может быть больше submitted")
        if problems:
            errors.append(f"Строка {i}: " + "; ".join(problems))
        else:
            rows.append(row)
    if not rows and not errors:
        raise ValidationFailed("В файле нет строк с данными", {"file": "Нужны заголовок и хотя бы одна строка"})
    return rows, errors


def import_activity(db: Session, user: User, course: Course, text: str, file_name: str) -> ImportResultOut:
    rows, errors = parse_csv(text)
    users, enrollments = UserRepo(db), EnrollmentRepo(db)
    touched: dict[int, Enrollment] = {}
    created = ok = 0
    for row in rows:
        s = users.by_email(row["email"])
        if s and s.role != "student":
            errors.append(f"{row['email']}: пользователь не является студентом")
            continue
        if not s:
            name = row["name"].strip()
            if not 2 <= len(name) <= 60:
                errors.append(f"{row['email']}: для нового студента нужно имя (2–60 символов)")
                continue
            s = User(email=row["email"], full_name=name, role="student", password_hash=hash_password(DEFAULT_STUDENT_PASSWORD))
            db.add(s)
            db.flush()
            created += 1
        e = touched.get(s.id) or enrollments.find(s.id, course.id)
        if not e:
            e = Enrollment(student_id=s.id, course_id=course.id)
            db.add(e)
            db.flush()
        values = {k: row[k] for k in LIMITS} | {"score": row["score"]}
        existing = next((a for a in e.activities if a.week == row["week"]), None)
        if existing:
            for k, v in values.items():
                setattr(existing, k, v)
        else:
            e.activities.append(ActivityRecord(**values))
        touched[s.id] = e
        ok += 1
    db.flush()
    updated, new_high, ready = ps.try_predict_many(db, list(touched.values()))
    status = "success" if not errors else ("partial" if ok else "failed")
    db.add(ImportJob(course_id=course.id, course_code=course.code, user_id=user.id, user_name=user.full_name,
                     file_name=file_name[:200], rows_ok=ok, rows_failed=len(errors), status=status, errors=errors[:200]))
    audit(db, user, "Импорт CSV", f"{course.code}: {ok} строк, ошибок {len(errors)}")
    db.commit()
    return ImportResultOut(rows_ok=ok, rows_failed=len(errors), errors=errors[:100], students_updated=len(touched),
                           students_created=created, predictions_updated=updated, new_high_risk=new_high, model_ready=ready)
