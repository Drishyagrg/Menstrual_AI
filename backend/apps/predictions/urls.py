from django.urls import path
from .views import prediction_summary, daily_log, emotional_state_view

urlpatterns = [
    path("summary/", prediction_summary),
    path("daily-log/", daily_log),
    path("emotional-state/", emotional_state_view),
]
