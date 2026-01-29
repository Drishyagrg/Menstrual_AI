from django.shortcuts import render

# Create your views here.
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from apps.cycles.models import CycleRecord
from apps.cycles.services import (
    mean_cycle_length,
    cycle_variability,
    variability_type,
)

from .services import infer_daily_state

@login_required
def prediction_summary(request):
    cycles = list(
        CycleRecord.objects.filter(user=request.user.userprofile)
    )

    return JsonResponse({
        "mean_cycle_length": mean_cycle_length(cycles),
        "variability": cycle_variability(cycles),
        "variability_type": variability_type(cycle_variability(cycles)),
        "daily_suggestions": infer_daily_state(cycles),
    })