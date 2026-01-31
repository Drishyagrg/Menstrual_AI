from django.urls import path
from .views import user_cycles

urlpatterns = [
    path("my-cycles/", user_cycles),
]
