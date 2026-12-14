# Модель данных (ER-диаграмма)

Схема создаётся миграцией `backend/alembic/versions/0001_initial_schema.py`.

```mermaid
erDiagram
  users ||--o{ courses : "ведёт (teacher_id)"
  users ||--o{ enrollments : "записан (student_id)"
  courses ||--o{ enrollments : "содержит"
  enrollments ||--o{ activity_records : "недельная активность"
  enrollments ||--o{ predictions : "история прогнозов"
  enrollments ||--o{ notes : "вмешательства"
  users ||--o{ notes : "автор"
  users ||--o{ notifications : "получатель"
  enrollments ||--o{ notifications : "о ком"
  courses ||--o{ import_jobs : "импорты"
  users ||--o{ audit_log : "действия"

  users {
    int id PK
    varchar email UK "индекс"
    varchar full_name
    varchar role "admin | teacher | student"
    varchar password_hash "bcrypt"
    bool is_active
    timestamptz created_at
  }
  courses {
    int id PK
    varchar code UK "AAA-2014J"
    varchar title
    varchar lms "Moodle | Canvas"
    varchar term
    int teacher_id FK "RESTRICT"
    timestamptz created_at
  }
  enrollments {
    int id PK
    int student_id FK "CASCADE"
    int course_id FK "CASCADE"
    timestamptz enrolled_at
  }
  activity_records {
    int id PK
    int enrollment_id FK "CASCADE"
    int week "UNIQUE(enrollment_id, week)"
    int clicks
    int active_days
    int forum_clicks
    int quiz_clicks
    int submitted
    int late
    int missed
    float score "NULL, если оценки нет"
  }
  predictions {
    int id PK
    int enrollment_id FK "CASCADE"
    varchar model_version
    int week
    float probability
    varchar risk_level "low | medium | high"
    json factors
    timestamptz created_at
  }
  model_versions {
    int id PK
    varchar version UK
    varchar algorithm
    json metrics
    bool is_active
    timestamptz loaded_at
  }
  notes {
    int id PK
    int enrollment_id FK
    int author_id FK "SET NULL"
    varchar kind
    varchar status
    text text
    timestamptz created_at
  }
  notifications {
    int id PK
    int user_id FK
    int enrollment_id FK
    varchar text
    bool is_read
    timestamptz created_at
  }
  import_jobs {
    int id PK
    int course_id FK "SET NULL"
    varchar course_code
    int user_id FK "SET NULL"
    varchar file_name
    int rows_ok
    int rows_failed
    varchar status
    json errors
    timestamptz created_at
  }
  audit_log {
    int id PK
    int user_id FK "SET NULL"
    varchar user_name
    varchar action
    varchar detail
    timestamptz created_at "индекс"
  }
```

**Ключевые решения**

* `enrollments` — связь «многие ко многим» между студентами и курсами; уникальность пары (студент, курс).
* `activity_records` хранит **недельные агрегаты** логов LMS — тот же формат, что в CSV-импорте и в признаках модели.
* `predictions` — история: новый прогноз не перезаписывает старый, поэтому виден график динамики риска.
* Индексы: email, код курса, внешние ключи, `(enrollment_id, created_at)` для последних прогнозов, `risk_level`, время в журнале.
* Пароли — только bcrypt-хеш; учётные данные БД — из переменных окружения.
