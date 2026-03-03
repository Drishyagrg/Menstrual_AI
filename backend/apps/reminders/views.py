from django.http import JsonResponse
from core.decorators import api_login_required
from apps.cycles.models import CycleRecord
from .services import check_period_reminder

@api_login_required
def reminder_status(request):
    cycles = list(
        CycleRecord.objects.filter(user=request.user.userprofile)
    )

    reminder = check_period_reminder(cycles)
    
    return JsonResponse({
        "reminder": reminder
    })