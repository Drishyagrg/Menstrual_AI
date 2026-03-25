# Menstrual AI Technical Architecture Reference

## Scope and Sources

This document reflects the current repository implementation across:

- `backend/core`
- `backend/apps/*`
- `frontend/src`
- Existing docs (`docs/DOCUMENTATION.md`, `API_CONTRACT.md`)

Note: top-level training notebooks were removed from the repository; production ML code and utilities now live under `backend/apps/ml_engine/`.

It is intended as an implementation-facing architecture map and should be updated with code changes.

## System Topology

### Runtime Containers

- **Client container:** React SPA served by Vite in development.
- **API container:** Django app with DRF + session auth.
- **Data container:** PostgreSQL database.
- **Service components in API process:** prediction engine, emotional state classifier, reminder service, chatbot NLP.

### Integration Boundary

- Frontend calls API over HTTP with `credentials: include`.
- Session cookie + CSRF token are required for authenticated state-changing requests.

## Backend Architecture

### Project Configuration (`backend/core`)

- `settings.py`: app registration, DB settings, CORS/CSRF/session policy, DRF auth defaults, email settings.
- `urls.py`: root routing to app URLconfs.
- `decorators.py`: `api_login_required` returning JSON 401 and ensuring `UserProfile` existence.

### Domain Apps (`backend/apps`)

- `users`: auth endpoints (`csrf`, `register`, `login`, `logout`, `me`).
   - Note: `register` and `login` are email-based; password reset endpoints (`forgot-password`, `reset-password`) send tokenized links and are implemented here.
- `cycles`: primary domain models and broad API surface (cycles, dashboard, daily logs, emotional state, reminders facade).
- `predictions`: summary/history endpoints delegating to cycle-domain orchestration.
- `reminders`: standalone reminder status/list/today/dismiss APIs and email utility.
- `chatbot`: chat endpoint + NLP processing + DB FAQ extension.
- `ml_engine`: regression ensemble, EWMA, evaluation, emotional state classifier, baseline comparison utilities.

## Data Model Ownership

## Authoritative Model Module

`cycles/models.py` is the authoritative location for core domain entities:

- `CycleRecord`
- `DailyLog`
- `Prediction`
- `ModelMetrics`
- `Reminder`
- `Suggestion`
- `ChatMessage`
- `EmotionalState`

### Supporting Model Modules

- `chatbot/models.py` contains `FAQ` for admin-managed knowledge augmentation.
- `predictions/models.py`, `reminders/models.py`, and `ml_engine/models.py` are placeholders and do not currently own operational entities.

## Request Lifecycles

### 1) Auth Bootstrap and Session Flow

1. Frontend imports `api.js`, which proactively calls `GET /auth/csrf/`.
2. `AuthContext` calls `getMe()` on mount to restore session.
3. Route guards in `main.jsx` direct unauthenticated users to login/register.
4. Authenticated requests rely on session cookie and CSRF header.

### 2) Prediction Summary Flow (`GET /predictions/summary/`)

1. `predictions/views.prediction_summary` loads user cycles.
2. Calls `cycles/services.run_full_prediction(profile, cycles)`.
3. `run_full_prediction`:
   - prepares cycle lengths,
   - runs ensemble or fallback,
   - computes CI and derived dates,
   - evaluates models,
   - persists `Prediction` + `ModelMetrics`,
   - persists suggestion,
   - may create base reminder.
4. View appends EWMA/raw arrays.
5. View calls `reminders/services.generate_and_save_reminders` using created prediction.
6. JSON response returns prediction details + reminders count.

### 3) Daily Log + Emotional Classification Flow (`POST /cycles/daily-log/`)

1. View upserts `DailyLog`.
2. Calls `cycles/services.classify_emotional_state(log, cycle_records)`.
3. Upserts `EmotionalState` for same user/date.
4. Optionally sends suggestion email on create path.
5. Response includes saved log + emotional snapshot + email status.

### 4) Chat Flow (`GET /chatbot/chat/?message=...`)

1. Service runs emergency detection.
2. Service runs topic boundary check.
3. TF-IDF intent detection computes best intent and confidence.
4. Short-message follow-up may use intent chaining from latest stored `ChatMessage.intent`.
5. Intent handler builds personalized response from cycle domain context.
6. FAQ fallback and default fallback paths apply when needed.
7. Chat message persistence stores message, reply, intent, confidence.

### 5) Reminder Lifecycle

1. Prediction completion triggers reminder generation.
2. Reminder records are stored with status lifecycle (`pending`, `sent`, `dismissed`).
3. Retrieval via `/reminders/all/`, `/reminders/today/`, `/cycles/reminders/`.
4. Dismissal via `/reminders/dismiss/` or cycles facade route.

## API Architecture

### Endpoint Domains

