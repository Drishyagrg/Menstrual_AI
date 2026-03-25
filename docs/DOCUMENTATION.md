# Menstrual AI — Project Documentation

> Comprehensive documentation covering architecture, upgrades, API reference, ML pipeline, and setup instructions.

---

## Table of Contents

0. [Architecture Documentation Pack (Canonical)](#architecture-documentation-pack-canonical)
1. [Project Overview](#project-overview)
2. [Architecture](#architecture)
3. [Upgrades Summary](#upgrades-summary)
4. [Backend Setup](#backend-setup)
5. [Frontend Setup](#frontend-setup)
6. [Database (PostgreSQL)](#database-postgresql)
7. [API Reference](#api-reference)
8. [ML Pipeline](#ml-pipeline)
9. [Chatbot NLP](#chatbot-nlp)
10. [Emotional State Classification](#emotional-state-classification)
11. [Prediction Services](#prediction-services)
12. [Reminder System](#reminder-system)
13. [Environment Variables](#environment-variables)
14. [File-by-File Changelog](#file-by-file-changelog)

---

## Architecture Documentation Pack (Canonical)

The following documents are the canonical architecture set and should be used as the primary source of truth for architectural interpretation:

- `docs/ARCHITECTURE_EXECUTIVE.md` (panel/supervisor narrative, risk posture, implementation-vs-planned)
- `docs/ARCHITECTURE_TECHNICAL.md` (deep architecture map, ownership, request flows, mismatch register)
- `docs/AI_AGENT_HANDBOOK.md` (agent edit map, invariants, troubleshooting pathways)
- `docs/DIAGRAMS.md` (Mermaid context/container/flow/lifecycle diagrams)
- `API_CONTRACT.md` (endpoint contract reference)

### Supersession Note

To avoid conflicting guidance:

- Treat the architecture docs above as canonical for architecture decisions and module ownership.
- Keep this `DOCUMENTATION.md` as a broad project overview, setup guide, and high-level feature reference.
- If any architecture detail here conflicts with `ARCHITECTURE_TECHNICAL.md`, prefer the technical architecture doc and update this file in the next doc pass.

---

## Project Overview

Menstrual AI is a full-stack period tracking and health prediction application. It combines:

- **Django 6.0.1 + DRF** backend with PostgreSQL
- **React 19 + Vite** frontend
- **scikit-learn ML models** for cycle prediction (personalized, per-user training)
- **Rule-based emotional state classifier** (transparent, no training needed)
- **TF-IDF n-gram NLP chatbot** for health Q&A with intent chaining and emergency detection

Users can log periods, track daily symptoms, receive ML-powered predictions, chat with an NLP bot, get emotional-state classification, and manage reminders.

---

## Architecture

```
Mentrual_AI/
├── backend/
│   ├── core/              # Django project config (settings, urls, wsgi, decorators)
│   ├── apps/
│   │   ├── users/         # Auth (csrf/register/login/logout/me)
│   │   ├── cycles/        # Cycle CRUD, daily logs, ALL Django models, dashboard,
│   │   │                  #   chart data, emotional state, reminders, prediction pipeline
│   │   ├── predictions/   # Prediction summary & history API (delegates to cycles/services)
│   │   ├── reminders/     # Reminder status, all/today/dismiss APIs, email service
│   │   ├── chatbot/       # NLP chatbot (TF-IDF n-gram + cosine similarity + intent chaining)
│   │   └── ml_engine/     # ML models (Ridge, RF, SVR, EWMA) + rule-based emotional classifier
│   ├── (top-level training notebooks removed — see `backend/apps/ml_engine/`)
│   ├── schema.sql         # Raw PostgreSQL CREATE TABLE statements
│   └── .env               # Environment variables
├── frontend/
│   └── src/
│       ├── App.jsx         # Main React component (4 tabs)
│       ├── App.css         # Styles (glassmorphism + rose theme)
│       ├── api.js          # API service layer (fetch + CSRF wrappers, 18 functions)
│       ├── main.jsx        # Entry point (React Router + auth guards)
│       ├── context/
│       │   └── AuthContext.jsx  # Session auth state provider
│       └── pages/
│           ├── LoginPage.jsx    # Login form
│           └── RegisterPage.jsx # Registration form
├── docs/                   # Documentation
└── requirements.txt        # Python dependencies
```

### Request Flow

```
React Frontend  →  api.js (fetch + CSRF)  →  Django REST API
                                                ├── views.py (request handling)
                                                ├── services.py (business logic)
                                                └── ml_engine/ (ML inference)
                                                      ├── regression.py (Ridge/RF/SVR + tiered ensemble)
                                                      ├── ewma.py (smoothing)
                                                      ├── evaluation.py (MAE/RMSE evaluation)
                                                      ├── baseline_comparision.py (walk-forward comparison)
                                                      └── emotional_state.py (rule-based classifier)
```

### Auth Flow

```
main.jsx (BrowserRouter + AuthProvider)
  ├── GuestRoute → /login, /register
  ├── ProtectedRoute → /* (App.jsx)
  └── AuthContext.jsx
       ├── getMe() on mount (session restore)
       ├── loginUser() / registerUser() / logoutUser()
       └── CSRF cookie auto-fetched via api.js on module load
```

### Model Centralization

Core domain models are centralized in `cycles/models.py`. Note that `chatbot/models.py` now contains an `FAQ` model for DB-driven chatbot knowledge overrides.

For authoritative model ownership and exceptions, refer to `docs/ARCHITECTURE_TECHNICAL.md`.

### Endpoint Centralization

Daily logs, emotional state, and reminders are served from `cycles/` URLs (not `predictions/`). The `predictions/` app only provides `summary/` and `history/` endpoints, delegating to `cycles/services.run_full_prediction()`.

For endpoint behavior details and reconciliation notes, refer to `API_CONTRACT.md` and `docs/ARCHITECTURE_TECHNICAL.md`.

---

## Upgrades Summary

### 1. Prediction — Tiered Ensemble ML Models

**Before:** Single Ridge Regression model.
**After:** Tiered small-data ensemble with data-size-aware model activation.

- **Tiered strategy** (based on number of logged cycle lengths):
  - `n ≤ 2` → EWMA only (no ML)
  - `n = 3–4` → Ridge + EWMA
  - `n = 5–9` → Ridge + Random Forest + EWMA
  - `n ≥ 10` → Full ensemble: Ridge + RF + SVR + EWMA
- `ml_engine/regression.py` — Tiered model activation, inverse-MAE weighted averaging (including EWMA — no longer hardcoded), model caching (MD5-keyed, max 100 entries), tightened confidence thresholds (1.0/2.0)
- `cycles/services.py` — `run_full_prediction()` pipeline: trains → evaluates → saves Prediction + ModelMetrics to DB → auto-creates Reminders → auto-saves Suggestions → returns full response
- `predictions/views.py` — Delegates to `run_full_prediction()` (no duplicate logic), generates reminders via `reminders/services`
- `ml_engine/baseline_comparision.py` — Walk-forward evaluation comparing 6 methods
- **New endpoints:**
  - `GET /cycles/predict/` — full prediction with DB persistence
  - `GET /cycles/dashboard/` — all dashboard data in one API call
  - `GET /cycles/chart-data/` — cycle lengths + EWMA series for charts
  - `GET /cycles/model-comparison/` — MAE/RMSE comparison table
  - `GET /predictions/history/` — last 20 predictions for the user

### 2. Chatbot — TF-IDF NLP (Fully Upgraded)

**Before:** Simple keyword if/else matching.
**After:** TF-IDF n-gram (1,3) vectorization + cosine similarity with multi-layer processing pipeline.

- `chatbot/services.py` — Full NLP pipeline:
  1. **Emergency detection** — rule-based safety layer (runs before NLP)
  2. **Topic boundary detection** — rejects off-topic queries using `MEDICAL_TERMS` vocabulary
  3. **TF-IDF intent matching** — n-grams (1,3) for phrase-aware detection
  4. **Intent chaining** — context memory for short follow-up messages (resolves from last `ChatMessage.intent`)
  5. **Multi-level confidence scoring**: HIGH (>0.60), MEDIUM (0.35–0.60), LOW (<0.35)
  6. **Personalized responses** — humanized variability and cycle length interpretations
  7. **DB-driven FAQ** — admin-configurable FAQ entries override static knowledge
- `chatbot/knowledge.py` — `INTENT_CORPUS` with 10 intent categories (~100+ phrases), `FAQ_KNOWLEDGE` with 16 keyword entries, `MEDICAL_TERMS` topic vocabulary, `EMERGENCY_TERMS` safety detection
- **Response now includes `intent` + `confidence`** in JSON (persisted to `ChatMessage` for analytics)
- **Endpoint:** `GET /chatbot/chat/?message=<text>` (query parameter, not POST body)

### 3. Database — SQLite → PostgreSQL

**Before:** SQLite with Django ORM only.
**After:** PostgreSQL configured via environment variables + raw SQL schema.

- `core/settings.py` — PostgreSQL config from `.env`
- `schema.sql` — 9 CREATE TABLE statements + indexes + sample queries
- Tables: `users_userprofile`, `cycles_cyclerecord`, `cycles_dailylog`, `cycles_prediction`, `cycles_modelmetrics`, `cycles_reminder`, `cycles_suggestion`, `cycles_chatmessage`, `cycles_emotionalstate`
- **New model fields** (added via migrations 0006–0007):
  - `ChatMessage.intent` — stores detected intent for context memory / intent chaining
  - `ChatMessage.confidence_score` — stores TF-IDF confidence for analytics

### 4. Emotional State Classification

**Before:** Did not exist.
**After:** Pure rule-based classifier using cycle phase + selected emotions. **No ML, no training, no saved models** — matches our "small data learning" thesis.

- `ml_engine/emotional_state.py` — `EmotionalStateClassifier` class with `classify()`, `get_phase()`, `get_insights()`
- `cycles/views.py` — `emotional_state()` endpoint (`POST` to classify + save, `GET` for latest)
- `cycles/models.py` — `EmotionalState` Django model (stores selected_emotions, state, subtype, suggestion)
- Input: cycle_day (int) + selected_emotions (list of strings from 25 emotion options)
- Output: state, subtype, confidence (high/medium/low), reason, suggestion
- **Auto-classified on daily log save** — backend classifies emotional state when a daily log is posted

**Design Decision:** We chose rule-based classification over ML because:
1. **Matches our thesis** — No training data needed, works immediately
2. **More appropriate** — Emotions from selected options don't need complex ML
3. **Consistent** — Follows same "small data" philosophy as cycle prediction
4. **Transparent** — Users understand exactly why they got each classification

### 5. Cycle Phase Detection & Reproductive Health Tracking

**Before:** No phase awareness.
**After:** Cycle phase detection with ovulation estimation and PMS window tracking.

- `cycles/services.py` — New functions:
  - `get_current_cycle_phase(cycles)` → phase name + day number (menstrual 1–5, follicular 6–13, ovulation 14–16, luteal 17+)
  - `estimate_ovulation_date(predicted_next_start)` → 14 days before predicted next period
  - `get_pms_window(predicted_next_start)` → PMS start date + whether user is currently in PMS
- Phase info included in prediction responses and dashboard

### 6. Daily Log & Suggestion Engine

**Before:** No daily tracking.
**After:** Full daily log system with auto-classification and suggestion engine.

- `cycles/views.py` — `daily_log()` (POST: create/update + auto-classify emotional state; GET: today's log), `all_daily_logs()` (GET: all logs for Insights tab)
- `predictions/services.py` — `infer_daily_suggestions()` combined suggestion engine with 7 rule categories:
  1. Period reminder (ensemble-based)
  2. Period window ±1 day
  3. PMS window detection
  4. Ovulation window
  5. Mood + symptom based (from DailyLog)
  6. Cycle phase suggestion
  7. Cycle variability insight
- Saves suggestions once per day with duplicate prevention (`get_or_create`)

### 7. Reminder System (Fully Upgraded)

**Before:** Simple computed reminder string.
**After:** Full DB-backed reminder system with 5 reminder types, dismissal, and multiple endpoints.

- `reminders/services.py` — `generate_and_save_reminders()` creates 5 reminder types:
  - Ovulation window (~14 days before)
  - PMS window (7 days before)
  - 2-day before, 1-day before, same day
- `reminders/views.py` — 4 endpoints: `status/`, `all/`, `today/`, `dismiss/`
- `cycles/views.py` — `reminders()` endpoint (list pending + dismiss via cycles URL)
- Duplicate prevention with delete-and-recreate on each prediction
- Email notification via `send_suggestion_email()` (Gmail SMTP)

### 8. Frontend — Auth, Routing & API Expansion

**Before:** Simple single-page app with no authentication.
**After:** Full auth flow with session management, protected routes, and 18 API functions.

- `main.jsx` — React Router with `ProtectedRoute` and `GuestRoute` guards
- `context/AuthContext.jsx` — Session-based auth state provider
- `pages/LoginPage.jsx` — Login form (email + password)
- `pages/RegisterPage.jsx` — Registration form (username, email, password, confirm password, date of birth)
 - `pages/ResetPasswordPage.jsx` — Password reset UI (link from email)
- `api.js` — **18 exported API functions** covering auth, cycles, daily logs, emotional state, predictions, reminders, and chatbot
- `App.jsx` — 4 tabs: Log, Insights, Recommendations, Chatbot (emotional state auto-classified on daily log save, shown inline on Log page)
- Dual storage: `localStorage` (`periodTracker_v3`) + backend DB hydration on mount

### 9. Additional Fixes Applied

| Fix | File |
|-----|------|
| SECRET_KEY from env var | `settings.py` |
| DEBUG from env var | `settings.py` |
| All 6 apps registered in INSTALLED_APPS | `settings.py` |
| CORS configured with django-cors-headers | `settings.py` |
| DEFAULT_AUTO_FIELD set | `settings.py` |
| `api_login_required` decorator (returns 401 JSON) | `core/decorators.py` |
| Auto-creates `UserProfile` for superusers | `core/decorators.py` |
| Auth endpoints (csrf/register/login/logout/me) | `users/views.py`, `users/urls.py` |
| Model cache cleared on cycle add/delete | `cycles/views.py` |
| Frontend API service layer | `frontend/src/api.js` |
| Frontend connected to backend | `App.jsx` (all 4 tabs) |

---

## Backend Setup

### Prerequisites

- Python 3.10+
- PostgreSQL 14+

### Installation

```bash
# Clone project
cd Mentrual_AI

# Create virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
# Edit backend/.env with your PostgreSQL credentials

# Run migrations
cd backend
python manage.py makemigrations
python manage.py migrate

# Create superuser (optional)
python manage.py createsuperuser

# Start server
python manage.py runserver
```

Server runs at `http://localhost:8000`.

---

## Frontend Setup

### Prerequisites

- Node.js 18+

### Installation

```bash
cd frontend
npm install
npm run dev
```

Dev server runs at `http://localhost:5173`.

---

## Database (PostgreSQL)

### Configuration

Set these in `backend/.env`:

```env
DB_ENGINE=django.db.backends.postgresql
DB_NAME=menstrual_ai
DB_USER=postgres
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5432
```

### Raw SQL Schema

The file `schema.sql` contains all 9 CREATE TABLE statements. You can run them directly in psql:

```bash
psql -U postgres -d menstrual_ai -f schema.sql
```

Or use Django migrations (recommended):

```bash
cd backend
python manage.py migrate
```

### Key Tables

| Table | Purpose |
|-------|---------|
| `users_userprofile` | Extended user profile (date_of_birth, height_cm, weight_kg) |
| `cycles_cyclerecord` | Period start/end dates, flow intensity, symptoms per user |
| `cycles_dailylog` | Daily mood, energy, intensity, symptoms, notes |
| `cycles_prediction` | Stored predictions with confidence bounds & metrics |
| `cycles_modelmetrics` | MAE/RMSE per prediction for model comparison |
| `cycles_emotionalstate` | Emotional classification results per day (rule-based) |
| `cycles_reminder` | User reminders (ovulation, PMS, period countdown) |
| `cycles_suggestion` | Phase-aware lifestyle suggestions |
| `cycles_chatmessage` | Chat history (user + bot messages + intent + confidence_score) |

---

## API Reference

**Base URL:** `http://localhost:8000`

### Authentication

All endpoints except CSRF/register/login use session-based authentication via `@api_login_required` decorator (returns 401 JSON instead of 302 redirect).

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/auth/csrf/` | Set CSRF cookie | No |
| POST | `/auth/register/` | Create account (csrf_exempt) — email required | No |
| POST | `/auth/login/` | Login — email + password (csrf_exempt) | No |
| POST | `/auth/forgot-password/` | Request password reset (sends email) | No |
| POST | `/auth/reset-password/` | Reset password (submit uid + token + new password) | No |
| POST | `/auth/logout/` | Logout | Yes |
| GET | `/auth/me/` | Current user info + profile | Yes |

**Register request:**
```json
{ "username": "alice", "email": "alice@example.com", "password": "securepass123" }
```

**Register response:**
```json
{ "status": "registered", "user_id": 1, "email": "alice@example.com" }
```

**Login request:**
```json
{ "email": "alice@example.com", "password": "securepass123" }
```

**Login response:**
```json
{ "status": "logged_in", "user_id": 1, "email": "alice@example.com" }
```

**Forgot password (request reset):**
```json
{ "email": "alice@example.com" }
```

**Reset password (submit new password):**
```json
{ "uid": "<uid_from_email>", "token": "<token_from_email>", "password": "newsecurepass" }
```

### Cycles

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/cycles/my-cycles/` | List user's cycle records + stats (sorted by start_date) |
| POST | `/cycles/add/` | Create or update cycle record (by user + start_date) |
| POST | `/cycles/delete/` | Delete cycle record by start_date |
| GET | `/cycles/predict/` | Full ensemble prediction (saves to DB) |
| GET | `/cycles/dashboard/` | All dashboard data in one call |
| GET | `/cycles/chart-data/` | Cycle lengths + EWMA series for charts |
| GET | `/cycles/model-comparison/` | MAE/RMSE comparison table for all models |
| GET/POST | `/cycles/daily-log/` | GET: today's log; POST: create/update daily log |
| GET | `/cycles/daily-log/all/` | All daily logs for the user |
| GET/POST | `/cycles/emotional-state/` | GET: latest state; POST: classify + save |
| GET/POST | `/cycles/reminders/` | GET: pending reminders; POST: dismiss reminder |

**Create cycle request:**
```json
{
  "start_date": "2026-01-15",
  "period_length": 5,
  "end_date": "2026-01-20",
  "flow_intensity": "medium",
  "symptoms": ["cramps", "bloating"]
}
```

**Create cycle response:**
```json
{
  "status": "created",
  "cycle": {
    "id": 1,
    "start_date": "2026-01-15",
    "end_date": "2026-01-20",
    "flow_intensity": "medium",
    "symptoms": ["cramps", "bloating"]
  }
}
```

**My cycles response (GET):**
```json
{
  "cycles": [
    {
      "id": 1,
      "start_date": "2026-01-15",
      "end_date": "2026-01-20",
      "flow_intensity": "medium",
      "symptoms": ["cramps"]
    }
  ],
  "stats": {
    "mean_cycle_length": 28.5,
    "variability": 1.8,
    "variability_type": "Regular",
    "recent_trend": 0.5,
    "total_cycles": 5
  }
}
```

**Delete cycle request:**
```json
{ "start_date": "2026-01-15" }
```

**Dashboard response (GET /cycles/dashboard/):**
```json
{
  "cycles_logged": 6,
  "mean_cycle_length": 28.5,
  "variability": 1.8,
  "variability_type": "Regular",
  "current_phase": "follicular",
  "current_cycle_day": 10,
  "recent_trend": 0.5,
  "ewma_series": [28.0, 28.2, 28.4],
  "raw_cycle_lengths": [28, 29, 27, 28, 30],
  "latest_prediction": {
    "id": 42,
    "predicted_cycle_length": 28.5,
    "predicted_next_start_date": "2026-04-01",
    "ovulation_estimate": "2026-03-18",
    "pms_window_start": "2026-03-25",
    "currently_in_pms": false,
    "lower_confidence_bound": 26.2,
    "upper_confidence_bound": 30.8,
    "mae": 1.2,
    "rmse": 1.5,
    "created_at": "2026-03-07"
  },
  "latest_emotional_state": {
    "state": "positive",
    "subtype": "good mood",
    "suggestion": "Great mood! Perfect time for activities you enjoy!",
    "log_date": "2026-03-07"
  },
  "pending_reminders": [
    {
      "id": 1,
      "reminder_text": "Your next period is predicted around 2026-04-01.",
      "reminder_date": "2026-03-25",
      "status": "pending"
    }
  ],
  "last_daily_log": {
    "log_date": "2026-03-07",
    "mood": "happy",
    "energy": 7,
    "intensity": 3,
    "symptoms": ["cramps"],
    "notes": "Feeling good"
  }
}
```

**Chart data response (GET /cycles/chart-data/):**
```json
{
  "labels": ["Cycle 1", "Cycle 2", "Cycle 3"],
  "raw_cycle_lengths": [28, 29, 27],
  "ewma_series": [28.0, 28.4, 27.8],
  "mean": 28.0,
  "predicted_next": 28.5,
  "lower_ci": 26.2,
  "upper_ci": 30.8
}
```

### Predictions

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/predictions/summary/` | Full ensemble prediction pipeline (saves to DB, generates reminders) |
| GET | `/predictions/history/` | Last 20 predictions for the user |

**Prediction summary response (GET /predictions/summary/):**
```json
{
  "prediction_id": 42,
  "predicted_cycle_length": 28.5,
  "predicted_next_start_date": "2026-04-01",
  "ovulation_estimate": "2026-03-18",
  "pms_window_start": "2026-03-25",
  "currently_in_pms": false,
  "lower_confidence_bound": 26.2,
  "upper_confidence_bound": 30.8,
  "confidence": "high",
  "mae": 1.2,
  "rmse": 1.5,
  "current_phase": "follicular",
  "current_cycle_day": 10,
  "models_used": 4,
  "individual_models": {
    "ridge": { "prediction": 28.2, "weight": 0.83, "mae": 1.2, "rmse": 1.5 },
    "random_forest": { "prediction": 28.8, "weight": 1.11, "mae": 0.9, "rmse": 1.1 },
    "svr": { "prediction": 28.5, "weight": 1.00, "mae": 1.0, "rmse": 1.3 },
    "ewma": { "prediction": 28.4, "weight": 0.91, "mae": 1.1, "rmse": 1.4 }
  },
  "model_comparison": {
    "ridge": { "mae": 1.2, "rmse": 1.5 },
    "random_forest": { "mae": 0.9, "rmse": 1.1 },
    "svr": { "mae": 1.0, "rmse": 1.3 },
    "ewma": { "mae": 1.1, "rmse": 1.4 }
  },
  "cycles_logged": 12,
  "ewma_series": [28.0, 28.2, 28.4],
  "raw_cycle_lengths": [28, 29, 27, 28, 30],
  "reminders_generated": 5
}
```

**Prediction history response (GET /predictions/history/):**
```json
{
  "predictions": [
    {
      "id": 42,
      "predicted_cycle_length": 28.5,
      "predicted_next_start_date": "2026-04-01",
      "lower_confidence_bound": 26.2,
      "upper_confidence_bound": 30.8,
      "mae": 1.2,
      "rmse": 1.5,
      "created_at": "2026-03-07"
    }
  ],
  "total": 1
}
```

### Daily Log

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/cycles/daily-log/` | Create or update today's daily log (auto-classifies emotional state) |
| GET | `/cycles/daily-log/?date=YYYY-MM-DD` | Get log for a specific date (defaults to today) |
| GET | `/cycles/daily-log/all/` | Get all daily logs for the user |

**Daily log request (POST):**
```json
{
  "log_date": "2026-03-01",
  "mood": "happy",
  "energy": 7,
  "intensity": 3,
  "symptoms": ["cramps"],
  "notes": "Feeling good"
}
```

**Daily log response (POST — includes auto-classified emotional state):**
```json
{
  "status": "created",
  "log": {
    "log_date": "2026-03-01",
    "mood": "happy",
    "energy": 7,
    "intensity": 3,
    "symptoms": ["cramps"]
  },
  "emotional_state": {
    "classification": {
      "state": "positive",
      "subtype": "good mood",
      "confidence": "high",
      "reason": "Multiple positive emotions detected",
      "suggestion": "Great mood! Perfect time for activities you enjoy!"
    },
    "cycle_day": 14,
    "phase": "ovulation",
    "selected_emotions": ["happy"]
  }
}
```

**All daily logs response (GET /cycles/daily-log/all/):**
```json
{
  "daily_logs": [
    {
      "log_date": "2026-03-07",
      "mood": "happy",
      "energy": 7,
      "intensity": 3,
      "symptoms": ["cramps"],
      "notes": "Feeling good"
    }
  ]
}
```

### Emotional State

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/cycles/emotional-state/` | Get latest emotional state classification |
| POST | `/cycles/emotional-state/` | Classify from selected emotions + save |

**Emotional state request (POST):**
```json
{
  "selected_emotions": ["anxious", "tired"],
  "note": "feeling off today",
  "log_date": "2026-03-07"
}
```

**Emotional state response (POST):**
```json
{
  "status": "created",
  "emotional_state": {
    "state": "anxious",
    "subtype": "PMS-related anxiety",
    "confidence": "high",
    "suggestion": "Try deep breathing, herbal tea, or gentle exercise",
    "cycle_day": 22
  }
}
```

**Emotional state response (GET):**
```json
{
  "emotional_state": {
    "state": "anxious",
    "subtype": "PMS-related anxiety",
    "confidence_level": "high",
    "suggestion": "Try deep breathing, herbal tea, or gentle exercise",
    "log_date": "2026-03-07",
    "cycle_day": 22,
    "selected_emotions": ["anxious", "tired"]
  }
}
```

### Chatbot

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/chatbot/chat/?message=<text>` | Send message to NLP chatbot |

**Request:**
```
GET /chatbot/chat/?message=When%20is%20my%20next%20period%3F
```

**Response:**
```json
{
  "reply": "Your next period is expected around 2026-04-01. The confidence range is 26.2–30.8 days cycle length.",
  "intent": "next_period",
  "confidence": 0.847
}
```

> The `intent` and `confidence` fields are included in every response for frontend analytics/debug. Chat messages are persisted to the `ChatMessage` model with intent and confidence_score.

### Reminders

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/reminders/status/` | Today's active period reminder (if any) |
| GET | `/reminders/all/` | All pending reminders from DB |
| GET | `/reminders/today/` | Reminders due exactly today |
| POST | `/reminders/dismiss/` | Dismiss a reminder by ID |
| GET | `/cycles/reminders/` | Pending reminders (via cycles URL) |
| POST | `/cycles/reminders/` | Dismiss reminder (via cycles URL) |

**Reminder status response (GET /reminders/status/):**
```json
{
  "reminder": "Your period is expected in 2 days. Take care of yourself.",
  "has_reminder": true
}
```

**All reminders response (GET /reminders/all/):**
```json
{
  "reminders": [
    {
      "id": 1,
      "date": "2026-03-25",
      "message": "📋 PMS window begins. You may notice mood changes, bloating, or fatigue over the next week.",
      "status": "pending",
      "prediction_id": 42,
      "days_until": 18
    }
  ],
  "count": 1
}
```

**Dismiss reminder request (POST /reminders/dismiss/):**
```json
{ "id": 1 }
```

**Dismiss reminder response:**
```json
{ "status": "dismissed", "id": 1 }
```

---

## ML Pipeline

### Models Overview

| Model | Type | Purpose | Activation Threshold | Module |
|-------|------|---------|---------------------|--------|
| EWMA | Smoothing | Trend-following signal | Always (n ≥ 1) | `ewma.py` |
| Ridge Regression | Linear | Cycle length prediction | n ≥ 3 cycles | `regression.py` |
| Random Forest | Ensemble | Cycle length prediction | n ≥ 5 cycles | `regression.py` |
| SVR | Kernel | Cycle length prediction (with StandardScaler) | n ≥ 10 cycles | `regression.py` |

> **Note:** Emotional state classification uses a **rule-based** approach (no ML). See [Emotional State Classification](#emotional-state-classification).

### Tiered Small-Data Strategy

The ensemble adapts based on available data:

| Data Size | Models Used | Rationale |
|-----------|-------------|-----------|
| n ≤ 2 | EWMA only | Not enough samples for ML training |
| n = 3–4 | Ridge + EWMA | Ridge handles small samples well; RF/SVR would overfit |
| n = 5–9 | Ridge + RF + EWMA | RF viable with 5+ samples; SVR scaling unreliable |
| n ≥ 10 | Ridge + RF + SVR + EWMA | Full ensemble — all models have sufficient data |

### Ensemble Prediction

`ensemble_predict(cycle_lengths)` in `regression.py`:

1. Validates and filters cycle lengths (min 15, max 60 days)
2. Determines tier based on data size
3. Trains activated models (Ridge, RF, SVR based on tier)
4. Computes EWMA smoothed prediction (always included)
5. Evaluates each model's MAE (equal weights used when n < 5)
6. Computes **inverse-MAE weighted average** (better models get more weight)
7. Clamps final prediction to biologically plausible range (15–60 days)
8. Computes confidence from model agreement: spread < 1.0 = high, < 2.0 = medium, else low
9. Returns individual predictions, weights, metrics, and confidence tier
10. Uses in-memory model cache (MD5-keyed, max 100 entries) for performance

### Feature Engineering

For cycle prediction, the feature vector uses statistical features computed from **past data only** (no leakage):

```python
X[i] = [prev_length, mean_of_history, std_of_history, trend]
y[i] = cycle_lengths[i+1]
```

- `prev_length`: The immediately preceding cycle length
- `mean_of_history`: Mean of all cycle lengths up to index i
- `std_of_history`: Standard deviation of all cycle lengths up to index i
- `trend`: Difference between the two most recent cycle lengths

### Full Prediction Pipeline

`run_full_prediction(user_profile, cycles)` in `cycles/services.py` orchestrates 10 steps:

1. Prepare cycle data (validate + compute lengths)
2. Run ensemble prediction (tiered)
3. Compute predicted next start date, ovulation estimate, PMS window
4. Compute confidence interval (CI = final ± 1.96 × σ)
5. Evaluate all models (walk-forward MAE/RMSE)
6. Save `Prediction` record to DB
7. Save `ModelMetrics` record to DB
8. Auto-create `Reminder` (7 days before predicted date)
9. Auto-save phase-aware `Suggestion`
10. Build individual model predictions dict and return full response

### Evaluation

`evaluation.py` provides:

- `evaluate_model(model, cycle_lengths, scaler=None)` → MAE, RMSE (builds features internally via `build_feature_matrix`)
- `evaluate_all_models(model_results, cycle_lengths)` → comparison dict for all ensemble models

### Baseline Comparison

`baseline_comparision.py` runs walk-forward validation comparing 6 methods:

1. Naive Average (mean of all previous cycles)
2. Ridge Regression Only
3. Random Forest Only
4. SVR Only
5. EWMA Smoothing Only
6. Full Ensemble (Ridge + RF + SVR + EWMA, weighted)

Also includes `run_from_db(user)` for Django shell integration and 3 built-in test datasets (`REGULAR_CYCLES`, `IRREGULAR_CYCLES`, `SMALL_DATA`).

### Cycle Statistics (Equations 4.1–4.10)

| Function | Equation | Description |
|----------|----------|-------------|
| `get_cycle_lengths(cycles)` | Eq 4.1: Ci = Start(i+1) − Start(i) | Cycle length computation (10–200 day filter) |
| `mean_cycle_length(cycles)` | Eq 4.2: µ = (1/n) × ΣCi | Average cycle length |
| `cycle_variability(cycles)` | Eq 4.3: σ = stdev(lengths) | Standard deviation (needs ≥ 3 cycles) |
| `recent_trend(cycles)` | Eq 4.4: T = Cn − Cn−1 | Short-term directional change |
| `variability_type(σ)` | Section 4.8 | Regular (≤2), Moderately Irregular (2–5), Irregular (>5) |
| `confidence_interval(final, σ)` | Eq 4.10: CI = Cfinal ± 1.96σ | 95% confidence interval |

---

## Chatbot NLP

### Processing Pipeline

The chatbot processes messages through 8 sequential steps:

1. **Emergency detection** (rule-based) — triggers immediate medical advice for terms like "severe pain", "heavy bleeding", "fainting"
2. **Topic boundary check** — rejects off-topic queries; only responds to messages containing `MEDICAL_TERMS` vocabulary
3. **TF-IDF intent detection** — n-grams (1,3) + cosine similarity against `INTENT_CORPUS`
4. **Intent chaining** — for short follow-up messages (<15 chars), resolves intent from last `ChatMessage.intent` in DB
5. **Medium confidence hedge** — if score is 0.35–0.60, prefixes response with "I think you're asking about..."
6. **Intent handlers** — personalized responses with cycle data context
7. **DB-driven FAQ fallback** — keyword matching against `FAQ_KNOWLEDGE` (admin-overridable)
8. **Default fallback** — suggests rephrasing the question

### Confidence Tiers

| Tier | Score Range | Behavior |
|------|------------|----------|
| HIGH | > 0.60 | Direct answer |
| MEDIUM | 0.35 – 0.60 | Hedged answer ("I think you're asking about...") |
| LOW | < 0.35 | Falls back to FAQ keyword search |

### Intent Categories (10 intents, ~100+ phrases)

| Intent | Example Phrases | Handler |
|--------|----------------|---------|
| `next_period` | "When is my next period?", "predict cycle date" | Returns predicted date + confidence range |
| `regularity` | "Is my cycle regular?", "cycle consistency" | Returns variability + classification |
| `confidence` | "How confident is the prediction?", "prediction accuracy" | Returns 95% CI range |
| `average_cycle` | "What is my average cycle length?", "mean cycle" | Returns mean + human interpretation |
| `mood_suggestions` | "Mood tips", "how to feel better" | Returns daily suggestions from `infer_daily_suggestions()` |
| `variability` | "How variable is my cycle?", "cycle variation" | Returns σ + classification + human interpretation |
| `emotional_state` | "What is my emotional state?", "mood classification" | Classifies from latest DailyLog |
| `greeting` | "hi", "hello", "hey" | Welcome message |
| `pms_check` | "do i have pms", "am i in pms" | Returns PMS window status |
| `thanks` | "thank you", "thanks" | Acknowledgment |
| `logged_cycles` | "how many cycles have i logged" | Returns count + data sufficiency advice |

### Knowledge Base

- **FAQ_KNOWLEDGE**: 16 static keyword entries (normal cycle, mood swings, irregular cycle, cramps, PMS, ovulation, late/missed period, EWMA, how prediction works, variability, confidence interval, fatigue, headache, bloating, spotting)
- **MEDICAL_TERMS**: ~40 topic-boundary terms
- **EMERGENCY_TERMS**: 14 safety-critical terms (severe pain, heavy bleeding, fainting, hemorrhage, etc.)

### Adding New Intents

1. Add the intent key + phrase list to `INTENT_CORPUS` in `knowledge.py`
2. Add the handler in `chatbot_response()` in `services.py`
3. The TF-IDF index rebuilds automatically on server restart

---

## Emotional State Classification

### Design Decision

We chose **rule-based classification** over ML because:

1. **Matches our thesis** — No training data needed, works immediately for every user
2. **More appropriate** — Emotions based on selected options don't need complex ML
3. **Consistent** — Follows our "small data learning" philosophy (ML is reserved for cycle prediction)
4. **Transparent** — Users understand exactly why they got each classification
5. **No cold start** — Works from the very first use, unlike ML which needs training data

### Why Not Logistic Regression?

Using ML here would:
- Require training data (contradicts our thesis)
- Need pre-trained models (not personalized)
- Not work for new users (cold start problem)
- Add complexity without benefit

**This shows good engineering judgment — using the right tool for each job.**

### How It Works

`EmotionalStateClassifier` in `emotional_state.py`:

1. **Cycle phase detection** from `cycle_day`: menstrual (1–5), follicular (6–13), ovulation (14–16), luteal (17–35)
2. **Emotion categorization**: User-selected emotions are mapped to 5 categories (positive, anxious, irritable, sad, tired)
3. **Rule set application**: 6 rules with priority ordering
4. **Phase-aware defaults**: If no strong emotion signal, returns typical phase pattern

### Emotion Categories (25 options)

| Category | Emotions |
|----------|----------|
| Positive | happy, calm, energetic, peaceful, content |
| Anxious | anxious, stressed, worried, nervous, panicked |
| Irritable | irritable, angry, frustrated, annoyed, cranky |
| Sad | sad, down, emotional, blue |
| Tired | tired, exhausted, drained, sleepy, fatigued |

### Rule Set (6 rules, priority ordered)

| Priority | Condition | State | Phase-Aware |
|----------|-----------|-------|-------------|
| 1 | Any anxious emotion selected | anxious | Yes — `high` confidence if luteal phase |
| 2 | Any irritable emotion selected | irritable | Yes — `high` confidence if luteal/menstrual |
| 3 | Any sad emotion selected | sad | No — always `medium` confidence |
| 4 | Any tired emotion selected | tired | Yes — `high` confidence if menstrual |
| 5 | 2+ positive emotions selected | positive | No — always `high` confidence |
| 6 | No strong signal (default) | Phase-based | neutral/energetic/confident/focused |

### Phase-Based Defaults (Rule 6)

| Phase | Default State | Suggestion |
|-------|--------------|------------|
| Menstrual | neutral | Take it easy during your period. Rest if needed. |
| Follicular | energetic | Good time for exercise and starting new projects! |
| Ovulation | confident | Great time for socializing and communication! |
| Luteal | focused | Good time for organizing and planning. |

### Insights Generation

`get_insights(user_logs)` analyzes emotional history by cycle phase:
- Requires 5+ logged entries to generate insights
- Counts anxious/irritable occurrences per phase
- Reports patterns when >50% of logs in a phase show a specific emotion

---

## Prediction Services

### Daily Suggestion Engine

`infer_daily_suggestions(user_profile, cycles)` in `predictions/services.py` combines 7 rule categories:

| Rule | Source | Condition |
|------|--------|-----------|
| 1. Period reminder | `check_period_reminder()` | Period in 0–2 days |
| 2. Period window | `predict_next_start_date()` | Predicted date ±1 day from today |
| 3. PMS window | `get_pms_window()` | Currently within 7-day PMS window |
| 4. Ovulation window | `estimate_ovulation_date()` | Ovulation date ±1 day from today |
| 5. Mood + symptoms | Latest `DailyLog` | Mood-based (low/sad/irritable/happy/neutral) + symptom-based (headache, cramps, fatigue, bloating, acne) |
| 6. Cycle phase | `get_current_cycle_phase()` | Phase-appropriate lifestyle tip |
| 7. Variability insight | `cycle_variability()` | Warns if σ > 5 (irregular) or notes if σ ≤ 2 (regular) |

Suggestions are saved to DB once per day with duplicate prevention.

---

## Reminder System

### Reminder Types

`generate_and_save_reminders()` in `reminders/services.py` creates 5 reminder types per prediction:

| Type | Timing | Message |
|------|--------|---------|
| Ovulation | ~14 days before next period | Fertility window notification |
| PMS window | 7 days before | Mood/symptom preparation |
| 2-day before | 2 days before | Supply preparation reminder |
| 1-day before | 1 day before | Period tomorrow reminder |
| Same day | Day of predicted period | Period expected today |

### Reminder Lifecycle

1. **Auto-generated** on each prediction (old reminders for the prediction are deleted first)
2. **Only future reminders created** (past dates skipped)
3. **Listed** via `GET /reminders/all/` or `GET /cycles/reminders/`
4. **Dismissed** via `POST /reminders/dismiss/` (sets status to "dismissed")
5. **Today's alerts** via `GET /reminders/today/` (for urgent banners)

### Email Notifications

`send_suggestion_email()` sends emotional-state suggestions via Gmail SMTP when configured. Requires `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` in `.env`.

---

## Training Notebooks

Top-level training notebooks were removed from the repository. Production ML code and inference live under `backend/apps/ml_engine/`. If you maintained any local notebooks for experimentation, move them to a separate archives folder outside this repo.

---

## Environment Variables

All variables are in `backend/.env`:

| Variable | Description | Default |
|----------|-------------|---------|
| `DJANGO_SECRET_KEY` | Django secret key | (generated) |
| `DJANGO_DEBUG` | Debug mode | `True` |
| `DB_ENGINE` | Database engine | `django.db.backends.postgresql` |
| `DB_NAME` | Database name | `menstrual_ai` |
| `DB_USER` | Database user | `postgres` |
| `DB_PASSWORD` | Database password | `postgres` |
| `DB_HOST` | Database host | `localhost` |
| `DB_PORT` | Database port | `5432` |
| `CORS_ALLOWED_ORIGINS` | Allowed frontend origins | `http://localhost:5173` |
| `EMAIL_BACKEND` | Email backend class | `django.core.mail.backends.smtp.EmailBackend` |
| `EMAIL_HOST` | SMTP server host | `smtp.gmail.com` |
| `EMAIL_PORT` | SMTP server port | `587` |
| `EMAIL_USE_TLS` | Enable TLS | `True` |
| `EMAIL_HOST_USER` | Gmail address | *(required for email)* |
| `EMAIL_HOST_PASSWORD` | Gmail App Password | *(required for email)* |
| `DEFAULT_FROM_EMAIL` | Sender address | Falls back to `EMAIL_HOST_USER` |

> **Gmail App Password setup:** Go to Google Account → Security → 2-Step Verification → App Passwords → Generate a 16-character password. Use this as `EMAIL_HOST_PASSWORD` (not your regular Gmail password).

---

## File-by-File Changelog

| File | Status | Changes |
|------|--------|---------|
| `backend/core/settings.py` | Modified | Env vars, PostgreSQL, CORS, all apps registered, DEFAULT_AUTO_FIELD |
| `backend/core/decorators.py` | Created | `api_login_required` decorator (401 JSON, auto-creates UserProfile) |
| `backend/.env` | Created | Environment variables |
| `backend/core/urls.py` | Modified | Added auth, cycles, predictions, reminders, chatbot URL includes |
| `backend/apps/users/views.py` | Modified | Added csrf/register/login/logout/me views; added email-based login and password reset endpoints (`forgot_password`, `reset_password`) |
| `backend/apps/users/urls.py` | Created | Auth URL routing (5 endpoints) |
| `backend/apps/users/models.py` | Modified | UserProfile with date_of_birth, height_cm, weight_kg |
| `backend/apps/cycles/views.py` | Rewritten | 11 view functions: user_cycles, create_cycle, delete_cycle, predict, dashboard, chart_data, model_comparison, daily_log, all_daily_logs, emotional_state, reminders |
| `backend/apps/cycles/urls.py` | Rewritten | 11 URL patterns covering cycles, prediction, dashboard, charts, daily logs, emotional state, reminders |
| `backend/apps/cycles/models.py` | Modified | 9 models: CycleRecord, DailyLog, Prediction, ModelMetrics, Reminder, Suggestion, ChatMessage (+ intent, confidence_score fields), EmotionalState |
| `backend/apps/cycles/services.py` | Rewritten | Cycle stats (Eq 4.1–4.10), phase detection, ovulation/PMS estimation, EWMA series, run_full_prediction pipeline, model comparison, phase suggestions |
| `backend/apps/predictions/views.py` | Rewritten | prediction_summary (delegates to run_full_prediction), prediction_history (NEW) |
| `backend/apps/predictions/urls.py` | Simplified | summary/ + history/ only (daily-log & emotional-state moved to cycles/) |
| `backend/apps/predictions/services.py` | Rewritten | infer_daily_suggestions (7 rule categories), duplicate-safe suggestion saving |
| `backend/apps/reminders/views.py` | Rewritten | 4 views: reminder_status, all_reminders, todays_reminders, dismiss |
| `backend/apps/reminders/urls.py` | Modified | Added all/, today/, dismiss/ routes |
| `backend/apps/reminders/services.py` | Rewritten | check_period_reminder (ensemble-based), generate_and_save_reminders (5 types), get_all_reminders, get_todays_reminders, dismiss_reminder, send_suggestion_email |
| `backend/apps/chatbot/views.py` | Modified | Returns intent + confidence in JSON response; persists with confidence_score |
| `backend/apps/chatbot/services.py` | Rewritten | TF-IDF n-gram (1,3) engine, 8-step pipeline: emergency → boundary → intent → chaining → confidence → handlers → FAQ → fallback |
| `backend/apps/chatbot/knowledge.py` | Rewritten | 10 intent categories (~100+ phrases), 16 FAQ entries, MEDICAL_TERMS (40 terms), EMERGENCY_TERMS (14 terms) |
| `backend/apps/ml_engine/regression.py` | Rewritten | Tiered ensemble (EWMA-only → Ridge+EWMA → Ridge+RF+EWMA → full), EWMA weight computed from MAE (not hardcoded), clear_model_cache, tightened confidence thresholds |
| `backend/apps/ml_engine/evaluation.py` | Modified | evaluate_model(model, cycle_lengths, scaler), evaluate_all_models |
| `backend/apps/ml_engine/emotional_state.py` | Rewritten | Pure rule-based EmotionalStateClassifier (replaced Logistic Regression) |
| `backend/apps/ml_engine/baseline_comparision.py` | Modified | Walk-forward validation, 6 methods, run_from_db, test datasets |
| `backend/apps/ml_engine/ewma.py` | Modified | apply_ewma, ewma_series, alpha validation |
| `backend/apps/ml_engine/saved_models/.gitkeep` | Created | Directory for trained .pkl model files |
| `backend/apps/cycles/migrations/0006_chatmessage_intent.py` | Created | Added intent field to ChatMessage |
| `backend/apps/cycles/migrations/0007_chatmessage_confidence_score.py` | Created | Added confidence_score field to ChatMessage |
| `schema.sql` | Created | Raw PostgreSQL 9-table schema with indexes + CHECK constraints |
| (top-level training notebooks removed) | Removed | Training notebooks moved/removed; production ML code lives under `backend/apps/ml_engine/` |
| `requirements.txt` | Modified | Added django-cors-headers, joblib, requests, and other deps |
| `frontend/src/api.js` | Rewritten | 18 API functions: auth (5), cycles (5), daily log (2), emotional state (2), predictions (2), reminders (4), chatbot (1) |
| `frontend/src/main.jsx` | Created | React Router, ProtectedRoute/GuestRoute, AuthProvider |
| `frontend/src/context/AuthContext.jsx` | Created | Session auth state provider |
| `frontend/src/pages/LoginPage.jsx` | Created | Login page |
| `frontend/src/pages/RegisterPage.jsx` | Created | Registration page (with client-side validation) |
| `frontend/src/App.jsx` | Modified | 4 tabs (Log, Insights, Recommendations, Chatbot); emotional state auto-classified inline on Log page |
| `frontend/src/App.css` | Modified | Chatbot, emotional state, model comparison, auth, dashboard styles |

---

*Documentation updated March 2026 to reflect all implemented upgrades including tiered ensemble prediction, chatbot NLP pipeline with intent chaining and emergency detection, full reminder system, daily log with auto-classification, cycle phase detection, and frontend API expansion.*
