"""
predictions/urls.py — Cleaned Up.

REMOVED from here (they belong in cycles/urls.py only):
  - daily-log/        → use /cycles/daily-log/
  - emotional-state/  → use /cycles/emotional-state/

Keeping only prediction-specific endpoints:
  GET /predictions/summary/   → full ensemble prediction
  GET /predictions/history/   → past predictions list  (NEW)
"""
from django.urls import path
from .views import prediction_summary, prediction_history

urlpatterns = [
    path("summary/",  prediction_summary),
    path("history/",  prediction_history),   # NEW
]