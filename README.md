# AI-Based Smart Complaint Classification & Resolution System

A modular campus complaint management platform that lets students submit and track complaints **without creating accounts**, while automatically classifying each complaint's **category**, **priority**, and **responsible department** using trained TF-IDF + Logistic Regression models. Admin and department staff manage triage, overrides, assignments, and resolutions through JWT-protected REST APIs backed by MySQL.

## Architecture Overview

```mermaid
flowchart LR
    Student["Student (No Login)"] -->|"POST /api/complaints"| API["Flask REST API (:5000)"]
    Student -->|"GET /api/complaints/track"| API
    Admin["Admin (JWT)"] -->|"List / Review / Assign / Analytics"| API
    Staff["Department Staff (JWT)"] -->|"View Assigned / Update Status"| API

    API -->|"Loaded once on startup"| ML["ML Models (Joblib)"]
    ML -->|"Category + Priority + Confidence"| API
    API -->|"1:1 category mapping"| Dept["Department Mapper"]
    API -->|"SQLAlchemy + PyMySQL"| DB[("MySQL 8.0 (:3306)")]
```

### Core Design Rules
- **No student registration or login** — students submit complaints publicly and track status by verifying `complaint_id` + `student_email`.
- **No student accounts or passwords** are stored in the database.
- **Role-based JWT auth** applies strictly to `Admin` and `Staff` accounts (`Werkzeug` password hashing).
- **Real ML inference only** — models load once at Flask startup. Missing model artifacts return HTTP `503` instead of hardcoded predictions.
- **Low-confidence review flagging** — predictions below `AI_CONFIDENCE_THRESHOLD` (default `0.55`) are flagged `needs_review = true` for Admin review.
- **Docker Compose & GitHub Actions** are intentionally excluded from this branch (handled separately by Member 3).

## Tech Stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.11+, Flask, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-Cors, Werkzeug, Gunicorn, Pillow |
| Database | MySQL 8.0 (`mysql+pymysql://`, InnoDB, `utf8mb4`) |
| Machine Learning | Scikit-learn, Pandas, TF-IDF Vectorizer, Logistic Regression, Joblib |
| Testing | Pytest (isolated in-memory SQLite by default, or `TEST_DATABASE_URL`) |
| Containers | `backend/Dockerfile` (`python:3.11-slim`), `database/Dockerfile` (`mysql:8.0`) |

## Project Structure

```text
Complaint_manager/
├── backend/
│   ├── app/
│   │   ├── ai/                    # Model loader, classifier, priority predictor, department mapper
│   │   ├── models/                # SQLAlchemy models (departments, staff, complaints, assignments, history)
│   │   ├── routes/                # Flask blueprints (public, auth, admin, staff)
│   │   ├── services/              # Business logic, validation, JWT/RBAC, analytics
│   │   ├── __init__.py            # App factory, error handlers, JWT callbacks, CLI commands
│   │   └── extensions.py          # Shared SQLAlchemy, JWTManager, CORS instances
│   ├── tests/                     # Pytest suite (22 tests)
│   ├── config.py                  # Environment-based Development/Production/Testing configs
│   ├── requirements.txt           # Backend & ML Python dependencies
│   ├── run.py                     # WSGI entry point (Gunicorn / local CLI)
│   └── Dockerfile                 # Production backend container (Gunicorn on 0.0.0.0:5000)
├── database/
│   ├── init.sql                   # Creates smart_complaint_system database
│   ├── schema.sql                 # Tables, FKs, CHECK constraints, indexes
│   ├── seed.sql                   # Idempotent seed for 5 canonical departments
│   └── Dockerfile                 # MySQL 8.0 container with ordered init scripts
├── frontend/                      # Reserved for frontend UI (Member 2)
├── ml/
│   ├── dataset/
│   │   ├── complaints.csv
│   │   └── smart_complaints_training_dataset.csv
│   ├── models/
│   │   ├── category_model.joblib
│   │   ├── priority_model.joblib
│   │   └── evaluation_metrics.json
│   ├── preprocess.py              # Text normalization & leakage-free stratified group splits
│   ├── train_model.py             # Training, evaluation, and Joblib export
│   └── evaluate_model.py          # Metrics report & unseen-phrasing smoke test
├── .dockerignore
├── .gitignore
└── README.md
```

