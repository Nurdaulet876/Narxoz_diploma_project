# EduPredict — Student Performance Prediction from LMS Data

**Course:** Full Stack Development, final project (Narxoz University)
**Team:** Alibek Nurdaulet, Zhetkerbayev Assylzhan

## 1. Description

EduPredict is an early-warning web application. A teacher uploads weekly student activity exported from Moodle or Canvas; a machine-learning model trained on the open OULAD dataset estimates each student's probability of failing the course, explains which factors drive the risk, and suggests what the student can change.

## 2. Problem statement and target users

Struggling students are usually noticed too late — after the exam. The warning signs (fewer logins, missed or late assignments, low scores) already exist in the LMS, but nobody combines them into one signal.

**Target users:** university teachers who run courses in an LMS, their students, and the administrator who maintains the system.

## 3. Aim and objectives

**Aim:** detect at-risk students early enough for a teacher to intervene.

**Objectives:**
1. Import LMS activity as a weekly CSV and validate every row.
2. Compute a risk prediction per student with an explanation of the main factors.
3. Give teachers a ranked list of at-risk students and a place to log interventions.
4. Give students their own prediction, recommendations and a "what if" simulator.
5. Give administrators user management, model loading and audit logs.

## 4. Requirements

**Functional**

| # | Requirement | Where it is implemented |
| --- | --- | --- |
| F1 | Registration, sign-in, sign-out (JWT) | `/auth/*`, `AuthPage` |
| F2 | Three roles with different access | `api/deps.py`, route guards in `App.tsx` |
| F3 | CRUD: courses, users, weekly activity, notes | course, enrollment and admin routes |
| F4 | Related entities: user → course → enrollment → activity / predictions / notes | `models/entities.py` |
| F5 | Search, filters, sorting, pagination | course, student, user and audit lists |
| F6 | Client (Zod) and server (Pydantic) validation | `lib/validation.ts`, `schemas/` |
| F7 | Loading, empty, error, success, validation states | `components/feedback.tsx`, `ui.tsx` |
| F8 | Admin section | `/admin/*` pages |
| — | CSV import from LMS, CSV/PDF export | `import_service.py`, `pdf_service.py` |
| — | Risk prediction, explanation, recommendations, what-if | `ml/`, `prediction_service.py` |

**Non-functional**

- Security: bcrypt password hashes, JWT secret from env, role + ownership checks, ORM only (no raw SQL), no stack traces in responses, 2 MB import limit.
- Usability: responsive layout, keyboard navigation, labelled fields, light/dark theme.
- Maintainability: layered backend (routes → services → repositories), typed frontend, migrations, automated tests.
- Portability: the whole stack starts with one `docker compose up` command.

## 5. User roles

| Role | Can do |
| --- | --- |
| Student | Self-register; see own courses, risk prediction, factors, recommendations, activity history; use the what-if simulator. Read-only. |
| Teacher | Manage own courses; import CSV; enrol/remove students; edit weekly activity; recalculate predictions; write intervention notes; export CSV/PDF; receive high-risk notifications. |
| Administrator | Everything a teacher can do, for all courses; manage users (create, edit, block, delete); load the model; view import and activity logs. |

## 6. Main use-case scenarios

1. **Teacher imports data.** Opens a course → "Import from LMS" → uploads CSV → gets a report (rows loaded, row errors, students created, predictions recalculated, new high-risk students).
2. **Teacher reacts to risk.** Overview → "Need attention" → opens a student card → reads the risk factors → logs a note ("Call, planned").
3. **Student checks progress.** Signs in → "My prediction" → sees 41% (medium) and the top factors → moves the what-if sliders to see how submitting missed work would change the risk.
4. **Administrator updates the model.** Trains the model offline → Model page → "Load model and recalculate predictions" → all predictions are refreshed and the version is recorded.
5. **Administrator onboards a teacher.** Users → "+ User" with role Teacher → assigns a course to them.

## 7. Technologies and justification

| Layer | Technology | Why |
| --- | --- | --- |
| Frontend | React 18 + TypeScript + Vite | Component model, type safety, fast dev server and build |
| Data fetching | TanStack Query | Caching, loading/error states and refetch after mutations out of the box |
| Forms | React Hook Form + Zod | Declarative validation with the same rules as the server |
| Backend | FastAPI (Python 3.12) | Same language as the ML stack; automatic OpenAPI/Swagger; Pydantic validation |
| ORM / migrations | SQLAlchemy 2 + Alembic | Parameterised queries (SQL-injection safe), versioned schema |
| Database | PostgreSQL 16 | Reliable relational DB with JSON columns for factors and metrics |
| Auth | PyJWT + bcrypt | Stateless tokens, industry-standard password hashing |
| ML | scikit-learn (Random Forest), pandas, joblib | Strong on tabular data, gives feature importance, easy to serialise |
| Testing | pytest, Vitest + Testing Library, Playwright | Unit, API, component and end-to-end coverage |
| Deployment | Docker Compose, nginx | One-command reproducible local run |

