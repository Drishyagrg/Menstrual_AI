from django.urls import path
from .views import reminder_status, all_reminders, todays_reminders, dismiss

urlpatterns = [
    path("status/",   reminder_status),    # existing
    path("all/",      all_reminders),      # NEW
    path("today/",    todays_reminders),   # NEW
    path("dismiss/",  dismiss),            # NEW
]