from django.urls import path
from .views import prediction_summary

urlpatterns = [
    path("summary/", prediction_summary),
]