## 8. System architecture

```mermaid
flowchart LR
  LMS["Moodle / Canvas<br/>CSV export"] -->|upload| FE
  subgraph Client
    FE["React SPA<br/>nginx :8080"]
  end
  subgraph Server["FastAPI :8000"]
    R["routes + deps<br/>(JWT, roles)"] --> S["services<br/>(business logic)"]
    S --> REPO["repositories<br/>(SQLAlchemy)"]
    S --> ML["ml/<br/>features + predictor"]
  end
  FE -->|"REST /api, JSON + Bearer JWT"| R
  REPO --> DB[("PostgreSQL :5432")]
  ML -->|joblib.load| ART[["model_artifacts/<br/>model.joblib + meta"]]
  OU[("OULAD")] --> TR["ml_training/train.py<br/>(offline)"] --> ART
```

Prediction flow: CSV → validated weekly rows in `activity_records` → 11 features (`compute_features`) → model probability → stored in `predictions` (history) → dashboards and notifications. A more detailed version is in `docs/architecture.md`.

## 9. Modules

**Backend (`backend/app/`)**

| Module | Responsibility |
| --- | --- |
| `api/routes/` | HTTP endpoints: `auth`, `courses`, `enrollments`, `admin` |
| `api/deps.py` | Token check and role guards (`current_user`, `staff`, `admin_only`) |
| `services/user_service.py` | Registration, login, profile, admin user management |
| `services/course_service.py` | Courses, enrolments, student lists, activity, notes, CSV export |
| `services/import_service.py` | CSV parsing, row validation, student creation, import log |
| `services/prediction_service.py` | Predictions, history, notifications, what-if simulation |
| `services/pdf_service.py` | PDF report of course predictions |
| `services/dashboard_service.py` | Teacher/admin dashboards, model status and reload |
| `ml/features.py`, `ml/predictor.py` | 11 features shared by the app and training; model loading and explanation |
| `core/` | Settings, security (bcrypt, JWT), unified error format |
| `seed.py` | Demo data |

**Frontend (`frontend/src/`)**: `api/` (HTTP client, endpoints, types), `auth/` (session), `components/` (layout, forms, states, charts, prediction blocks), `pages/` (13 screens), `lib/` (validation, formatting, recommendation texts).

**ML training (`backend/ml_training/`)**: `train.py` builds features from OULAD at weeks 3–15, splits by student, trains a Random Forest and saves `model.joblib` + `model_meta.json` with metrics.

## 10. Data model

10 tables; full ER diagram with all columns: `docs/er-diagram.md`.

```mermaid
erDiagram
  users ||--o{ courses : teaches
  users ||--o{ enrollments : "enrolled as student"
  courses ||--o{ enrollments : contains
  enrollments ||--o{ activity_records : "weekly activity"
  enrollments ||--o{ predictions : "prediction history"
  enrollments ||--o{ notes : interventions
  users ||--o{ notes : author
  users ||--o{ notifications : recipient
  courses ||--o{ import_jobs : imports
  users ||--o{ audit_log : actions
  model_versions {
    string version
    bool is_active
  }
```

Key decisions: `enrollments` is the many-to-many link between students and courses (unique pair); `activity_records` stores weekly aggregates in the same format as the CSV and the model features (unique per week); `predictions` is append-only, so risk history can be charted.

## 11. API documentation

Interactive Swagger: **http://localhost:8000/docs** · OpenAPI schema: `docs/openapi.json` · 45 operations, all under `/api`. Every endpoint except login, registration and health requires `Authorization: Bearer <token>`.

