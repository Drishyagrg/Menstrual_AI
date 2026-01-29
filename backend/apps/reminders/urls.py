from django.urls import path
from .views import reminder_status

urlpatterns = [
    path("status/", reminder_status),
]
