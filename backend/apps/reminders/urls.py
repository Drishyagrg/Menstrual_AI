from django.urls import path
from .views import reminder_status, all_reminders, todays_reminders, dismiss

urlpatterns = [
    path("status/",   reminder_status),
    path("all/",      all_reminders),
    path("today/",    todays_reminders),
    path("dismiss/",  dismiss),
]