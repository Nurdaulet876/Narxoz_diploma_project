from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import current_user, staff, student_only
from app.core.errors import NotFound
from app.db.session import get_db
from app.models import ActivityRecord, Note, User
from app.schemas.schemas import (
    ActivityIn,
    ActivityOut,
    EnrollmentDetailOut,
    NoteIn,
    NoteOut,
    PredictionOut,
    StudentCourseOut,
    WhatIfIn,
    WhatIfOut,
)
from app.services import course_service as cs
from app.services import prediction_service as ps
from app.services.common import get_enrollment_for

router = APIRouter(tags=["Students & predictions"])


@router.get("/enrollments/{eid}", response_model=EnrollmentDetailOut, summary="Карточка студента на курсе")
def detail(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cs.enrollment_detail(db, user, get_enrollment_for(db, user, eid))


@router.delete("/enrollments/{eid}", status_code=204, summary="Исключить студента с курса")
def unenroll(eid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    cs.unenroll(db, user, get_enrollment_for(db, user, eid, write=True))
    return Response(status_code=204)


@router.post("/enrollments/{eid}/predict", response_model=PredictionOut | None, summary="Пересчитать прогноз студента")
def predict(eid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    e = get_enrollment_for(db, user, eid, write=True)
    p = ps.predict_enrollment(db, e)
    db.commit()
    return p


@router.post("/enrollments/{eid}/what-if", response_model=WhatIfOut, summary="Симуляция «что если»")
def what_if(eid: int, data: WhatIfIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return ps.what_if(get_enrollment_for(db, user, eid), data)


@router.post("/enrollments/{eid}/activity", response_model=ActivityOut, status_code=201)
def add_activity(eid: int, data: ActivityIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    return cs.add_activity(db, user, get_enrollment_for(db, user, eid, write=True), data)


def _activity(db: Session, user: User, aid: int):
    rec = db.get(ActivityRecord, aid)
    if not rec:
        raise NotFound("Запись активности не найдена")
    return get_enrollment_for(db, user, rec.enrollment_id, write=True), rec


@router.put("/activity/{aid}", response_model=ActivityOut)
def update_activity(aid: int, data: ActivityIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    e, rec = _activity(db, user, aid)
    return cs.update_activity(db, user, e, rec, data)


@router.delete("/activity/{aid}", status_code=204)
def delete_activity(aid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    e, rec = _activity(db, user, aid)
    cs.delete_activity(db, user, e, rec)
    return Response(status_code=204)


@router.post("/enrollments/{eid}/notes", response_model=NoteOut, status_code=201)
def add_note(eid: int, data: NoteIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    n = cs.save_note(db, user, get_enrollment_for(db, user, eid, write=True), data)
    return NoteOut.model_validate(n).model_copy(update={"author_name": user.full_name})


def _note(db: Session, user: User, nid: int):
    n = db.get(Note, nid)
    if not n:
        raise NotFound("Заметка не найдена")
    return get_enrollment_for(db, user, n.enrollment_id, write=True), n


@router.put("/notes/{nid}", response_model=NoteOut)
def update_note(nid: int, data: NoteIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    e, n = _note(db, user, nid)
    n = cs.save_note(db, user, e, data, n)
    return NoteOut.model_validate(n).model_copy(update={"author_name": n.author.full_name if n.author else None})


@router.delete("/notes/{nid}", status_code=204)
def delete_note(nid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    _, n = _note(db, user, nid)
    cs.delete_note(db, user, n)
    return Response(status_code=204)


@router.get("/me/courses", response_model=list[StudentCourseOut], summary="Курсы и прогнозы текущего студента")
def my_courses(user: User = Depends(student_only), db: Session = Depends(get_db)):
    return cs.my_courses(db, user)
