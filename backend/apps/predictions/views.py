"""
predictions/views.py — Fully Upgraded.

Fixes over original:
  1. Uses run_full_prediction() from cycles/services — single source of truth
     (no more duplicate prediction logic scattered across files)
  2. Model evaluation uses walk-forward MAE (not training data MAE)
  3. best_mae is now ensemble MAE, not min of individual models
  4. daily_log and emotional_state_view REMOVED from here
     → They live in cycles/views.py only (no more duplicate conflict)
  5. Minimum cycle check reduced to 2 (ensemble falls back gracefully)
  6. All reminder generation goes through reminders/services (not inline)
  7. Response includes ovulation_estimate and pms_window_start

Endpoints (predictions/urls.py):
  GET /predictions/summary/   → full prediction pipeline
  GET /predictions/history/   → past predictions for this user  (NEW)
"""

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

    FIXED:
      - Delegates to run_full_prediction() — no duplicate logic
      - Reminder generation uses reminders/services
      - Walk-forward MAE used for model comparison
      - Minimum 2 cycles (not 3) — ensemble handles fallback internally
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

    # ── Run full pipeline (trains, saves, generates reminders) ──
    from apps.cycles.services import run_full_prediction, get_ewma_series, get_cycle_lengths
    result = run_full_prediction(profile, cycles)

    if "error" in result:
        return JsonResponse(result, status=400)

    # ── Attach EWMA series for chart ──────────────────────────
    result["ewma_series"] = get_ewma_series(cycles)
    result["raw_cycle_lengths"] = get_cycle_lengths(cycles)

    # ── Generate reminders via reminders/services ──────────────
    # run_full_prediction already creates the Prediction record,
    # so we fetch it and pass to reminder generator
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