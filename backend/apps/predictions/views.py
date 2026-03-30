"""Prediction API views."""

import logging
from django.http import JsonResponse
from core.decorators import api_login_required
from apps.cycles.models import CycleRecord, Prediction

logger = logging.getLogger(__name__)


@api_login_required
def prediction_summary(request):
    """
    GET /predictions/summary/
    Full prediction pipeline — Section 4 System Workflow.

    Feature Engineering → Ensemble (Ridge + RF + SVR + EWMA)
    → Confidence Interval → Variability → Model Comparison
    → Save to DB → Generate Reminders → Return response

    """
    profile = request.user.userprofile
    cycles = list(
        CycleRecord.objects.filter(user=profile).order_by("start_date")
    )

    if len(cycles) < 2:
        return JsonResponse({
            "error": "Not enough data. Please log at least 2 cycles to get predictions.",
            "cycles_logged": len(cycles),
        }, status=400)

    from apps.cycles.services import run_full_prediction, get_ewma_series, get_cycle_lengths
    result = run_full_prediction(profile, cycles)

    if "error" in result:
        return JsonResponse(result, status=400)

    result["ewma_series"] = get_ewma_series(cycles)
    result["raw_cycle_lengths"] = get_cycle_lengths(cycles)

    try:
        prediction_obj = Prediction.objects.get(id=result["prediction_id"])
        from apps.reminders.services import generate_and_save_reminders
        reminders_created = generate_and_save_reminders(profile, prediction_obj)
        result["reminders_generated"] = len(reminders_created)
    except Exception as e:
        logger.warning("Reminder generation failed: %s", e)
        result["reminders_generated"] = 0

    return JsonResponse(result)


@api_login_required
def prediction_history(request):
    """
    GET /predictions/history/
    Returns all past predictions for this user, newest first.
    Useful for showing prediction accuracy over time.
    """
    profile = request.user.userprofile

    predictions = Prediction.objects.filter(
        user=profile
    ).order_by("-created_at")[:20]  # last 20

    data = []
    for p in predictions:
        data.append({
            "id": p.id,
            "predicted_cycle_length": p.predicted_cycle_length,
            "predicted_next_start_date": str(p.predicted_next_start_date),
            "lower_confidence_bound": p.lower_confidence_bound,
            "upper_confidence_bound": p.upper_confidence_bound,
            "mae": p.mae,
            "rmse": p.rmse,
            "created_at": str(p.created_at.date()),
        })

    return JsonResponse({
        "predictions": data,
        "total": len(data),
    })