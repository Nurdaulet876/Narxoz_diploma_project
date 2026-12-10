"""Начальные данные: python -m app.seed [--if-empty] [--reset]

Создаёт администратора, 2 преподавателей, 36 студентов, 4 курса и 10 недель
синтетической активности в формате OULAD. Это демо-данные, а не реальные студенты.
Прогнозы считаются, только если модель уже обучена (model_artifacts/).
"""
import argparse
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text

from app.core.security import hash_password
from app.db.session import Base, SessionLocal
from app.models import ActivityRecord, AuditLog, Course, Enrollment, Note, User
from app.services import prediction_service as ps

NAMES = ["Нурлан Ахметов", "Айдана Серикбаева", "Алихан Омаров", "Дана Ким", "Ерлан Жумабаев", "Мадина Касымова", "Арман Смагулов",
         "Камила Ли", "Тимур Петров", "Асель Нурланова", "Даниял Ермеков", "Жанна Абдрахманова", "Руслан Бекмуратов", "Алина Попова",
         "Санжар Тулегенов", "Аружан Сулейменова", "Ильяс Мухамедов", "Диана Ибраимова", "Бекзат Оспанов", "Софья Волкова", "Максим Цой",
         "Томирис Байжанова", "Алибек Каримов", "Карина Ахмедова", "Ержан Сейткали", "Малика Рахимова", "Даулет Исаев", "Анель Утегенова",
         "Артём Соколов", "Айгерим Нуркенова", "Мирас Алиев", "Дильназ Ержанова", "Олжас Кенжебаев", "Виктория Ким", "Нурсултан Бекенов",
         "Жансая Тлеубаева"]


def gen_weeks(rng: random.Random, ability: float, weeks: int = 10) -> list[dict]:
    """Синтетическая недельная активность: чем ниже ability, тем меньше кликов и хуже оценки."""
    drop = rng.randint(4, 8) if ability < 0.3 and rng.random() < 0.65 else 99
    out = []
    for w in range(1, weeks + 1):
        off = w >= drop
        base = (15 + 85 * ability) * (0.7 + rng.random() * 0.6) * (0.04 if off else 1) * (1 - (0.025 * w if ability < 0.5 else 0))
        clicks = max(0, round(base))
        submitted = late = missed = 0
        score = None
        if w % 2 == 0:
            if off or rng.random() > 0.5 + 0.5 * ability:
                missed = 1
            else:
                submitted = 1
                late = 1 if rng.random() > 0.55 + 0.45 * ability else 0
                score = float(min(100, max(0, round(38 + 58 * ability + (rng.random() - 0.5) * 26))))
        out.append({"week": w, "clicks": clicks, "active_days": min(7, max(0, round(clicks / 13 + rng.random() * 1.4))),
                    "forum_clicks": round(clicks * (0.03 + 0.09 * ability) * rng.random() * 2),
                    "quiz_clicks": round(clicks * 0.2 * rng.random() * 1.5), "submitted": submitted, "late": late,
                    "missed": missed, "score": score})
    return out


def seed(db) -> None:
    rng = random.Random(20141)
    now = datetime.now(timezone.utc)
    pw = {"admin": hash_password("admin123"), "teacher": hash_password("teach123"), "student": hash_password("study123")}

    admin = User(email="admin@edu.kz", full_name="Айгерим Садыкова", role="admin", password_hash=pw["admin"])
    t1 = User(email="teacher@edu.kz", full_name="Динара Серикова", role="teacher", password_hash=pw["teacher"])
    t2 = User(email="p.ivanov@edu.kz", full_name="Павел Иванов", role="teacher", password_hash=pw["teacher"])
    students = [User(email="student@edu.kz" if i == 0 else f"s{i:03d}@student.edu.kz", full_name=n, role="student",
                     password_hash=pw["student"], created_at=now - timedelta(days=rng.randint(30, 140))) for i, n in enumerate(NAMES)]
    db.add_all([admin, t1, t2, *students])
    db.flush()

    courses = [
        Course(code="AAA-2014J", title="Основы программирования", lms="Moodle", term="2026 осень", teacher_id=t1.id),
        Course(code="BBB-2014J", title="Математический анализ", lms="Canvas", term="2026 осень", teacher_id=t1.id),
        Course(code="CCC-2014B", title="Базы данных", lms="Moodle", term="2026 осень", teacher_id=t2.id),
        Course(code="DDD-2014J", title="Веб-разработка", lms="Canvas", term="2026 осень", teacher_id=t2.id),
    ]
    db.add_all(courses)
    db.flush()

    enrollments = []
    for i, s in enumerate(students):
        a = rng.random()
        if i == 0:
            plan = [(courses[0], 0.36), (courses[2], 0.82)]
        else:
            plan = [(courses[i % 4], a)]
            if rng.random() < 0.5:
                c2 = courses[(i + 1 + rng.randint(0, 2)) % 4]
                if c2 is not plan[0][0]:
                    plan.append((c2, min(1.0, max(0.0, a + (rng.random() - 0.5) * 0.3))))
        for c, ability in plan:
            e = Enrollment(student_id=s.id, course_id=c.id, enrolled_at=now - timedelta(days=80))
            e.activities = [ActivityRecord(**w) for w in gen_weeks(rng, ability)]
            db.add(e)
            enrollments.append(e)
    db.flush()

    db.add(Note(enrollment_id=enrollments[0].id, author_id=t1.id, kind="email", status="done",
                text="Напомнила о дедлайне задания 4 и предложила консультацию в четверг."))
    db.add_all([
        AuditLog(user_id=admin.id, user_name=admin.full_name, action="Начальная загрузка данных", detail="seed: 4 курса, 36 студентов"),
    ])
    updated, _, ready = ps.try_predict_many(db, enrollments)
    db.commit()
    print(f"Seed: {len(students)} студентов, {len(courses)} курса, {len(enrollments)} записей. "
          f"Прогнозов: {updated}{'' if ready else ' (модель не обучена — прогнозы появятся после загрузки модели)'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--if-empty", action="store_true", help="заполнить только пустую базу")
    parser.add_argument("--reset", action="store_true", help="удалить все данные и заполнить заново (только для разработки!)")
    args = parser.parse_args()
    with SessionLocal() as db:
        if args.reset:
            if db.bind.dialect.name == "postgresql":  # очистка с обнулением счётчиков id
                names = ", ".join(t.name for t in Base.metadata.sorted_tables)
                db.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
            else:
                for table in reversed(Base.metadata.sorted_tables):
                    db.execute(table.delete())
            db.commit()
        if args.if_empty and db.scalar(select(User.id).limit(1)):
            print("Seed: база уже заполнена, пропускаю")
            return
        seed(db)


if __name__ == "__main__":
    main()