## REST API Endpoints

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/health` | Public | Service health and `models_loaded` status |
| `POST` | `/api/complaints` | Public | Submit complaint (JSON or `multipart/form-data` with optional `image`, max 5 MB) |
| `GET` | `/api/complaints/track` | Public (verified) | Track single complaint with matching `complaint_id` + `email` query params |
| `POST` | `/api/auth/login` | Public | Admin/Staff login; returns Bearer JWT and safe user profile |
| `GET` | `/api/admin/complaints` | Admin | List complaints with pagination and filters (`category`, `priority`, `status`, `needs_review`) |
| `GET` | `/api/admin/complaints/<id>` | Admin | Full complaint details, AI confidence scores, assignments, and history |
| `PUT` | `/api/admin/complaints/<id>/review` | Admin | Override AI `category`, `priority`, or `department_id`; clears `needs_review` |
| `PUT` | `/api/admin/complaints/<id>/assign` | Admin | Assign complaint to matching-department `Staff` member (`Pending` → `Assigned`) |
| `GET` | `/api/admin/analytics` | Admin | Total, status, needs-review, category-wise, and priority-wise statistics |
| `GET` | `/api/staff/complaints` | Staff | List only complaints assigned to the authenticated staff member |
| `PUT` | `/api/staff/complaints/<id>/status` | Staff | Update assigned complaint to `In Progress` or `Resolved` (`remarks` required for `Resolved`) |

## Category → Department Mapping

| Predicted Category | Recommended Department |
|---|---|
| `Network` | `IT Support` |
| `Electrical` | `Electrical Maintenance` |
| `Infrastructure` | `Civil Maintenance` |
| `Cleanliness` | `Housekeeping` |
| `Other` | `General Administration` |

## Machine Learning Pipeline & Evaluation

Dataset: `ml/dataset/smart_complaints_training_dataset.csv` — 1,875 balanced rows built from **75 unique core complaint sentences** (5 per `category` × `priority` pair, repeated 25× with wrapper phrases).

Because a naive random split leaks identical core templates across train and test, evaluation uses **template-disjoint stratified group splitting** with vectorizers fit strictly on training folds:

| Split | Category Acc / Macro F1 | Priority Acc / Macro F1 |
|---|---|---|
| Held-out group split (15 unseen templates, 375 rows) | **0.6667 / 0.6867** | **0.4133 / 0.3858** |
| 5-fold stratified group CV (all 75 templates unseen) | **0.5995 (±0.0730) / 0.6071** | **0.5451 (±0.0977) / 0.5474** |
| Diagnostic random split *(contains template leakage)* | `1.0000` | `1.0000` |

Deployment pipelines in `ml/models/` are refit on all 75 templates **after** leakage-free evaluation. Adding more diverse real-world complaints to the dataset will improve generalization on unseen phrasing.

```powershell
python ml/train_model.py
python ml/evaluate_model.py
```

## Environment Variables

| Variable | Required In Prod | Default | Purpose |
|---|---|---|---|
| `FLASK_ENV` | No | `development` | `development`, `production`, or `testing` |
| `SECRET_KEY` | Yes | dev placeholder | Flask secret key |
| `JWT_SECRET_KEY` | Yes | dev placeholder | JWT signing key |
| `JWT_EXPIRES_HOURS` | No | `8` | Access token lifetime (hours) |
| `DATABASE_URL` | Yes (or `DB_*`) | constructed MySQL URI | Full SQLAlchemy DB URI |
| `DB_HOST` / `DB_PORT` / `DB_NAME` | Yes (if no `DATABASE_URL`) | `localhost` / `3306` / `smart_complaint_system` | MySQL connection parameters |
| `DB_USER` / `DB_PASSWORD` | Yes (if no `DATABASE_URL`) | — | MySQL credentials |
| `ML_MODELS_DIR` | No | `<repo>/ml/models` | Directory containing `.joblib` models |
| `AI_CONFIDENCE_THRESHOLD` | No | `0.55` | Threshold below which `needs_review` is set |
| `REQUIRE_MODELS_ON_STARTUP` | No | `false` | Fail startup immediately if models are missing |
| `UPLOAD_FOLDER` | No | `backend/uploads` | Directory for validated complaint images |
| `MAX_UPLOAD_SIZE_BYTES` | No | `5242880` | Max image upload size (5 MB) |
| `CORS_ORIGINS` | No | `*` | Comma-separated allowed origins |
| `TEST_DATABASE_URL` | No | `sqlite:///:memory:` | Isolated DB for Pytest (must differ from `DATABASE_URL`) |

