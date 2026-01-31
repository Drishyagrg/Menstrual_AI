from django.contrib import admin
from .models import CycleRecord

# admin.site.register(CycleRecord)   

@admin.register(CycleRecord)
class CycleRecordAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "start_date",
        "end_date",
        "flow_intensity",
        "created_at",
    )
    list_filter = ("flow_intensity", "start_date", "end_date")
    search_fields = ("user__user__username",)   

    