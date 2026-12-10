"""Зависимости FastAPI: сессия БД, текущий пользователь, проверка ролей (middleware уровня маршрутов)."""
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User

bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise Unauthorized("Требуется авторизация")
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.ExpiredSignatureError:
        raise Unauthorized("Сессия истекла, войдите снова")
    except jwt.PyJWTError:
        raise Unauthorized("Недействительный токен")
    user = db.get(User, int(payload.get("sub", 0)))
    if not user:
        raise Unauthorized("Пользователь не найден")
    if not user.is_active:
        raise Forbidden("Учётная запись заблокирована")
    return user


def require(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise Forbidden("Недостаточно прав для этого действия")
        return user

    return dep


staff = require("teacher", "admin")
admin_only = require("admin")
student_only = require("student")
