# Архитектура EduPredict

Трёхуровневая (three-tier) архитектура: клиент → сервер приложений → база данных.
ML-модель — часть серверного уровня: она обучается отдельно (офлайн, на OULAD) и
загружается бэкендом из файла.

```mermaid
flowchart LR
  subgraph Client["Уровень представления"]
    B["Браузер<br/>React SPA (Vite, TypeScript)<br/>React Router · TanStack Query · Zod"]
  end

  subgraph Server["Уровень приложения — FastAPI"]
    R["routes/<br/>REST-эндпоинты /api"] --> D["deps.py<br/>JWT, проверка ролей"]
    R --> S["services/<br/>бизнес-логика"]
    S --> REPO["repositories/<br/>доступ к БД (ORM)"]
    S --> ML["ml/<br/>features.py · predictor.py"]
    E["core/errors.py<br/>централизованные ошибки"]
  end

  subgraph Data["Уровень данных"]
    PG[("PostgreSQL")]
    ART[["model_artifacts/<br/>model.joblib + model_meta.json"]]
  end

  subgraph Offline["Офлайн-обучение (ml_training/)"]
    OU[("OULAD CSV")] --> TR["train.py<br/>scikit-learn"]
  end

  LMS["Moodle / Canvas<br/>CSV-экспорт"] -- "загрузка файла" --> B
  B -- "HTTP JSON + Bearer JWT" --> R
  REPO -- "SQLAlchemy" --> PG
  ML -- "joblib.load" --> ART
  TR -- "сохраняет" --> ART
  TR -. "использует те же признаки" .-> ML
```

## Поток данных прогноза

```mermaid
sequenceDiagram
  actor T as Преподаватель
  participant F as Frontend
  participant A as API (FastAPI)
  participant DB as PostgreSQL
  participant M as Модель

  T->>F: Загружает CSV из LMS
  F->>A: POST /api/courses/{id}/import
  A->>A: Валидация строк (import_service.parse_csv)
  A->>DB: Сохранить activity_records
  A->>A: compute_features() по неделям
  A->>M: predict_proba(признаки)
  M-->>A: вероятность риска
  A->>DB: predictions (+ notifications при переходе в high)
  A-->>F: Отчёт: строки, ошибки, пересчитано прогнозов
  F->>A: GET /api/courses/{id}/students
  A-->>F: Актуальный список с рисками
```

## Слои бэкенда

| Папка | Ответственность |
|---|---|
| `app/api/routes/` | HTTP-маршруты, коды ответов, схемы запросов/ответов |
| `app/api/deps.py` | Middleware уровня маршрутов: аутентификация JWT, проверка ролей |
| `app/services/` | Бизнес-логика: курсы, импорт, прогнозы, пользователи, дашборды |
| `app/repositories/` | Все запросы к БД через ORM |
| `app/models/` | Сущности SQLAlchemy |
| `app/schemas/` | Pydantic-схемы и серверная валидация |
| `app/core/` | Настройки из окружения, безопасность, обработка ошибок |
| `app/ml/` | Контракт признаков и загрузка модели |
| `ml_training/` | Обучение модели на OULAD (вне веб-сервера) |
