from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import staff
from app.core.config import get_settings
from app.core.errors import ValidationFailed
from app.db.session import get_db
from app.models import User
from app.schemas.common import Page
from app.schemas.schemas import CourseDetailOut, CourseIn, CourseOut, EnrollIn, ImportResultOut, RecalcOut, StudentRow
from app.services import course_service as cs
from app.services import import_service, pdf_service
from app.services.common import get_course_for

router = APIRouter(prefix="/courses", tags=["Courses"])


@router.get("", response_model=Page[CourseOut], summary="Список курсов (поиск, фильтр, сортировка, пагинация)")
def list_courses(search: str | None = None, lms: str | None = None, sort: str = "code",
                 page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=100),
                 user: User = Depends(staff), db: Session = Depends(get_db)):
    items, total, page, pages = cs.list_courses(db, user, search, lms, sort, page, size)
    return Page(items=items, total=total, page=page, pages=pages, size=size)


@router.post("", response_model=CourseOut, status_code=201)
def create_course(data: CourseIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    return cs.course_out(db, cs.create_course(db, user, data))


@router.get("/{course_id}", response_model=CourseDetailOut)
def get_course(course_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    return cs.course_detail(db, get_course_for(db, user, course_id))


@router.put("/{course_id}", response_model=CourseOut)
def update_course(course_id: int, data: CourseIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    c = get_course_for(db, user, course_id)
    return cs.course_out(db, cs.update_course(db, user, c, data))


@router.delete("/{course_id}", status_code=204)
def delete_course(course_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    cs.delete_course(db, user, get_course_for(db, user, course_id))
    return Response(status_code=204)


@router.get("/{course_id}/students", response_model=Page[StudentRow])
def list_students(course_id: int, search: str | None = None, risk: str | None = None, sort: str = "risk_desc",
                  page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=100),
                  user: User = Depends(staff), db: Session = Depends(get_db)):
    c = get_course_for(db, user, course_id)
    items, total, page, pages = cs.list_students(db, c, search, risk, sort, page, size)
    return Page(items=items, total=total, page=page, pages=pages, size=size)


@router.post("/{course_id}/students", status_code=201, summary="Записать студента (новый создаётся с паролем study123)")
def enroll(course_id: int, data: EnrollIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    e = cs.enroll(db, user, get_course_for(db, user, course_id), data)
    return {"enrollment_id": e.id}


@router.post("/{course_id}/import", response_model=ImportResultOut, summary="Импорт CSV-экспорта Moodle/Canvas")
async def import_csv(course_id: int, file: UploadFile = File(...), user: User = Depends(staff), db: Session = Depends(get_db)):
    c = get_course_for(db, user, course_id)
    raw = await file.read(get_settings().max_import_bytes + 1)
    if len(raw) > get_settings().max_import_bytes:
        raise ValidationFailed("Файл больше 2 МБ", {"file": "Максимальный размер — 2 МБ"})
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValidationFailed("Файл должен быть в кодировке UTF-8", {"file": "Сохраните CSV в UTF-8"})
    return import_service.import_activity(db, user, c, text, file.filename or "upload.csv")


@router.post("/{course_id}/recalculate", response_model=RecalcOut, summary="Пересчитать прогнозы курса")
def recalculate(course_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    updated, new_high = cs.recalculate(db, user, get_course_for(db, user, course_id))
    return RecalcOut(updated=updated, new_high_risk=new_high)


@router.get("/{course_id}/export", summary="Экспорт прогнозов курса в CSV")
def export(course_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    c = get_course_for(db, user, course_id)
    return Response(cs.export_csv(db, c), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{c.code}_predictions.csv"'})


@router.get("/{course_id}/export.pdf", summary="Экспорт прогнозов курса в PDF",
            responses={200: {"content": {"application/pdf": {}}, "description": "PDF-отчёт"}})
def export_pdf(course_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    c = get_course_for(db, user, course_id)
    return Response(pdf_service.export_pdf(db, c), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{c.code}_predictions.pdf"'})
