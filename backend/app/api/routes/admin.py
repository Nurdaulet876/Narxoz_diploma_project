from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import admin_only, current_user, require, staff
from app.db.session import get_db
from app.models import User
from app.repositories.repos import MiscRepo, paginate
from app.schemas.common import Page
from app.schemas.schemas import (
    AdminDashboardOut,
    AuditOut,
    ImportJobOut,
    ModelInfoOut,
    NotificationOut,
    TeacherDashboardOut,
    UserAdminOut,
    UserCreateIn,
    UserOut,
    UserUpdateIn,
)
from app.services import dashboard_service as ds
from app.services import user_service as us

router = APIRouter(tags=["Dashboards & admin"])


@router.get("/dashboard/teacher", response_model=TeacherDashboardOut)
def teacher_dashboard(user: User = Depends(staff), db: Session = Depends(get_db)):
    return ds.teacher_dashboard(db, user)


@router.get("/dashboard/admin", response_model=AdminDashboardOut)
def admin_dashboard(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return ds.admin_dashboard(db)


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(user: User = Depends(require("teacher", "admin")), db: Session = Depends(get_db)):
    return ds.notification_list(db, user)


@router.get("/notifications/unread-count")
def unread(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"count": MiscRepo(db).unread_count(user.id)}


@router.post("/notifications/{nid}/read", status_code=204)
def read_one(nid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ds.mark_read(db, user, nid)
    return Response(status_code=204)


@router.post("/notifications/read-all", status_code=204)
def read_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ds.mark_read(db, user, None)
    return Response(status_code=204)


# ---------- Пользователи ----------
@router.get("/admin/users", response_model=Page[UserAdminOut])
def users(search: str | None = None, role: str | None = None, page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=200),
          _: User = Depends(admin_only), db: Session = Depends(get_db)):
    items, total, page, pages = us.list_users(db, search, role, page, size)
    return Page(items=items, total=total, page=page, pages=pages, size=size)


@router.get("/admin/teachers", response_model=list[UserOut], summary="Список преподавателей (для формы курса)")
def teachers(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    items, *_ = us.list_users(db, None, "teacher", 1, 500)
    return items


@router.post("/admin/users", response_model=UserOut, status_code=201)
def create_user(data: UserCreateIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return us.create_user(db, admin, data)


@router.put("/admin/users/{uid}", response_model=UserOut)
def update_user(uid: int, data: UserUpdateIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return us.update_user(db, admin, uid, data)


@router.post("/admin/users/{uid}/toggle-active", response_model=UserOut)
def toggle(uid: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return us.toggle_active(db, admin, uid)


@router.delete("/admin/users/{uid}", status_code=204)
def delete_user(uid: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    us.delete_user(db, admin, uid)
    return Response(status_code=204)


# ---------- Журналы ----------
@router.get("/admin/imports", response_model=list[ImportJobOut])
def imports(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return MiscRepo(db).imports()


@router.get("/admin/audit", response_model=Page[AuditOut])
def audit_log(search: str | None = None, page: int = Query(1, ge=1), size: int = Query(15, ge=1, le=100),
              _: User = Depends(admin_only), db: Session = Depends(get_db)):
    items, total, page, pages = paginate(db, MiscRepo(db).audit_search(search), page, size)
    return Page(items=[AuditOut.model_validate(a) for a in items], total=total, page=page, pages=pages, size=size)


# ---------- Модель ----------
@router.get("/admin/model", response_model=ModelInfoOut)
def model(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return ds.model_info(db)


@router.post("/admin/model/reload", summary="Загрузить модель из model_artifacts и пересчитать все прогнозы")
def reload_model(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    version, updated = ds.reload_model(db, admin)
    return {"version": version, "predictions_updated": updated}
