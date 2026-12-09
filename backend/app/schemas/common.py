import re
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    pages: int
    size: int


def v_email(v: str) -> str:
    v = (v or "").strip().lower()
    if not EMAIL_RE.match(v) or len(v) > 254:
        raise ValueError("Введите корректный email")
    return v


def v_name(v: str) -> str:
    v = (v or "").strip()
    if not 2 <= len(v) <= 60:
        raise ValueError("Имя: от 2 до 60 символов")
    return v


def v_password(v: str) -> str:
    if len(v or "") < 8 or not re.search(r"\d", v) or not re.search(r"[^\d\s]", v) or len(v) > 72:
        raise ValueError("Пароль: от 8 до 72 символов, буквы и хотя бы одна цифра")
    return v


def v_range(name: str, lo: int, hi: int):
    def check(v):
        if v is None or not (lo <= v <= hi):
            raise ValueError(f"{name}: целое число от {lo} до {hi}")
        return v

    return check
