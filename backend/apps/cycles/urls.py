"""URL routes for cycle endpoints."""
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
    path("my-cycles/",         user_cycles),
    path("add/",               create_cycle),
    path("delete/",            delete_cycle),
    path("predict/",           predict),
    path("dashboard/",         dashboard),
    path("chart-data/",        chart_data),
    path("model-comparison/",  model_comparison),
    path("daily-log/",         daily_log),
    path("daily-log/all/",     all_daily_logs),
    path("emotional-state/",   emotional_state),
    path("reminders/",         reminders),
]