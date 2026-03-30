from django.contrib import admin
from django.urls import path,include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("auth/", include("apps.users.urls")),
    path('cycles/', include('apps.cycles.urls')),
    path("predictions/", include("apps.predictions.urls")),
    path("reminders/", include("apps.reminders.urls")),
    path("chatbot/", include("apps.chatbot.urls")),
]
