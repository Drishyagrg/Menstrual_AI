from django.shortcuts import render

# Create your views here.
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from apps.cycles.models import CycleRecord
from .services import check_period_reminder

@login_required
def reminder_status(request):
    cycles = list(
        CycleRecord.objects.filter(user=request.user.userprofile)
    )

    reminder = check_period_reminder(cycles)
    
    return JsonResponse({
        "reminder": reminder
    })