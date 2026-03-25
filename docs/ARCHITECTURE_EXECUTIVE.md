# Menstrual AI Architecture Executive Brief

## Purpose

This brief gives supervisors and review panels a clear view of what is implemented today, why the architecture choices were made, and where the major risks remain.

## Problem and Value Proposition

Menstrual AI addresses a practical gap in cycle tracking products: many users need guidance with limited historical data, while still expecting interpretable, safe outputs.

The implemented solution combines:

- A session-authenticated web app for cycle logging and daily wellness tracking.
- A backend prediction pipeline that adapts model complexity to available data.
- Rule-based emotional classification and reminders to provide actionable daily guidance.
- A constrained health chatbot that prioritizes topical boundary checks and emergency detection.

This delivers value in three forms:

- **Immediate utility:** features work from early usage (small data fallback behavior).
- **Progressive personalization:** outputs improve as users log more cycles.
- **Operational traceability:** key outcomes are persisted in database models (`Prediction`, `ModelMetrics`, `Reminder`, `DailyLog`, `EmotionalState`, `ChatMessage`).

## Architecture At a Glance

- **Frontend:** React SPA (`frontend/src`) with route guards and session bootstrap via `AuthContext`.
- **API Layer:** Django project (`backend/core`) exposing domain endpoints under `auth`, `cycles`, `predictions`, `reminders`, and `chatbot`.
- **Core Domain Logic:** concentrated in `cycles/services.py`, `ml_engine`, `reminders/services.py`, and `chatbot/services.py`.
 - **Core Domain Logic:** concentrated in `cycles/services.py`, `ml_engine`, `reminders/services.py`, and `chatbot/services.py`.

Note: top-level training notebooks were removed from the repository; production ML code and inference live under `backend/apps/ml_engine/`.
- **Data Layer:** PostgreSQL through Django ORM; primary business entities are centralized in `cycles/models.py`.
- **Security Model:** cookie-backed session auth + CSRF + CORS allowlist with credentials.

## Differentiators in the Current Implementation

- **Tiered prediction strategy:** EWMA-only for very small data, then progressive activation of Ridge, Random Forest, and SVR as history grows.
- **Single orchestration path:** prediction APIs delegate to one pipeline (`run_full_prediction`) to reduce drift.
- **Human-first emotional analysis:** rule-based classifier avoids cold-start and black-box behavior.
- **Safety-first chatbot behavior:** emergency term detection and off-topic boundary handling run before intent handling.
- **Reminder lifecycle automation:** reminders are generated from predictions and managed as persistent records.

## Safety, Privacy, and Reliability Posture

### Security and Privacy Controls

- SessionAuthentication enforced by DRF defaults and `api_login_required`.
- CSRF cookie acquisition endpoint plus CSRF token forwarding in frontend fetch wrapper.
- CORS configured for explicit origins with credential support.
- Production-only hardening paths in settings (HSTS, secure cookies, SSL redirect) when `DEBUG=False`.

### Reliability Characteristics

- Request-level DB transactions enabled (`ATOMIC_REQUESTS=True`).
- Additional atomic wrappers exist for critical multi-write operations.
- Prediction/reminder generation persists outputs for auditability and downstream retrieval.
- Frontend keeps local cache for continuity during transient API failures.

### Observability Reality

- Logging is present in several services.
- There is no full centralized metrics/tracing stack in the repository.

## Known Risks and Panel-Relevant Caveats

1. **Documentation drift risk exists:** some legacy docs describe behavior not exactly matching current code.
2. **Terminology inconsistency:** app and UI naming mixes "Menstrual AI" and "FlowCare".
3. **Potential frontend/backend shape mismatches:** some frontend normalization paths assume fields that differ from backend output names.
4. **Model module naming inconsistency:** `baseline_comparision.py` exists, while service imports reference `baseline_comparison`.
5. **Limited production ops tooling:** no explicit CI/CD, runtime monitoring, or SLO enforcement documentation in repo.

## Implemented vs Planned

### Implemented

- Auth + guarded routes + session bootstrap.
- Cycle CRUD, daily logs, emotional state endpoints, reminders endpoints.
- Prediction summary/history endpoints backed by persisted records.
- Chat endpoint with confidence and intent output.
- PostgreSQL-backed domain entities with migration history.

### Not Fully Evidenced in Repo

- End-to-end production deployment automation.
- Formal monitoring/alerting dashboards.
- Consolidated architecture docs set (addressed by this new documentation pack).

## Recommended Governance Actions

- Treat `docs/ARCHITECTURE_TECHNICAL.md` as implementation source-of-truth for architecture details.
- Keep `API_CONTRACT.md` as concise contract reference and update with each API-affecting PR.
- Require a doc update checklist for any change in endpoint shape, model ownership, or orchestration flow.
