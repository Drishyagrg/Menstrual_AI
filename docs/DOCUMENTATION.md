# Menstrual AI — Project Documentation

> Comprehensive documentation covering architecture, upgrades, API reference, ML pipeline, and setup instructions.

---

## Table of Contents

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
11. [Training Notebook](#training-notebook)
12. [Environment Variables](#environment-variables)
13. [File-by-File Changelog](#file-by-file-changelog)

---

## Project Overview

Menstrual AI is a full-stack period tracking and health prediction application. It combines:

- **Django 6.0.1 + DRF** backend with PostgreSQL
- **React 19 + Vite** frontend
- **scikit-learn ML models** for cycle prediction (personalized, per-user training)
- **Rule-based emotional state classifier** (transparent, no training needed)
- **TF-IDF NLP chatbot** for health Q&A

Users can log periods, track symptoms, receive ML-powered predictions, chat with an NLP bot, and get emotional-state classification.

---

## Architecture

```
Mentrual_AI/
├── backend/
│   ├── core/              # Django project config (settings, urls, wsgi, decorators)
│   ├── apps/
│   │   ├── users/         # Auth (csrf/register/login/logout/me)
│   │   ├── cycles/        # Cycle records, daily logs, ALL Django models
│   │   ├── predictions/   # Ensemble prediction API, emotional state API, daily log
│   │   ├── reminders/     # Reminder status API
│   │   ├── chatbot/       # NLP chatbot (TF-IDF + cosine similarity)
│   │   └── ml_engine/     # ML models (Ridge, RF, SVR, EWMA) + rule-based emotional classifier
│   ├── ml/notebooks/      # Jupyter training notebook
│   ├── schema.sql         # Raw PostgreSQL CREATE TABLE statements
│   └── .env               # Environment variables
├── frontend/
│   └── src/
│       ├── App.jsx         # Main React component (4 tabs)
│       ├── App.css         # Styles (glassmorphism + rose theme)
│       ├── api.js          # API service layer (fetch + CSRF wrappers)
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
                                                      ├── regression.py (Ridge/RF/SVR)
                                                      ├── ewma.py (smoothing)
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

All Django models are defined in `cycles/models.py` (9 models total). The `predictions/models.py`, `reminders/models.py`, and `chatbot/models.py` files are empty placeholders.

---

## Upgrades Summary

### 1. Prediction — Ensemble ML Models

**Before:** Single Ridge Regression model.  
**After:** Four-model ensemble using Ridge + Random Forest + SVR + EWMA with inverse-MAE weighted averaging.

- `ml_engine/regression.py` — Added `train_random_forest()`, `train_svr()`, `ensemble_predict()` with model caching (MD5-keyed, max 100 entries)
- `predictions/views.py` — Returns weighted ensemble prediction + individual model breakdown + confidence interval + prediction confidence level
- `ml_engine/baseline_comparision.py` — Walk-forward evaluation now compares 6 methods

### 2. Chatbot — TF-IDF NLP

**Before:** Simple keyword if/else matching.  
**After:** TF-IDF vectorization + cosine similarity intent detection with confidence scoring.

- `chatbot/services.py` — `detect_intent()` uses TF-IDF; falls back to FAQ keywords (14 keyword-based entries)
- `chatbot/knowledge.py` — Added `INTENT_CORPUS` with 7 intent categories (~40 phrases) and `FAQ_KNOWLEDGE` with 14 keyword entries
- Similarity threshold: 0.25 (configurable)
- **Endpoint:** `GET /chatbot/chat/?message=<text>` (query parameter, not POST body)

### 3. Database — SQLite → PostgreSQL

**Before:** SQLite with Django ORM only.  
**After:** PostgreSQL configured via environment variables + raw SQL schema.

- `core/settings.py` — PostgreSQL config from `.env`
- `schema.sql` — 9 CREATE TABLE statements + indexes + sample queries
- Tables: `users_userprofile`, `cycles_cyclerecord`, `cycles_dailylog`, `cycles_prediction`, `cycles_modelmetrics`, `cycles_reminder`, `cycles_suggestion`, `cycles_chatmessage`, `cycles_emotionalstate`

### 4. Emotional State Classification

**Before:** Did not exist.  
**After:** Pure rule-based classifier using cycle phase + selected emotions. **No ML, no training, no saved models** — matches our "small data learning" thesis.

- `ml_engine/emotional_state.py` — `EmotionalStateClassifier` class with `classify()`, `get_phase()`, `get_insights()`
- `predictions/views.py` — `emotional_state_view()` endpoint (`POST` with emotions or `GET` from latest DailyLog)
- `cycles/models.py` — `EmotionalState` Django model (stores selected_emotions, state, subtype, suggestion)
- Input: cycle_day (int) + selected_emotions (list of strings from 25 emotion options)
- Output: state, subtype, confidence (high/medium/low), reason, suggestion

**Design Decision:** We chose rule-based classification over ML because:
1. **Matches our thesis** — No training data needed, works immediately
2. **More appropriate** — Emotions from selected options don’t need complex ML
3. **Consistent** — Follows same “small data” philosophy as cycle prediction
4. **Transparent** — Users understand exactly why they got each classification

### 5. Frontend — Auth & Routing

**Before:** Simple single-page app with no authentication.  
**After:** Full auth flow with session management and protected routes.

- `main.jsx` — React Router with `ProtectedRoute` and `GuestRoute` guards
- `context/AuthContext.jsx` — Session-based auth state provider
- `pages/LoginPage.jsx` — Login form (username + password)
- `pages/RegisterPage.jsx` — Registration form (username, email, password, confirm password, date of birth)
- `api.js` — CSRF cookie auto-fetched on module load; 12 exported API functions
- `App.jsx` — 4 tabs: Log, Insights, Recommendations, Chatbot (emotional state auto-classified on daily log save, shown inline on Log page)
- Dual storage: `localStorage` (`periodTracker_v3`) + backend DB hydration on mount

### 6. Additional Fixes Applied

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

The file `backend/schema.sql` contains all 9 CREATE TABLE statements. You can run them directly in psql:

```bash
psql -U postgres -d menstrual_ai -f backend/schema.sql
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
| `cycles_dailylog` | Daily symptoms, stress, sleep, activity |
| `cycles_prediction` | Stored predictions with model type & confidence |
| `cycles_modelmetrics` | MAE/RMSE per model for comparison |
| `cycles_emotionalstate` | Emotional classification results per day |
| `cycles_reminder` | User reminders (upcoming period, medication) |
| `cycles_suggestion` | AI-generated lifestyle suggestions |
| `cycles_chatmessage` | Chat history (user + bot messages) |

---

## API Reference

**Base URL:** `http://localhost:8000`

### Authentication

All endpoints except CSRF/register/login use session-based authentication via `@api_login_required` decorator (returns 401 JSON instead of 302 redirect).

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/auth/csrf/` | Set CSRF cookie | No |
| POST | `/auth/register/` | Create account (csrf_exempt) | No |
| POST | `/auth/login/` | Login — username + password (csrf_exempt) | No |
| POST | `/auth/logout/` | Logout | Yes |
| GET | `/auth/me/` | Current user info + profile | Yes |

**Register request:**
```json
{ "username": "alice", "password": "securepass123" }
```

**Register response:**
```json
{ "status": "registered", "user_id": 1, "username": "alice" }
```

**Login request:**
```json
{ "username": "alice", "password": "securepass123" }
```

**Login response:**
```json
{ "status": "logged_in", "user_id": 1, "username": "alice" }
```

### Cycles

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/cycles/my-cycles/` | List user's cycle records (sorted by start_date) |
| POST | `/cycles/add/` | Create or update cycle record (by user + start_date) |
| POST | `/cycles/delete/` | Delete cycle record by start_date |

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

**Delete cycle request:**
```json
{ "start_date": "2026-01-15" }
```

### Predictions

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/predictions/summary/` | Weighted ensemble prediction + model comparison |
| POST/GET | `/predictions/daily-log/` | POST: save daily health log; GET: list all logs |
| POST/GET | `/predictions/emotional-state/` | POST: classify from selected emotions; GET: classify from latest DailyLog |

**Prediction summary response:**
```json
{
  "predicted_cycle_length": 28.5,
  "predicted_next_date": "2026-04-01",
  "confidence_interval": { "lower": 26.2, "upper": 30.8 },
  "prediction_confidence": "high",
  "model_spread": 0.6,
  "variability": 2.1,
  "features": { "mean": 28.3, "std_dev": 1.8, "trend": 0.5 },
  "individual_predictions": {
    "ridge": 28.2,
    "random_forest": 28.8,
    "svr": 28.5,
    "ewma": 28.4
  },
  "model_comparison": {
    "ridge": { "mae": 1.2, "rmse": 1.5 },
    "random_forest": { "mae": 0.9, "rmse": 1.1 },
    "svr": { "mae": 1.0, "rmse": 1.3 },
    "ewma": { "mae": 1.1, "rmse": 1.4 }
  },
  "model_evaluation": { ... },
  "prediction_id": 42
}
```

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

**Daily log response (POST — now includes emotional state):**
```json
{
  "status": "success",
  "created": true,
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

> On save, a suggestion email is also sent to the user's registered email via Gmail SMTP.

**Emotional state request (POST — user selects emotions directly):**
```json
{
  "emotions": ["anxious", "tired"],
  "cycle_day": 22,
  "note": "feeling off today"
}
```

**Emotional state response (POST or GET):**
```json
{
  "classification": {
    "state": "anxious",
    "subtype": "PMS-related anxiety",
    "confidence": "high",
    "reason": "Anxiety detected during luteal phase (common)",
    "suggestion": "Try deep breathing, herbal tea, or gentle exercise"
  },
  "cycle_day": 22,
  "phase": "luteal",
  "selected_emotions": ["anxious", "tired"]
}
```

> GET response also includes `log_date` when classifying from latest DailyLog.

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
  "reply": "Based on your cycle data, your next period is predicted to start around ..."
}
```

> Note: Intent detection and confidence scoring happen internally but are not exposed in the response. Chat messages are persisted to the `ChatMessage` model.

### Reminders

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/reminders/status/` | Get reminder status |

---

## ML Pipeline

### Models Overview

| Model | Type | Purpose | Module |
|-------|------|---------|--------|
| Ridge Regression | Linear | Cycle length prediction | `regression.py` |
| Random Forest | Ensemble | Cycle length prediction | `regression.py` |
| SVR | Kernel | Cycle length prediction (with `StandardScaler`) | `regression.py` |
| EWMA | Smoothing | Trend-following signal (included in ensemble) | `ewma.py` |

> **Note:** Emotional state classification uses a **rule-based** approach (no ML). See [Emotional State Classification](#emotional-state-classification).

### Ensemble Prediction

`ensemble_predict(cycle_lengths)` in `regression.py`:

1. Validates and filters cycle lengths (min 15, max 60 days)
2. Trains Ridge, Random Forest, and SVR on the input cycle lengths
3. Computes EWMA smoothed prediction as 4th signal
4. Evaluates each model's MAE
5. Computes **inverse-MAE weighted average** (better models get more weight)
6. Clamps final prediction to biologically plausible range (15–60 days)
7. Returns individual predictions, model metrics, and confidence spread
8. Uses in-memory model cache (MD5-keyed, max 100 entries) for performance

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

---

## Chatbot NLP

### How It Works

1. **Intent corpus** (`knowledge.py` → `INTENT_CORPUS`): 7 categories with 5-8 phrase variations each
2. **TF-IDF vectorization**: At module load, `_build_intent_index()` builds a TF-IDF matrix of all intent phrases
3. **Cosine similarity**: User message is vectorized and compared against all intent phrases
4. **Confidence threshold**: If max similarity ≥ 0.25, the matched intent is used; otherwise falls back to FAQ keyword search
5. **Response generation**: Intent-specific handlers produce contextual responses

### Intent Categories

| Intent | Example Phrases |
|--------|----------------|
| `next_period` | "When is my next period?", "predict cycle date" |
| `regularity` | "Is my cycle regular?", "cycle consistency" |
| `confidence` | "How confident is the prediction?", "prediction accuracy" |
| `average_cycle` | "What is my average cycle length?", "mean cycle" |
| `mood_suggestions` | "Mood tips", "how to feel better" |
| `variability` | "How variable is my cycle?", "cycle variation" |
| `emotional_state` | "What is my emotional state?", "mood classification" |

### Adding New Intents

1. Add the intent key + phrase list to `INTENT_CORPUS` in `knowledge.py`
2. Add the handler in `chatbot_response()` in `services.py`
3. The TF-IDF index rebuilds automatically on server restart

---

## Emotional State Classification

### Design Decision

We chose **rule-based classification** over ML because:

1. **Matches our thesis** — No training data needed, works immediately for every user
2. **More appropriate** — Emotions based on selected options don’t need complex ML
3. **Consistent** — Follows our “small data learning” philosophy (ML is reserved for cycle prediction)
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

### Insights Generation

`get_insights(user_logs)` analyzes emotional history by cycle phase:
- Requires 5+ logged entries to generate insights
- Counts anxious/irritable occurrences per phase
- Reports patterns when \>50% of logs in a phase show a specific emotion

---

## Training Notebook

Located at `backend/ml/notebooks/model_training.ipynb`.

### Part 1: Cycle Prediction Models

- Uses synthetic or real cycle data (CSV path configurable)
- Trains Ridge, Random Forest, SVR
- Shows comparison table (MAE, RMSE per model)
- Walk-forward validation chart

### Part 2: Emotional State Classification

> **Note:** Part 2 of the notebook is no longer needed. Emotional state classification is now fully rule-based (no training required). The notebook can still be used for experimentation, but the production system does not use any trained emotional model.

### Using Real Data

Replace the synthetic data cells with:

```python
df = pd.read_csv("path/to/your_data.csv")
```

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
| `backend/apps/users/views.py` | Modified | Added csrf/register/login/logout/me views |
| `backend/apps/users/urls.py` | Created | Auth URL routing (5 endpoints) |
| `backend/apps/users/models.py` | Modified | UserProfile with date_of_birth, height_cm, weight_kg |
| `backend/apps/cycles/views.py` | Modified | Added create_cycle, delete_cycle views |
| `backend/apps/cycles/urls.py` | Modified | Added add/, delete/ routes |
| `backend/apps/cycles/models.py` | Modified | 8 models: CycleRecord, DailyLog, Prediction, ModelMetrics, Reminder, Suggestion, ChatMessage, EmotionalState |
| `backend/apps/cycles/services.py` | Modified | Cycle stats functions (Eq 4.1–4.10) |
| `backend/apps/ml_engine/regression.py` | Modified | Added RF, SVR, ensemble_predict, model caching, validation, clamping |
| `backend/apps/ml_engine/evaluation.py` | Modified | evaluate_model(model, cycle_lengths, scaler), evaluate_all_models |
| `backend/apps/ml_engine/emotional_state.py` | Rewritten | Pure rule-based `EmotionalStateClassifier` (replaced Logistic Regression) |
| `backend/apps/ml_engine/baseline_comparision.py` | Modified | Walk-forward validation, 6 methods, run_from_db, test datasets |
| `backend/apps/ml_engine/ewma.py` | Modified | apply_ewma, ewma_series, alpha validation |
| `backend/apps/ml_engine/saved_models/.gitkeep` | Created | Directory for trained .pkl model files |
| `backend/apps/predictions/views.py` | Modified | Weighted ensemble prediction, daily log with auto emotional-state classification + email, emotional state endpoint |
| `backend/apps/predictions/urls.py` | Modified | Added daily-log, emotional-state routes |
| `backend/apps/predictions/services.py` | Created | Rule-based daily suggestion engine |
| `backend/apps/chatbot/knowledge.py` | Modified | Added INTENT_CORPUS (7 intents) + FAQ_KNOWLEDGE (14 entries) |
| `backend/apps/chatbot/services.py` | Modified | TF-IDF + cosine similarity NLP engine |
| `backend/apps/reminders/services.py` | Modified | check_period_reminder, get_all_reminders, send_suggestion_email (Gmail SMTP) |
| `backend/schema.sql` | Created | Raw PostgreSQL 9-table schema with indexes + CHECK constraints |
| `backend/ml/notebooks/model_training.ipynb` | Created | Training notebook (prediction + emotional) |
| `requirements.txt` | Modified | Added django-cors-headers, joblib, requests, and other deps |
| `frontend/src/api.js` | Created | API service layer with CSRF support (11 functions) |
| `frontend/src/main.jsx` | Created | React Router, ProtectedRoute/GuestRoute, AuthProvider |
| `frontend/src/context/AuthContext.jsx` | Created | Session auth state provider |
| `frontend/src/pages/LoginPage.jsx` | Created | Login page |
| `frontend/src/pages/RegisterPage.jsx` | Created | Registration page (with client-side validation) |
| `frontend/src/App.jsx` | Modified | 4 tabs (Log, Insights, Recommendations, Chatbot); emotional state auto-classified inline on Log page |
| `frontend/src/App.css` | Modified | Chatbot, emotional state, model comparison, auth styles |

---

*Documentation updated March 2026 to reflect all implemented upgrades.*
