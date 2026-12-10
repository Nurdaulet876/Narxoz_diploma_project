"""Регистрация, вход, профиль и администрирование пользователей."""
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound, Unauthorized, ValidationFailed
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.repositories.repos import UserRepo, paginate
from app.schemas.schemas import (
    LoginIn,
    PasswordChangeIn,
    RegisterIn,
    TokenOut,
    UserAdminOut,
    UserCreateIn,
    UserOut,
    UserUpdateIn,
)
from app.services.common import audit


def _token(user: User) -> TokenOut:
    return TokenOut(access_token=create_access_token(user.id, user.role), user=UserOut.model_validate(user))


def register(db: Session, data: RegisterIn) -> TokenOut:
    """Самостоятельная регистрация доступна только студентам."""
    if UserRepo(db).by_email(data.email):
        raise Conflict("Пользователь с таким email уже существует", {"email": "Email уже зарегистрирован"})
    user = User(email=data.email, full_name=data.full_name, role="student", password_hash=hash_password(data.password))
    db.add(user)
    db.flush()
    audit(db, user, "Регистрация", user.email)
    db.commit()
    return _token(user)


def login(db: Session, data: LoginIn) -> TokenOut:
    user = UserRepo(db).by_email(data.email)
    if not user or not verify_password(data.password, user.password_hash):
        raise Unauthorized("Неверный email или пароль")
    if not user.is_active:
        raise Forbidden("Учётная запись заблокирована администратором")
    audit(db, user, "Вход в систему", user.email)
    db.commit()
    return _token(user)


def change_password(db: Session, user: User, data: PasswordChangeIn) -> None:
    if not verify_password(data.old_password, user.password_hash):
        raise AppError("Текущий пароль неверен", {"old_password": "Неверный пароль"})
    user.password_hash = hash_password(data.new_password)
    audit(db, user, "Изменён пароль", user.email)
    db.commit()


def update_profile(db: Session, user: User, full_name: str) -> User:
    user.full_name = full_name
    audit(db, user, "Изменено имя профиля", user.email)
    db.commit()
    return user


# ---------- Администрирование ----------
def list_users(db: Session, q: str | None, role: str | None, page: int, size: int):
    repo = UserRepo(db)
    items, total, page, pages = paginate(db, repo.search(q, role), page, size)
    out = []
    for u in items:
        links = repo.course_count(u.id) if u.role == "teacher" else repo.enrollment_count(u.id) if u.role == "student" else 0
        out.append(UserAdminOut.model_validate(u).model_copy(update={"links": links}))
    return out, total, page, pages


def create_user(db: Session, admin: User, data: UserCreateIn) -> User:
    if UserRepo(db).by_email(data.email):
        raise Conflict("Email уже используется", {"email": "Email уже используется"})
    u = User(email=data.email, full_name=data.full_name, role=data.role, password_hash=hash_password(data.password))
    db.add(u)
    audit(db, admin, "Создан пользователь", f"{u.email} ({u.role})")
    db.commit()
    return u


def update_user(db: Session, admin: User, user_id: int, data: UserUpdateIn) -> User:
    repo = UserRepo(db)
    u = repo.get(user_id)
    if not u:
        raise NotFound("Пользователь не найден")
    other = repo.by_email(data.email)
    if other and other.id != u.id:
        raise Conflict("Email уже используется", {"email": "Email уже используется"})
    if u.id == admin.id and data.role != "admin":
        raise ValidationFailed("Нельзя снять роль администратора с самого себя", {"role": "Нельзя изменить свою роль"})
    if u.role == "teacher" and data.role != "teacher" and repo.course_count(u.id):
        raise Conflict("У преподавателя есть курсы — сначала передайте их другому", {"role": "Есть закреплённые курсы"})
    if u.role == "student" and data.role != "student" and repo.enrollment_count(u.id):
        raise Conflict("Студент записан на курсы", {"role": "Сначала исключите студента с курсов"})
    u.full_name, u.email, u.role = data.full_name, data.email, data.role
    audit(db, admin, "Изменён пользователь", u.email)
    db.commit()
    return u


def toggle_active(db: Session, admin: User, user_id: int) -> User:
    u = UserRepo(db).get(user_id)
    if not u:
        raise NotFound("Пользователь не найден")
    if u.id == admin.id:
        raise ValidationFailed("Нельзя заблокировать самого себя")
    u.is_active = not u.is_active
    audit(db, admin, "Пользователь разблокирован" if u.is_active else "Пользователь заблокирован", u.email)
    db.commit()
    return u


def delete_user(db: Session, admin: User, user_id: int) -> None:
    repo = UserRepo(db)
    u = repo.get(user_id)
    if not u:
        raise NotFound("Пользователь не найден")
    if u.id == admin.id:
        raise ValidationFailed("Нельзя удалить самого себя")
    if repo.course_count(u.id):
        raise Conflict("У преподавателя есть курсы — сначала передайте их другому")
    email = u.email
    db.delete(u)
    audit(db, admin, "Удалён пользователь", email)
    db.commit()
