# API Contract — Menstrual AI

## Authentication
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/auth/csrf/` | No | Set CSRF cookie |
| POST | `/auth/register/` | No | Create account (email required) → `{ status, user_id, email }` |
| POST | `/auth/login/` | No | Login with email → `{ status, user_id, email }` |
| POST | `/auth/forgot-password/` | No | Request password reset (sends email) |
| POST | `/auth/reset-password/` | No | Submit new password using `uid` + `token` from email |
| POST | `/auth/logout/` | Yes | Logout |
| GET | `/auth/me/` | Yes | Current user info + profile |

## Cycles
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/cycles/my-cycles/` | Yes | List user cycle records + stats (sorted by start_date) |
| POST | `/cycles/add/` | Yes | Create/update cycle record (by user + start_date). Clears model cache. |
| POST | `/cycles/delete/` | Yes | Delete cycle record by start_date. Clears model cache. |
| GET | `/cycles/predict/` | Yes | Full ensemble prediction (saves to DB, returns EWMA series + raw lengths) |
| GET | `/cycles/dashboard/` | Yes | All dashboard data in one call (prediction, stats, phase, emotional state, reminders, daily log) |
| GET | `/cycles/chart-data/` | Yes | Cycle lengths + EWMA series + CI bounds for frontend charts |
| GET | `/cycles/model-comparison/` | Yes | MAE/RMSE comparison table for all models (requires ≥ 3 cycles) |

## Daily Log
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/cycles/daily-log/` | Yes | Create/update daily log + auto-classify emotional state |
| GET | `/cycles/daily-log/?date=YYYY-MM-DD` | Yes | Get log for a specific date (defaults to today) |
| GET | `/cycles/daily-log/all/` | Yes | Get all daily logs for the user |

### Daily Log POST Body
```json
{ "log_date": "YYYY-MM-DD", "mood": "happy", "energy": 7, "intensity": 4, "symptoms": [...], "notes": "..." }
```

### Daily Log POST Response
Returns: `status`, `log` object, `emotional_state` object (auto-classified) containing:
- `classification` (state, subtype, confidence, reason, suggestion)
- `cycle_day`, `phase`, `selected_emotions`

## Emotional State (Rule-Based)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/cycles/emotional-state/` | Yes | Get latest emotional state classification |
| POST | `/cycles/emotional-state/` | Yes | Classify from selected emotions + save to DB |

### Emotional State POST Body
```json
{ "selected_emotions": ["anxious", "tired"], "note": "...", "log_date": "YYYY-MM-DD" }
```

### Emotional State POST Response
```json
{ "status": "created", "emotional_state": { "state": "anxious", "subtype": "PMS-related anxiety", "confidence": "high", "suggestion": "...", "cycle_day": 22 } }
```

No ML training needed — works immediately for every user.

## Predictions
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/predictions/summary/` | Yes | Full ensemble prediction pipeline (saves to DB, generates reminders) |
| GET | `/predictions/history/` | Yes | Last 20 predictions for the user |

### Prediction Summary Response
Returns: `prediction_id`, `predicted_cycle_length`, `predicted_next_start_date`, `ovulation_estimate`, `pms_window_start`, `currently_in_pms`, `lower_confidence_bound`, `upper_confidence_bound`, `confidence` (high/medium/low), `mae`, `rmse`, `current_phase`, `current_cycle_day`, `models_used`, `individual_models` (per-model prediction + weight + MAE + RMSE), `model_comparison`, `cycles_logged`, `ewma_series`, `raw_cycle_lengths`, `reminders_generated`

### Tiered Ensemble Strategy
- n ≤ 2: EWMA only
- n 3–4: Ridge + EWMA
- n 5–9: Ridge + RF + EWMA
- n ≥ 10: Ridge + RF + SVR + EWMA (full ensemble)

## Reminders
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/reminders/status/` | Yes | Today's active period reminder message (if any) → `{ reminder, has_reminder }` |
| GET | `/reminders/all/` | Yes | All pending reminders from DB → `{ reminders, count }` |
| GET | `/reminders/today/` | Yes | Reminders due exactly today → `{ reminders, has_urgent }` |
| POST | `/reminders/dismiss/` | Yes | Dismiss a reminder → `{ "id": <reminder_id> }` → `{ status, id }` |
| GET | `/cycles/reminders/` | Yes | Pending reminders (via cycles URL) |
| POST | `/cycles/reminders/` | Yes | Dismiss reminder (via cycles URL) → `{ "id": <id>, "action": "dismiss" }` |

### Reminder Types (auto-generated per prediction)
- Ovulation window (~14 days before)
- PMS window (7 days before)
- 2-day before, 1-day before, same day

## Chatbot
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/chatbot/chat/?message=<text>` | Yes | NLP chatbot reply → `{ reply, intent, confidence }` |

### Chatbot Response
```json
{ "reply": "Your next period is expected around ...", "intent": "next_period", "confidence": 0.847 }
```

### Chatbot Processing Pipeline
1. Emergency detection (rule-based safety layer)
2. Topic boundary check (rejects off-topic)
3. TF-IDF n-gram (1,3) intent detection
4. Intent chaining (context memory for follow-ups)
5. Multi-level confidence response (HIGH > 0.60, MEDIUM 0.35–0.60, LOW < 0.35)
6. Intent handlers (personalized, data-aware responses)
7. DB-driven FAQ fallback
8. Default fallback

### Intent Categories (10)
`next_period`, `regularity`, `confidence`, `average_cycle`, `mood_suggestions`, `variability`, `emotional_state`, `greeting`, `pms_check`, `thanks`, `logged_cycles`

## Frontend API Functions (api.js)
| Function | Endpoint |
|----------|----------|
| `fetchCsrfToken()` | `GET /auth/csrf/` |
| `register()` | `POST /auth/register/` |
| `login()` | `POST /auth/login/` |
| `logout()` | `POST /auth/logout/` |
| `getMe()` | `GET /auth/me/` |
| `getMyCycles()` | `GET /cycles/my-cycles/` |
| `saveCycle()` | `POST /cycles/add/` |
| `deleteCycle()` | `POST /cycles/delete/` |
| `getDashboard()` | `GET /cycles/dashboard/` |
| `getChartData()` | `GET /cycles/chart-data/` |
| `saveDailyLog()` | `POST /cycles/daily-log/` |
| `getDailyLogs()` | `GET /cycles/daily-log/all/` |
| `getEmotionalState()` | `GET /cycles/emotional-state/` |
| `postEmotionalState()` | `POST /cycles/emotional-state/` |
| `getPredictionSummary()` | `GET /predictions/summary/` |
| `getPredictionHistory()` | `GET /predictions/history/` |
| `getReminders()` | `GET /cycles/reminders/` |
| `getTodayReminders()` | `GET /reminders/today/` |
| `dismissReminder()` | `POST /reminders/dismiss/` |
| `getReminderStatus()` | `GET /reminders/status/` |
| `sendChatMessage()` | `GET /chatbot/chat/?message=<text>` |
