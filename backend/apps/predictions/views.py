from django.shortcuts import render

# Create your views here.
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from apps.cycles.models import CycleRecord
from apps.ml_engine.regression import (
    prepare_cycle_data,
    train_ridge_model,
    predict_next_length
)
from apps.ml_engine.ewma import apply_ewma
from apps.ml_engine.evaluation import evaluate_model
from datetime import timedelta
import numpy as np

from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from apps.cycles.models import DailyLog
import json


# from apps.cycles.services import (
#     mean_cycle_length,
#     cycle_variability,
#     variability_type,
# )

# from .services import infer_daily_suggestions

@login_required
def prediction_summary(request):
    # cycles = list(
    #     CycleRecord.objects.filter(user=request.user.userprofile)
    # )
    cycles = CycleRecord.objects.filter(
        user=request.user.userprofile
    ).order_by('start_date')

    cycle_lengths = prepare_cycle_data(cycles)

    if len(cycle_lengths)<3:
        return JsonResponse({
            "error": "Not enough data to make predictions. Please log more cycles."
        }, status=400)

    model, last_length = train_ridge_model(cycle_lengths)

    predicted_length = predict_next_length(model, last_length)

    ewma_length = apply_ewma(cycle_lengths)

    # Combine regression and EWMA predictions 
    final_length = (predicted_length + ewma_length) / 2

    last_start = cycles.last().start_date
    predicted_date = last_start +timedelta(days=int(final_length ))

    # Confidense Interval
    std_dev = np.std(cycle_lengths)
    ci_lower = final_length - 1.96 * std_dev
    ci_upper = final_length + 1.96 * std_dev

    mae, rmse = evaluate_model(model, cycle_lengths)

    return JsonResponse({
        "predicted_cycle_length": round(final_length, 2),
        "predicted_next_date": predicted_date,
        "confidence_interval": {
            "lower": round(ci_lower, 2),
            "upper": round(ci_upper, 2)
        },
        "model_evaluation": {
            "mae": mae,
            "rmse": rmse
        }
    })


@login_required
@csrf_exempt
def daily_log(request):
    user = request.user.userprofile

    if request.method == "POST":
        data = json.loads(request.body)
        log, created = DailyLog.objects.update_or_create(
            user=user,
            log_date=data.get("log_date"),
            defaults={
                "mood": data.get("mood"),
                "energy": data.get("energy"),
                "symptoms": data.get("symptoms", {}),
                "notes": data.get("notes", "")
            }
        )
        return JsonResponse({"status": "success", "created": created})

    elif request.method == "GET":
        logs = DailyLog.objects.filter(user=user).order_by("-log_date")
        data = [
            {
                "date": l.log_date,
                "mood": l.mood,
                "energy": l.energy,
                "symptoms": l.symptoms,
                "notes": l.notes
            } for l in logs
        ]
        return JsonResponse({"daily_logs": data})




    # return JsonResponse({
    #     "mean_cycle_length": mean_cycle_length(cycles),
    #     "variability": cycle_variability(cycles),
    #     "variability_type": variability_type(cycle_variability(cycles)),
    #     "daily_suggestions": infer_daily_state(cycles),
    # })