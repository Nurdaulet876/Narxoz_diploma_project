"""Курсы, студенты на курсе, активность, заметки."""
from sqlalchemy.orm import Session

from app.core.errors import Conflict, ValidationFailed
from app.core.security import hash_password
from app.ml.features import compute_features
from app.ml.predictor import get_predictor
from app.models import ActivityRecord, Course, Enrollment, Note, User
from app.repositories.repos import CourseRepo, EnrollmentRepo, MiscRepo, PredictionRepo, UserRepo, paginate
from app.schemas.schemas import (
    ActivityIn,
    ActivityOut,
    CourseDetailOut,
    CourseIn,
    CourseOut,
    EnrollIn,
    EnrollmentDetailOut,
    NoteIn,
    NoteOut,
    PredictionOut,
    StudentCourseOut,
    StudentRow,
    UserOut,
)
from app.services import prediction_service as ps
from app.services.common import audit, risk_stats

DEFAULT_STUDENT_PASSWORD = "study123"


def course_out(db: Session, c: Course) -> CourseOut:
    ids = [e.id for e in c.enrollments]
    return CourseOut.model_validate(c).model_copy(update={"teacher_name": c.teacher.full_name if c.teacher else "",
                                                           "stats": risk_stats(db, ids)})


# ---------- Курсы ----------
def list_courses(db: Session, user: User, q, lms, sort, page, size):
    stmt = CourseRepo(db).search(None if user.role == "admin" else user.id, q, lms, sort)
    items, total, page, pages = paginate(db, stmt, page, size)
    return [course_out(db, c) for c in items], total, page, pages


def course_detail(db: Session, c: Course) -> CourseDetailOut:
    avg = EnrollmentRepo(db).course_weekly_avg(c.id)
    base = course_out(db, c)
    return CourseDetailOut(**base.model_dump(), weekly_avg_clicks=avg, max_week=len(avg))


def _teacher_id(db: Session, user: User, data: CourseIn) -> int:
    if user.role != "admin":
        return user.id
    t = UserRepo(db).get(data.teacher_id or 0)
    if not t or t.role != "teacher":
        raise ValidationFailed("Выберите преподавателя", {"teacher_id": "Выберите преподавателя"})
    return t.id


def create_course(db: Session, user: User, data: CourseIn) -> Course:
    if CourseRepo(db).by_code(data.code):
        raise Conflict("Курс с таким кодом уже существует", {"code": "Код уже занят"})
    c = Course(code=data.code, title=data.title, lms=data.lms, term=data.term, teacher_id=_teacher_id(db, user, data))
    db.add(c)
    audit(db, user, "Создан курс", c.code)
    db.commit()
    db.refresh(c)
    return c


def update_course(db: Session, user: User, c: Course, data: CourseIn) -> Course:
    other = CourseRepo(db).by_code(data.code)
    if other and other.id != c.id:
        raise Conflict("Курс с таким кодом уже существует", {"code": "Код уже занят"})
    c.code, c.title, c.lms, c.term = data.code, data.title, data.lms, data.term
    c.teacher_id = _teacher_id(db, user, data) if user.role == "admin" else c.teacher_id
    audit(db, user, "Изменён курс", c.code)
    db.commit()
    db.refresh(c)
    return c


def delete_course(db: Session, user: User, c: Course) -> None:
    code = c.code
    db.delete(c)
    audit(db, user, "Удалён курс", code)
    db.commit()


