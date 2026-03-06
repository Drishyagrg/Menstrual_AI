# API Contract — Menstrual AI

## Authentication
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/auth/csrf/` | No | Set CSRF cookie |
| POST | `/auth/register/` | No | Create account → `{ status, user_id, username }` |
| POST | `/auth/login/` | No | Login → `{ status, user_id, username }` |
| POST | `/auth/logout/` | Yes | Logout |
| GET | `/auth/me/` | Yes | Current user info + profile |

## Cycles
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/cycles/my-cycles/` | Yes | List user cycle records (sorted by start_date) |
| POST | `/cycles/add/` | Yes | Create/update cycle record (by user + start_date) |
| POST | `/cycles/delete/` | Yes | Delete cycle record by start_date |

## Predictions
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/predictions/summary/` | Yes | Weighted ensemble prediction (Ridge+RF+SVR+EWMA) |
| POST/GET | `/predictions/daily-log/` | Yes | POST: save daily log + auto-classify emotional state + email suggestion; GET: list all logs |
| GET | `/predictions/emotional-state/` | Yes | Classify from latest DailyLog (rule-based) |
| POST | `/predictions/emotional-state/` | Yes | Classify from selected emotions (rule-based) |

### Prediction Summary Response
Returns: `predicted_cycle_length`, `predicted_next_date`, `confidence_interval`, `prediction_confidence` (high/medium/low), `model_spread`, `variability`, `features`, `individual_predictions` (ridge, random_forest, svr, ewma), `model_comparison`, `model_evaluation`, `prediction_id`

### Daily Log POST Response (Updated)
POST body: `{ "log_date": "YYYY-MM-DD", "mood": "happy", "energy": 7, "intensity": 4, "symptoms": [...], "notes": "..." }`
Returns: `status`, `created`, `emotional_state` object containing:
- `classification` (state, subtype, confidence, reason, suggestion)
- `cycle_day`, `phase`, `selected_emotions`

On save, the backend automatically:
1. Classifies emotional state from mood + energy + intensity (rule-based)
2. Saves the classification to `EmotionalState` model
3. Sends a suggestion email to the user's registered Gmail address

### Emotional State Response (Rule-Based)
POST body: `{ "emotions": ["anxious", "tired"], "cycle_day": 22, "note": "..." }`
Returns: `classification` (state, subtype, confidence, reason, suggestion), `cycle_day`, `phase`, `selected_emotions`
No ML training needed — works immediately for every user.

## Reminders
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/reminders/status/` | Yes | Reminder message if period is near → `{ reminder }` |

## Chatbot
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/chatbot/chat/?message=<text>` | Yes | NLP chatbot reply → `{ reply }` |
