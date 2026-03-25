# Menstrual AI Agent Handbook

## Purpose

This handbook is an execution guide for AI agents making code changes in this repository. It focuses on safe edit locations, architecture invariants, and debugging pathways.

## Quick Orientation

- Backend root: `backend/`
- Frontend root: `frontend/`
- Core docs: `docs/`, `API_CONTRACT.md`
- Primary domain ownership: `backend/apps/cycles/`
 - Note: top-level `ml/` training notebooks were removed; production ML code is under `backend/apps/ml_engine/`.

## First 10 Minutes Workflow

1. Read `backend/core/urls.py` to confirm API domains.
2. Read `backend/apps/cycles/models.py` to confirm current data ownership.
3. Read `backend/apps/cycles/views.py` + `backend/apps/cycles/services.py` for orchestration logic.
4. Read `frontend/src/api.js` and relevant UI caller in `frontend/src/App.jsx`.
5. Check `docs/ARCHITECTURE_TECHNICAL.md` and `API_CONTRACT.md` for contract and architecture expectations.

## Edit Map (Where To Change What)

### Authentication and Session

- Backend: `backend/apps/users/views.py`, `backend/apps/users/urls.py`, `backend/core/decorators.py`, `backend/core/settings.py`
- Frontend: `frontend/src/context/AuthContext.jsx`, `frontend/src/main.jsx`, `frontend/src/api.js`
	- Note: authentication uses **email** for login/register. Password reset endpoints `forgot-password` and `reset-password` are implemented in `backend/apps/users/views.py` and exposed under `/auth/`.

### Cycle CRUD and Dashboard

- Backend endpoints: `backend/apps/cycles/views.py`
- Domain logic: `backend/apps/cycles/services.py`
- UI integration: `frontend/src/App.jsx`, `frontend/src/api.js`

### Prediction Pipeline

- Orchestration: `backend/apps/cycles/services.py` (`run_full_prediction`)
- ML behavior: `backend/apps/ml_engine/regression.py`, `backend/apps/ml_engine/evaluation.py`, `backend/apps/ml_engine/ewma.py`
- Prediction API wrappers: `backend/apps/predictions/views.py`, `backend/apps/predictions/urls.py`

### Daily Logs and Emotional State

- Log + emotional endpoints: `backend/apps/cycles/views.py`
- Emotional logic: `backend/apps/cycles/services.py` + `backend/apps/ml_engine/emotional_state.py`
- Frontend log UX: `frontend/src/App.jsx`

### Reminders

- Reminder services: `backend/apps/reminders/services.py`
- Reminder endpoints: `backend/apps/reminders/views.py`
- Cycles reminder facade: `backend/apps/cycles/views.py`
- Frontend usage: `frontend/src/api.js`, `frontend/src/App.jsx`

### Chatbot

- Endpoint: `backend/apps/chatbot/views.py`
- NLP pipeline: `backend/apps/chatbot/services.py`
- Knowledge base: `backend/apps/chatbot/knowledge.py`
- Admin FAQ model: `backend/apps/chatbot/models.py`

## Invariants (Do Not Break)

1. `cycles/models.py` remains source of truth for main domain entities.
2. Unauthorized API calls should return JSON 401 via `api_login_required`.
3. Prediction summary logic should pass through centralized orchestration, not duplicate model code in multiple views.
4. Emotional classification remains rule-based unless architecture decision explicitly changes.
5. Session + CSRF mechanism must remain consistent between `frontend/src/api.js` and auth endpoints.
6. Docs and contract files must be updated when endpoint shape or ownership changes.

## Common Anti-Patterns

- Adding new core models to app-local `models.py` files without updating ownership docs and migration rationale.
- Introducing duplicate prediction logic in views when service orchestration already exists.
- Returning HTML redirects for API auth failures.
- Changing response field names without updating frontend normalization and API contract docs.
- Adding "planned" language in technical docs for features already implemented.

## Troubleshooting Map

### Auth Fails / 401s Everywhere

- Check `GET /auth/csrf/` call and cookie presence.
- Confirm `credentials: include` is present in frontend fetches.
- Validate CORS/CSRF origin settings in `backend/core/settings.py`.
- Confirm views use `api_login_required` where expected.

### Prediction Endpoint Errors

- Verify minimum cycle history exists.
- Inspect `run_full_prediction` path for import/runtime errors.
- Check module naming around baseline comparison utilities.
- Verify prediction persistence models and migrations are aligned.

### Daily Log Saves but Insights Look Wrong

- Compare backend response keys with frontend mapping logic.
- Validate `log_date` usage consistency.
- Ensure symptom arrays and mood values are normalized before analytics.

### Chatbot Replies Are Irrelevant

- Confirm boundary detection is not rejecting valid queries.
- Inspect intent confidence thresholds and corpus phrases.
- Validate latest chat message persistence for intent chaining.
- Check FAQ override entries in DB for noisy key collisions.

### Reminder List Is Empty Unexpectedly

- Confirm prediction generation ran and persisted.
- Check reminder generation date logic (past reminders are skipped).
- Verify dismissal status transitions.

## Safe Change Protocol

1. Identify upstream/downstream dependencies for the target change.
2. Make minimal, architecture-consistent edits.
3. Update API contract docs if response/endpoint behavior changed.
4. Update architecture docs when ownership or flow changes.
5. Verify frontend and backend integration path for changed endpoints.

## Onboarding Sequence for New Agents

1. Read `docs/ARCHITECTURE_EXECUTIVE.md` (context and risk framing).
2. Read `docs/ARCHITECTURE_TECHNICAL.md` (deep map and mismatch register).
3. Read `API_CONTRACT.md` (request/response expectations).
4. Read this handbook and then edit only targeted modules.
