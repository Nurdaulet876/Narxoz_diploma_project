"""ORM-сущности. Импорт всех моделей здесь нужен Alembic для автогенерации миграций."""
from app.models.entities import (  # noqa: F401
    ActivityRecord,
    AuditLog,
    Course,
    Enrollment,
    ImportJob,
    ModelVersion,
    Note,
    Notification,
    Prediction,
    User,
)
