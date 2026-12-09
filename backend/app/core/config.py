"""Настройки приложения. Все значения читаются из переменных окружения (.env)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "EduPredict API"
    database_url: str = "postgresql+psycopg2://edupredict:edupredict@localhost:5432/edupredict"

    jwt_secret: str = "dev-only-secret-change-me-in-env-0123456789"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    # Папка, куда кладутся артефакты обученной модели (model.joblib, model_meta.json)
    model_dir: Path = BASE_DIR / "model_artifacts"

    # Пороги уровней риска (вероятность «не сдать курс»)
    risk_low_max: float = 0.4
    risk_high_min: float = 0.7

    max_import_bytes: int = 2_000_000

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