- **Auth:** `/auth/*`
- **Cycles + tracking:** `/cycles/*`
- **Predictions:** `/predictions/*`
- **Reminders:** `/reminders/*`
- **Chatbot:** `/chatbot/*`

### Endpoint Matrix (Implemented)

#### Auth

- `GET /auth/csrf/`
- `POST /auth/register/`
- `POST /auth/login/`
- `POST /auth/logout/`
- `GET /auth/me/`

#### Cycles

- `GET /cycles/my-cycles/`
- `POST /cycles/add/`
- `POST /cycles/delete/`
- `GET /cycles/predict/`
- `GET /cycles/dashboard/`
- `GET /cycles/chart-data/`
- `GET /cycles/model-comparison/`
- `GET|POST /cycles/daily-log/`
- `GET /cycles/daily-log/all/`
- `GET|POST /cycles/emotional-state/`
- `GET|POST /cycles/reminders/`

#### Predictions

- `GET /predictions/summary/`
- `GET /predictions/history/`

#### Reminders

- `GET /reminders/status/`
- `GET /reminders/all/`
- `GET /reminders/today/`
- `POST /reminders/dismiss/`

#### Chatbot

- `GET /chatbot/chat/?message=<text>`

## ML Architecture

### Ensemble Strategy

Implemented in `ml_engine/regression.py`:

- `n <= 2`: EWMA only
- `n 3-4`: Ridge + EWMA
- `n 5-9`: Ridge + RandomForest + EWMA
- `n >= 10`: Ridge + RandomForest + SVR + EWMA

Weights are inverse-MAE based for sufficiently large samples, with equalized behavior for very small sample sizes.

### Prediction Outputs and Confidence

- Final length is clamped to plausible biological range.
- Agreement spread across active models maps to qualitative confidence.
- Confidence interval is computed in cycle services and returned with prediction.

### Emotional Classification

- Rule-based in `ml_engine/emotional_state.py`.
- No model training dependency; deterministic phase-aware rules.

## Frontend Architecture

### Shell and Routing

- `main.jsx` defines `ProtectedRoute` and `GuestRoute`.
- `AuthProvider` wraps router and controls session state.

### API Integration Layer

- `api.js` encapsulates fetch behavior, CSRF header injection, cookie credentials, and error handling.
- Exposes functions grouped by auth/cycles/logs/emotional/predictions/reminders/chat.

### App Composition

- `App.jsx` is a multi-tab shell (`Home`, `Log`, `Insights`, `Chat`).
- Uses backend APIs as primary source while maintaining local cache for resilience and UX continuity.

## Environment and Runtime Behavior

- Environment-driven DB and security settings via `.env`.
- `DEBUG` toggles production-only hardening branches.
- CORS and CSRF trusted origins are independently configurable.
- `ATOMIC_REQUESTS=True` applies transaction scope at request level.

## Mismatch Register (Doc vs Code)

These are high-impact mismatches discovered during inventory and should be treated as active reconciliation items:

1. **Model ownership statements partially stale**
   - Legacy docs state chatbot/reminders/predictions model files are placeholders.
   - Code reality: `chatbot/models.py` now includes `FAQ`.

2. **Potential naming typo around baseline comparison module**
   - File present: `ml_engine/baseline_comparision.py`.
   - Service imports reference `apps.ml_engine.baseline_comparison` in some paths.
   - This creates risk for runtime import failures depending on execution path.

3. **Frontend normalization assumptions differ from backend response keys**
   - In `App.jsx` bootstrap, daily log normalization references `l.date`, while backend emits `log_date`.
   - Can lead to stale or malformed local state mapping.

4. **Frontend daily-log symptom vocabulary differs in casing**
   - UI uses capitalized symptom labels (`"Cramps"`), while classifier heuristics check lowercase terms.
   - Works where lowercased downstream, but should be documented/normalized explicitly.

5. **Brand naming inconsistency**
   - Code/comments/docs alternate between "Menstrual AI" and "FlowCare".
   - Creates presentation and documentation coherence risk.

## Architecture Invariants

- Domain entities for cycle operations are owned by `cycles/models.py`.
- Authenticated APIs should return JSON 401 (not redirect HTML) when unauthorized.
- Prediction summary path should delegate to centralized orchestration, not duplicate model logic in views.
- Reminder generation is prediction-driven and persisted.
- Emotional state classification remains rule-based unless explicitly redesigned.

## Change Impact Map

- **If changing prediction logic:** update `cycles/services.py`, `ml_engine/regression.py`, and prediction contract docs.
- **If changing reminders:** update `reminders/services.py`, cycles reminder facade, and API contract.
- **If changing chat intents:** update `chatbot/knowledge.py`, `chatbot/services.py`, and test cases.
- **If changing auth/session behavior:** update `users/views.py`, `core/settings.py`, `frontend/src/api.js`, and `AuthContext`.
