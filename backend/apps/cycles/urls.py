from django.urls import path
from .views import user_cycles, create_cycle, delete_cycle

urlpatterns = [
    path("my-cycles/", user_cycles),
    path("add/", create_cycle),
    path("delete/", delete_cycle),
]