## Running Locally (Windows PowerShell)

### Install Dependencies

```powershell
python -m pip install -r backend/requirements.txt
```

### Option A: Quick Start with SQLite (No MySQL Required)

```powershell
Set-Location backend
$env:FLASK_ENV = "development"
$env:DATABASE_URL = "sqlite:///d:/Complaint_manager/backend/local_dev.db"

flask --app run init-db
flask --app run create-user --name "Admin User" --email "admin@college.edu" --role Admin
flask --app run create-user --name "IT Tech" --email "it@college.edu" --role Staff --department "IT Support"

python run.py
```

### Option B: Run with MySQL

```powershell
Set-Location backend
$env:FLASK_ENV = "development"
$env:DB_HOST = "localhost"
$env:DB_PORT = "3306"
$env:DB_NAME = "smart_complaint_system"
$env:DB_USER = "<your-mysql-user>"
$env:DB_PASSWORD = "<your-mysql-password>"
$env:SECRET_KEY = "<your-secret-key>"
$env:JWT_SECRET_KEY = "<your-jwt-secret>"

flask --app run init-db
flask --app run create-user --name "Admin User" --email "admin@college.edu" --role Admin

python run.py
```

## Running Tests

```powershell
python -m pytest backend/tests -v
```

Uses an isolated in-memory SQLite database by default (does not modify production data). All **22 tests** pass covering submission, image validation, tracking verification, AI predictions, missing-model `503` handling, JWT auth, RBAC, admin overrides/assignments/analytics, and staff assignment isolation.

## Docker Builds (for Member 3 / Integration)

### Database Container (`mysql:8.0`)

```powershell
docker build -t smart-complaint-db ./database

docker run -d --name smart-complaint-db `
  -e MYSQL_ROOT_PASSWORD=<root-password> `
  -e MYSQL_USER=<app-user> `
  -e MYSQL_PASSWORD=<app-password> `
  -e MYSQL_DATABASE=smart_complaint_system `
  -p 3306:3306 `
  smart-complaint-db
```

### Backend + ML Container (Gunicorn on `0.0.0.0:5000`)

Build from the **repository root** so `ml/preprocess.py` and `ml/models/` are included in the build context:

```powershell
docker build -f backend/Dockerfile -t smart-complaint-backend .

docker run -d --name smart-complaint-backend `
  -e SECRET_KEY=<your-secret-key> `
  -e JWT_SECRET_KEY=<your-jwt-secret> `
  -e DB_HOST=<mysql-host> `
  -e DB_PORT=3306 `
  -e DB_NAME=smart_complaint_system `
  -e DB_USER=<app-user> `
  -e DB_PASSWORD=<app-password> `
  -p 5000:5000 `
  smart-complaint-backend
```

No credentials are hardcoded in any SQL seed file or Dockerfile.