# ---------- Студенты на курсе ----------
def list_students(db: Session, c: Course, q, risk, sort, page, size):
    enrollments = EnrollmentRepo(db).for_course(c.id)
    latest = PredictionRepo(db).latest_map([e.id for e in enrollments])
    rows = []
    for e in enrollments:
        f = compute_features(e.activities)
        p = latest.get(e.id)
        rows.append(StudentRow(enrollment_id=e.id, student_id=e.student_id, full_name=e.student.full_name, email=e.student.email,
                               probability=p.probability if p else None, risk_level=p.risk_level if p else "none",
                               avg_score=f["avg_score"] if f and f["n_scored"] else None,
                               avg_clicks=f["avg_clicks"] if f else None, days_since_last=f["days_since_last"] if f else None))
    if q:
        s = q.strip().lower()
        rows = [r for r in rows if s in r.full_name.lower() or s in r.email.lower()]
    if risk:
        rows = [r for r in rows if r.risk_level == risk]
    keys = {
        "risk_desc": lambda r: -(r.probability if r.probability is not None else -1),
        "risk_asc": lambda r: r.probability if r.probability is not None else 2,
        "name": lambda r: r.full_name.lower(),
        "score": lambda r: r.avg_score if r.avg_score is not None else 101,
    }
    rows.sort(key=keys.get(sort, keys["risk_desc"]))
    total = len(rows)
    pages = max(1, -(-total // size))
    page = min(max(1, page), pages)
    return rows[(page - 1) * size: page * size], total, page, pages


def enroll(db: Session, user: User, c: Course, data: EnrollIn) -> Enrollment:
    s = UserRepo(db).by_email(data.email)
    if s and s.role != "student":
        raise Conflict("Этот email принадлежит не студенту", {"email": "Пользователь не является студентом"})
    if not s:
        if not data.full_name:
            raise ValidationFailed("Для нового студента укажите имя", {"full_name": "Для нового студента укажите имя"})
        s = User(email=data.email, full_name=data.full_name, role="student", password_hash=hash_password(DEFAULT_STUDENT_PASSWORD))
        db.add(s)
        db.flush()
        audit(db, user, "Создан студент", s.email)
    if EnrollmentRepo(db).find(s.id, c.id):
        raise Conflict("Студент уже записан на курс", {"email": "Уже записан на этот курс"})
    e = Enrollment(student_id=s.id, course_id=c.id)
    db.add(e)
    audit(db, user, "Студент записан на курс", f"{s.full_name} → {c.code}")
    db.commit()
    return e


def unenroll(db: Session, user: User, e: Enrollment) -> None:
    detail = f"{e.student.full_name} — {e.course.code}"
    db.delete(e)
    audit(db, user, "Студент исключён с курса", detail)
    db.commit()


def enrollment_detail(db: Session, user: User, e: Enrollment) -> EnrollmentDetailOut:
    preds = PredictionRepo(db)
    hist = preds.history(e.id)
    notes = [] if user.role == "student" else [
        NoteOut.model_validate(n).model_copy(update={"author_name": n.author.full_name if n.author else None})
        for n in MiscRepo(db).notes(e.id)
    ]
    return EnrollmentDetailOut(
        enrollment_id=e.id, enrolled_at=e.enrolled_at, student=UserOut.model_validate(e.student),
        course=course_out(db, e.course), activities=[ActivityOut.model_validate(a) for a in e.activities],
        features=compute_features(e.activities), prediction=PredictionOut.model_validate(hist[-1]) if hist else None,
        history=[PredictionOut.model_validate(p) for p in hist], weekly_avg_clicks=EnrollmentRepo(db).course_weekly_avg(e.course_id),
        notes=notes, model_ready=ps.model_ready(),
    )


def my_courses(db: Session, student: User) -> list[StudentCourseOut]:
    out = []
    for e in EnrollmentRepo(db).for_student(student.id):
        p = PredictionRepo(db).latest(e.id)
        out.append(StudentCourseOut(enrollment_id=e.id, course=course_out(db, e.course),
                                    activities=[ActivityOut.model_validate(a) for a in e.activities],
                                    features=compute_features(e.activities), prediction=PredictionOut.model_validate(p) if p else None,
                                    weekly_avg_clicks=EnrollmentRepo(db).course_weekly_avg(e.course_id)))
    return out


# ---------- Активность ----------
def _after_change(db: Session, e: Enrollment) -> None:
    db.flush()
    db.refresh(e)
    ps.try_predict_many(db, [e])


def add_activity(db: Session, user: User, e: Enrollment, data: ActivityIn) -> ActivityRecord:
    if any(a.week == data.week for a in e.activities):
        raise Conflict(f"Запись за неделю {data.week} уже существует", {"week": "Эта неделя уже есть — измените существующую запись"})
    rec = ActivityRecord(enrollment_id=e.id, **data.model_dump())
    db.add(rec)
    audit(db, user, "Добавлена активность", f"{e.student.full_name}, неделя {data.week}")
    _after_change(db, e)
    db.commit()
    return rec


def update_activity(db: Session, user: User, e: Enrollment, rec: ActivityRecord, data: ActivityIn) -> ActivityRecord:
    if any(a.week == data.week and a.id != rec.id for a in e.activities):
        raise Conflict(f"Запись за неделю {data.week} уже существует", {"week": "Эта неделя уже есть"})
    for k, v in data.model_dump().items():
        setattr(rec, k, v)
    audit(db, user, "Изменена активность", f"{e.student.full_name}, неделя {data.week}")
    _after_change(db, e)
    db.commit()
    return rec


def delete_activity(db: Session, user: User, e: Enrollment, rec: ActivityRecord) -> None:
    week = rec.week
    db.delete(rec)
    audit(db, user, "Удалена активность", f"{e.student.full_name}, неделя {week}")
    _after_change(db, e)
    db.commit()


# ---------- Заметки ----------
def save_note(db: Session, user: User, e: Enrollment, data: NoteIn, note: Note | None = None) -> Note:
    if note is None:
        note = Note(enrollment_id=e.id, author_id=user.id, **data.model_dump())
        db.add(note)
        audit(db, user, "Добавлена заметка", e.student.full_name)
    else:
        note.kind, note.status, note.text = data.kind, data.status, data.text
        audit(db, user, "Изменена заметка", e.student.full_name)
    db.commit()
    db.refresh(note)
    return note


def delete_note(db: Session, user: User, note: Note) -> None:
    db.delete(note)
    audit(db, user, "Удалена заметка")
    db.commit()


def export_csv(db: Session, c: Course) -> str:
    rows, *_ = list_students(db, c, None, None, "risk_desc", 1, 100000)
    lines = ["student,email,risk_probability,risk_level,avg_score,avg_clicks_per_week"]
    for r in rows:
        name = r.full_name.replace('"', "'")
        lines.append(",".join([f'"{name}"', r.email, "" if r.probability is None else f"{r.probability:.3f}", r.risk_level,
                               "" if r.avg_score is None else f"{r.avg_score:.0f}", "" if r.avg_clicks is None else f"{r.avg_clicks:.0f}"]))
    return "\n".join(lines)


def recalculate(db: Session, user: User, c: Course):
    get_predictor()  # 503, если модели нет
    enrollments = EnrollmentRepo(db).for_course(c.id)
    updated, new_high = ps.predict_many(db, enrollments)
    audit(db, user, "Пересчёт прогнозов", f"{c.code}: {updated} студентов")
    db.commit()
    return updated, new_high
