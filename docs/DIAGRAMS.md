# Menstrual AI Architecture Diagrams

This pack provides Mermaid diagrams aligned with current implementation.

Note: top-level training notebooks (`ml/notebooks`) were removed from the repository; ML components shown here map to `backend/apps/ml_engine/`.

## 1) System Context

```mermaid
flowchart LR
    User[User]
    FE[React SPA]
    API[Django API]
    DB[(PostgreSQL)]
    ML[ML Engine]
    NLP[Chatbot NLP Service]
    REM[Reminder Service]

    User --> FE
    FE --> API
    API --> DB
    API --> ML
    API --> NLP
    API --> REM
```

## 2) Container and Component View

```mermaid
flowchart TD
    subgraph Frontend
      MAIN[main.jsx Router]
      AUTHCTX[AuthContext]
      APP[App.jsx Tabs]
      APICLIENT[api.js Fetch Layer]
    end

    subgraph Backend
      CORE[core urls/settings/decorators]
      USERS[users app]
      CYCLES[cycles app]
      PRED[predictions app]
      REMIND[reminders app]
      CHAT[chatbot app]
      MLENG[ml_engine app]
    end

    subgraph Data
      PG[(PostgreSQL)]
    end

    MAIN --> AUTHCTX
    AUTHCTX --> APICLIENT
    APP --> APICLIENT
    APICLIENT --> CORE
    CORE --> USERS
    CORE --> CYCLES
    CORE --> PRED
    CORE --> REMIND
    CORE --> CHAT
    CYCLES --> MLENG
    PRED --> CYCLES
    CYCLES --> PG
    REMIND --> PG
    CHAT --> PG
```

## 3) Auth and Session + CSRF Flow

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant FE as Frontend(api.js/AuthContext)
    participant API as Django API

    FE->>API: GET /auth/csrf/
    API-->>Browser: Set csrftoken cookie
    FE->>API: GET /auth/me/ (credentials include)
    alt Session valid
      API-->>FE: user profile JSON
    else Session missing/expired
      API-->>FE: 401 JSON
    end
    FE->>API: POST /auth/login/ + X-CSRFToken
    API-->>Browser: Set session cookie
    FE->>API: Authenticated requests with cookies + CSRF header
```

## 4) Prediction Request Flow (`/predictions/summary/`)

```mermaid
flowchart TD
    A[Client GET /predictions/summary/] --> B[predictions.views.prediction_summary]
    B --> C[Load user cycles]
    C --> D[cycles.services.run_full_prediction]
    D --> E[ml_engine.regression ensemble_predict]
    D --> F[ml_engine.evaluation evaluate_all_models]
    D --> G[Persist Prediction + ModelMetrics]
    B --> H[Attach EWMA + raw lengths]
    B --> I[reminders.services.generate_and_save_reminders]
    I --> J[Persist Reminder records]
    J --> K[JSON response with prediction/reminder metadata]
```

## 5) Daily Log + Emotional Classification Flow (`/cycles/daily-log/`)

```mermaid
flowchart TD
    A[Client POST /cycles/daily-log/] --> B[cycles.views.daily_log]
    B --> C[Upsert DailyLog]
    B --> D[cycles.services.classify_emotional_state]
    D --> E[ml_engine.emotional_state classifier]
    B --> F[Upsert EmotionalState]
    B --> G{New log created?}
    G -- yes --> H[send_suggestion_email]
    G -- no --> I[Skip email]
    H --> J[Return JSON log + emotional_state + email_status]
    I --> J
```

## 6) Chat Request Flow (`/chatbot/chat/`)

```mermaid
flowchart TD
    A[Client GET /chatbot/chat/?message=...] --> B[chatbot.views]
    B --> C[chatbot.services.chatbot_response]
    C --> D{Emergency terms?}
    D -- yes --> E[Urgent safety response]
    D -- no --> F{On-topic boundary pass?}
    F -- no --> G[Boundary response]
    F -- yes --> H[TF-IDF intent detection]
    H --> I{Short follow-up + no intent?}
    I -- yes --> J[Intent chaining via last ChatMessage]
    I -- no --> K[Direct intent handling]
    J --> K
    K --> L[FAQ fallback/default fallback as needed]
    L --> M[Persist ChatMessage with intent/confidence]
    M --> N[Return reply + intent + confidence]
```

## 7) Reminder Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: prediction generated
    Pending --> Dismissed: POST /reminders/dismiss/
    Pending --> Sent: external send flow (optional status use)
    Pending --> Pending: GET /reminders/all/ or /cycles/reminders/
    Pending --> DueToday: GET /reminders/today/
    DueToday --> Dismissed: user dismisses
    Dismissed --> [*]
    Sent --> [*]
```

## 8) Data Lifecycle (Prediction-Centric)

```mermaid
flowchart LR
    CYC[CycleRecord history] --> PREDICT[run_full_prediction]
    PREDICT --> PR[Prediction]
    PREDICT --> MET[ModelMetrics]
    PREDICT --> SUG[Suggestion]
    PR --> REM[Reminder records]
    LOG[DailyLog] --> EMO[EmotionalState]
    CHATIN[Chat requests] --> CHATREC[ChatMessage]
```