| Group | Main endpoints |
| --- | --- |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET/PATCH /auth/me`, `POST /auth/me/password` |
| Courses | `GET/POST /courses`, `GET/PUT/DELETE /courses/{id}`, `GET/POST /courses/{id}/students`, `POST /courses/{id}/import`, `POST /courses/{id}/recalculate`, `GET /courses/{id}/export`, `GET /courses/{id}/export.pdf` |
| Enrollments | `GET/DELETE /enrollments/{id}`, `POST /enrollments/{id}/predict`, `POST /enrollments/{id}/what-if`, activity and notes CRUD |
| Student | `GET /me/courses` |
| Dashboards | `GET /dashboard/teacher`, `GET /dashboard/admin`, notifications |
| Admin | users CRUD + `toggle-active`, `GET /admin/imports`, `GET /admin/audit`, `GET /admin/model`, `POST /admin/model/reload` |
| Health | `GET /health` |

Errors always use one format: `{"error": {"code": "...", "message": "...", "details": {...}}}` with status codes 401, 403, 404, 409, 422, 503.

## 12. Running locally

**With Docker (recommended):**

```bash
cp .env.example .env        # set JWT_SECRET
docker compose up --build
```

- Website: http://localhost:8080
- API + Swagger: http://localhost:8000/docs

On first start the backend applies migrations and loads demo data automatically.

**Without Docker** (Python 3.12+, Node 20+, PostgreSQL 16):

```bash
# backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # check DATABASE_URL
alembic upgrade head
python -m app.seed --if-empty
uvicorn app.main:app --reload

# frontend (second terminal)
cd frontend
npm install
npm run dev                       # http://localhost:5173, proxies /api to :8000
```

**Connecting the trained model:** put `model.joblib` and `model_meta.json` into `backend/model_artifacts/`, check them with `python -m app.ml.check`, then press "Load model and recalculate predictions" on the admin Model page.

## 13. Environment variables

| Variable | File | Purpose | Example |
| --- | --- | --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | `.env` (root) | Database created by the `db` container | `edupredict` |
| `DATABASE_URL` | `backend/.env` | SQLAlchemy connection string | `postgresql+psycopg2://edupredict:edupredict@localhost:5432/edupredict` |
| `JWT_SECRET` | both | Secret for signing tokens (≥ 32 chars) | random string |
| `JWT_EXPIRE_MINUTES` | `backend/.env` | Token lifetime | `720` (12 h) |
| `CORS_ORIGINS` | `backend/.env` | Allowed frontend origins | `http://localhost:5173,http://localhost:8080` |
| `MODEL_DIR` | `backend/.env` | Folder with model files | `model_artifacts` |
| `RISK_LOW_MAX`, `RISK_HIGH_MIN` | `backend/.env` | Risk level thresholds | `0.4`, `0.7` |
| `VITE_API_URL` | `frontend/.env` | API base URL | `/api` |

`.env` files are not committed; templates are in the `.env.example` files.

## 14. Database and seed commands

```bash
alembic upgrade head                 # create/upgrade the schema
alembic downgrade base               # drop the schema
python -m app.seed --if-empty        # demo data only if the DB is empty
python -m app.seed --reset           # wipe and recreate demo data (dev only)

# inside Docker
docker compose exec backend python -m app.seed --reset
```

Demo data: 1 admin, 2 teachers, 36 synthetic students, 4 courses, 10 weeks of activity each.

## 15. Tests

```bash
cd backend && pytest                       # 52 tests: unit + API/integration + auth/permissions
cd frontend && npm test                    # 12 tests: validation, formatting, components
cd frontend && npx playwright install chromium
E2E_BASE_URL=http://localhost:8080 npm run test:e2e   # 2 end-to-end tests, stack must be running
```

## 16. Production URL

Not deployed publicly. The project is evaluated locally with Docker Compose (http://localhost:8080).

## 17. Test accounts

| Role | Email | Password |
| --- | --- | --- |
| Administrator | admin@edu.kz | admin123 |
| Teacher | teacher@edu.kz | teach123 |
| Student | student@edu.kz | study123 |

Students created by CSV import also get the temporary password `study123`.

## 18. Known limitations and future work

**Limitations**
- Canvas and Moodle exports have to be converted to the project's weekly CSV format; there is no direct LMS API integration yet.
- The model is trained on OULAD (Open University, UK); accuracy on local university data is not validated.
- Notifications exist only inside the app (no email).
- Demo data is synthetic.

**Future improvements**
- Pull data directly through the Canvas REST API and Moodle web services on a schedule.
- Retrain and calibrate the model on the university's own historical data.
- Email alerts for teachers and students.
- Public deployment with HTTPS and CI/CD.

## 19. Team contributions

| Member | Contribution |
| --- | --- |
| Alibek Nurdaulet | Backend, model training and integration, functionality testing |
| Zhetkerbayev Assylzhan | Frontend, working with databases (PostgreSQL, pgAdmin), final presentation |

The full history of each member's work is visible in the Git commits and pull requests:
https://github.com/Nurdaulet876/Narxoz_diploma_project
