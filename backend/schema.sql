-- ============================================================================
-- PostgreSQL Schema — Menstrual Cycle Prediction System
-- Raw SQL CREATE TABLE statements for all tables
-- ============================================================================
-- Run: psql -U postgres -d menstrual_ai -f schema.sql
-- ============================================================================

-- 1. User Profiles (extends Django's auth_user)
CREATE TABLE IF NOT EXISTS users_userprofile (
    id              BIGSERIAL PRIMARY KEY,
    user_id         INTEGER NOT NULL UNIQUE REFERENCES auth_user(id) ON DELETE CASCADE,
    date_of_birth   DATE,
    height_cm       DOUBLE PRECISION,
    weight_kg       DOUBLE PRECISION,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Cycle Records
CREATE TABLE IF NOT EXISTS cycles_cyclerecord (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users_userprofile(id) ON DELETE CASCADE,
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    flow_intensity  VARCHAR(20) NOT NULL CHECK (flow_intensity IN ('light', 'medium', 'heavy')),
    symptoms        JSONB NOT NULL DEFAULT '{}',
    prediction_id   INTEGER,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_cycle_user ON cycles_cyclerecord(user_id);
CREATE INDEX idx_cycle_start ON cycles_cyclerecord(start_date);

-- 3. Daily Logs (symptoms + lifestyle tracking)
CREATE TABLE IF NOT EXISTS cycles_dailylog (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users_userprofile(id) ON DELETE CASCADE,
    log_date        DATE NOT NULL DEFAULT CURRENT_DATE,
    mood            VARCHAR(20) CHECK (mood IN ('happy', 'neutral', 'low', 'sad', 'irritable')),
    energy          INTEGER NOT NULL DEFAULT 5,
    intensity       INTEGER NOT NULL DEFAULT 0,
    symptoms        JSONB NOT NULL DEFAULT '{}',
    notes           TEXT,
    UNIQUE (user_id, log_date)
);

CREATE INDEX idx_dailylog_user ON cycles_dailylog(user_id);

-- 4. Predictions
CREATE TABLE IF NOT EXISTS cycles_prediction (
    id                          BIGSERIAL PRIMARY KEY,
    user_id                     BIGINT NOT NULL REFERENCES users_userprofile(id) ON DELETE CASCADE,
    predicted_cycle_length      DOUBLE PRECISION NOT NULL,
    predicted_next_start_date   DATE NOT NULL,
    lower_confidence_bound      DOUBLE PRECISION NOT NULL,
    upper_confidence_bound      DOUBLE PRECISION NOT NULL,
    mae                         DOUBLE PRECISION,
    rmse                        DOUBLE PRECISION,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_prediction_user ON cycles_prediction(user_id);

-- 5. Model Metrics (per prediction)
CREATE TABLE IF NOT EXISTS cycles_modelmetrics (
    id                  BIGSERIAL PRIMARY KEY,
    prediction_id       BIGINT NOT NULL UNIQUE REFERENCES cycles_prediction(id) ON DELETE CASCADE,
    mae                 DOUBLE PRECISION NOT NULL,
    rmse                DOUBLE PRECISION NOT NULL,
    training_data_size  INTEGER NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Reminders
CREATE TABLE IF NOT EXISTS cycles_reminder (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users_userprofile(id) ON DELETE CASCADE,
    prediction_id   BIGINT NOT NULL REFERENCES cycles_prediction(id) ON DELETE CASCADE,
    reminder_text   TEXT NOT NULL,
    reminder_date   DATE NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'sent', 'dismissed'))
);

CREATE INDEX idx_reminder_user ON cycles_reminder(user_id);
CREATE INDEX idx_reminder_date ON cycles_reminder(reminder_date);

-- 7. Suggestions
CREATE TABLE IF NOT EXISTS cycles_suggestion (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users_userprofile(id) ON DELETE CASCADE,
    suggestion_text TEXT NOT NULL,
    suggestion_type VARCHAR(50) NOT NULL
                    CHECK (suggestion_type IN ('lifestyle', 'symptom', 'cycle', 'mood')),
    generated_date  DATE NOT NULL DEFAULT CURRENT_DATE
);

-- 8. Chat Messages (chatbot history)
CREATE TABLE IF NOT EXISTS cycles_chatmessage (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users_userprofile(id) ON DELETE CASCADE,
    user_message    TEXT NOT NULL,
    system_response TEXT NOT NULL,
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_chat_user ON cycles_chatmessage(user_id);

-- 9. Emotional State Logs (Rule-based classification — no ML)
CREATE TABLE IF NOT EXISTS cycles_emotionalstate (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users_userprofile(id) ON DELETE CASCADE,
    log_date        DATE NOT NULL DEFAULT CURRENT_DATE,
    cycle_day       INTEGER NOT NULL,
    selected_emotions JSONB DEFAULT '[]'::jsonb,
    predicted_state VARCHAR(20) NOT NULL,
    subtype         VARCHAR(50) DEFAULT '',
    confidence_level VARCHAR(10) DEFAULT 'low'
                    CHECK (confidence_level IN ('high', 'medium', 'low')),
    suggestion      TEXT DEFAULT '',
    note            TEXT DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, log_date)
);

CREATE INDEX idx_emotional_user ON cycles_emotionalstate(user_id);


-- ============================================================================
-- Sample SQL Queries (JOINs against real data)
-- ============================================================================

-- Q1: User profile with their cycle records
-- SELECT u.id, au.username, c.start_date, c.end_date, c.flow_intensity
-- FROM users_userprofile u
-- JOIN auth_user au ON u.user_id = au.id
-- JOIN cycles_cyclerecord c ON c.user_id = u.id
-- ORDER BY c.start_date;

-- Q2: Latest prediction with model metrics
-- SELECT p.predicted_next_start_date, p.predicted_cycle_length,
--        m.mae, m.rmse, m.training_data_size
-- FROM cycles_prediction p
-- LEFT JOIN cycles_modelmetrics m ON m.prediction_id = p.id
-- WHERE p.user_id = 1
-- ORDER BY p.created_at DESC LIMIT 1;

-- Q3: Pending reminders for a user
-- SELECT r.reminder_date, r.reminder_text, r.status
-- FROM cycles_reminder r
-- JOIN users_userprofile u ON r.user_id = u.id
-- WHERE u.user_id = 1 AND r.status = 'pending'
-- ORDER BY r.reminder_date;

-- Q4: Daily logs with emotional state classification
-- SELECT d.log_date, d.mood, d.energy, d.intensity,
--        e.predicted_state, e.confidence
-- FROM cycles_dailylog d
-- LEFT JOIN cycles_emotionalstate e
--   ON e.user_id = d.user_id AND e.log_date = d.log_date
-- WHERE d.user_id = 1
-- ORDER BY d.log_date DESC;

-- Q5: Chat history for a user
-- SELECT cm.user_message, cm.system_response, cm.timestamp
-- FROM cycles_chatmessage cm
-- WHERE cm.user_id = 1
-- ORDER BY cm.timestamp DESC LIMIT 10;
