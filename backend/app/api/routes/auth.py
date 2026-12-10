from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.session import get_db
from app.models import User
from app.schemas.schemas import LoginIn, PasswordChangeIn, ProfileIn, RegisterIn, TokenOut, UserOut
from app.services import user_service
from app.services.common import audit

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=TokenOut, status_code=201, summary="Регистрация студента")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    return user_service.register(db, data)


@router.post("/login", response_model=TokenOut, summary="Вход, возвращает JWT")
def login(data: LoginIn, db: Session = Depends(get_db)):
    return user_service.login(db, data)


@router.post("/logout", status_code=204, summary="Выход (клиент удаляет токен)")
def logout(user: User = Depends(current_user), db: Session = Depends(get_db)):
    audit(db, user, "Выход из системы", user.email)
    db.commit()
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(data: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return user_service.update_profile(db, user, data.full_name)


@router.post("/me/password", status_code=204)
def change_password(data: PasswordChangeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user_service.change_password(db, user, data)
    return Response(status_code=204)
