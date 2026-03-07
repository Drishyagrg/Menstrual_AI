"""
cycles/urls.py — Fully Upgraded.

All endpoints:
  GET  /cycles/my-cycles/          → list cycles + stats
  POST /cycles/add/                → create/update cycle
  POST /cycles/delete/             → delete cycle
  GET  /cycles/predict/            → full ensemble prediction (saves to DB)
  GET  /cycles/dashboard/          → all dashboard data in one call
  GET  /cycles/chart-data/         → EWMA series + raw lengths for charts
  GET  /cycles/model-comparison/   → MAE/RMSE comparison table
  GET/POST /cycles/daily-log/      → create/get daily log
  GET/POST /cycles/emotional-state/ → classify/get emotional state
  GET/POST /cycles/reminders/      → list/dismiss reminders
"""
from django.urls import path
from .views import (
    user_cycles,
    create_cycle,
    delete_cycle,
    predict,
    dashboard,
    chart_data,
    model_comparison,
    daily_log,
    all_daily_logs,
    emotional_state,
    reminders,
)

urlpatterns = [
    # Existing
    path("my-cycles/",         user_cycles),
    path("add/",               create_cycle),
    path("delete/",            delete_cycle),

    # Prediction
    path("predict/",           predict),

    # Dashboard + Charts
    path("dashboard/",         dashboard),
    path("chart-data/",        chart_data),
    path("model-comparison/",  model_comparison),

    # Daily tracking
    path("daily-log/",         daily_log),
    path("daily-log/all/",     all_daily_logs),
    path("emotional-state/",   emotional_state),

    # Reminders
    path("reminders/",         reminders),
]