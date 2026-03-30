"""Views for cycle tracking, prediction, dashboard, and reminders."""

import json
import logging
from datetime import timedelta, date as dt_date

from django.http import JsonResponse

from core.decorators import api_login_required
from .models import CycleRecord, DailyLog, Prediction, EmotionalState, Reminder

from .services import (
    get_cycle_lengths,
    mean_cycle_length,
    cycle_variability,
    variability_type,
    recent_trend,
    get_current_cycle_phase,
    get_ewma_series,
    run_full_prediction,
    run_model_comparison,
    get_pms_window,
    estimate_ovulation_date,
    predict_next_start_date,
    save_log_and_emotion,
    save_prediction_with_reminders,
    delete_cycle_safe,
    classify_emotional_state,
)

logger = logging.getLogger(__name__)


def _serialize_cycle(cycle):
    return {
        "id": cycle.id,
        "start_date": str(cycle.start_date),
        "end_date": str(cycle.end_date),
        "flow_intensity": cycle.flow_intensity,
        "symptoms": cycle.symptoms,
    }


def _clear_model_cache():
    try:
        from apps.ml_engine.regression import clear_model_cache
        clear_model_cache()
    except Exception:
        pass

@api_login_required
def user_cycles(request):
    """
    GET /cycles/my-cycles/
    Returns all cycle records + basic statistics.
    """
    cycles = list(CycleRecord.objects.filter(
        user=request.user.userprofile
    ).order_by("start_date"))

    data = [_serialize_cycle(c) for c in cycles]

    # Attach basic stats
    stats = {}
    if len(cycles) >= 2:
        var = cycle_variability(cycles)
        stats = {
            "mean_cycle_length": mean_cycle_length(cycles),
            "variability": var,
            "variability_type": variability_type(var),
            "recent_trend": recent_trend(cycles),
            "total_cycles": len(cycles),
        }

    return JsonResponse({"cycles": data, "stats": stats})


@api_login_required
def create_cycle(request):
    """
    POST /cycles/add/
    Create or update a CycleRecord. Clears ml_engine model cache on new data.
    """
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    start_date = data.get("start_date")
    if not start_date:
        return JsonResponse({"error": "start_date is required."}, status=400)

    start = dt_date.fromisoformat(start_date)
    period_length = int(data.get("period_length", 5))
    end_date_str = data.get("end_date")
    end = dt_date.fromisoformat(end_date_str) if end_date_str else start + timedelta(days=period_length - 1)
    flow_intensity = data.get("flow_intensity", "medium")
    symptoms = data.get("symptoms", {})
    profile = request.user.userprofile

    cycle, created = CycleRecord.objects.update_or_create(
        user=profile,
        start_date=start,
        defaults={
            "end_date": end,
            "flow_intensity": flow_intensity,
            "symptoms": symptoms,
        }
    )

    _clear_model_cache()

    return JsonResponse({
        "status": "created" if created else "updated",
        "cycle": _serialize_cycle(cycle)
    })


@api_login_required
def delete_cycle(request):
    """POST /cycles/delete/ — Delete a CycleRecord by start_date."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    start_date = data.get("start_date")
    if not start_date:
        return JsonResponse({"error": "start_date is required."}, status=400)

    profile = request.user.userprofile
    deleted = delete_cycle_safe(profile, start_date)
    _clear_model_cache()

    return JsonResponse({"status": "deleted", "count": deleted})


@api_login_required
def predict(request):
    """
    GET /cycles/predict/
    Runs full ensemble prediction and saves result to Prediction table.

    Returns:
      - predicted_cycle_length
      - predicted_next_start_date
      - ovulation_estimate
      - pms_window_start
      - lower/upper confidence bounds
      - confidence label
      - current cycle phase + day
      - individual model predictions + weights
      - model comparison table (MAE/RMSE per model)
      - ewma_series (for chart)
    """
    profile = request.user.userprofile
    cycles = list(CycleRecord.objects.filter(user=profile).order_by("start_date"))

    if len(cycles) < 2:
        return JsonResponse({
            "error": "Need at least 2 cycle records to make a prediction.",
            "cycles_logged": len(cycles),
        }, status=400)

    result = run_full_prediction(profile, cycles)

    result["ewma_series"] = get_ewma_series(cycles)
    result["raw_cycle_lengths"] = get_cycle_lengths(cycles)

    return JsonResponse(result)


@api_login_required
def dashboard(request):
    """
    GET /cycles/dashboard/
    Returns everything the frontend dashboard needs in a single API call:
      - latest prediction
      - cycle stats
      - current phase
      - latest emotional state
      - pending reminders
      - last daily log
    """
    profile = request.user.userprofile
    cycles = list(CycleRecord.objects.filter(user=profile).order_by("start_date"))

    var = cycle_variability(cycles)
    phase, cycle_day = get_current_cycle_phase(cycles)
    mean = mean_cycle_length(cycles)

    latest_pred = Prediction.objects.filter(user=profile).order_by("-created_at").first()
    prediction_data = None
    if latest_pred:
        ovulation = estimate_ovulation_date(latest_pred.predicted_next_start_date)
        pms_start, in_pms = get_pms_window(latest_pred.predicted_next_start_date)
        prediction_data = {
            "id": latest_pred.id,
            "predicted_cycle_length": latest_pred.predicted_cycle_length,
            "predicted_next_start_date": str(latest_pred.predicted_next_start_date),
            "ovulation_estimate": str(ovulation) if ovulation else None,
            "pms_window_start": str(pms_start) if pms_start else None,
            "currently_in_pms": in_pms,
            "lower_confidence_bound": latest_pred.lower_confidence_bound,
            "upper_confidence_bound": latest_pred.upper_confidence_bound,
            "mae": latest_pred.mae,
            "rmse": latest_pred.rmse,
            "created_at": str(latest_pred.created_at.date()),
        }

    latest_emotion = EmotionalState.objects.filter(user=profile).order_by("-log_date").first()
    emotion_data = None
    if latest_emotion:
        emotion_data = {
            "state": latest_emotion.predicted_state,
            "subtype": latest_emotion.subtype,
            "suggestion": latest_emotion.suggestion,
            "log_date": str(latest_emotion.log_date),
        }

    reminders = list(
        Reminder.objects.filter(user=profile, status="pending")
        .order_by("reminder_date")
        .values("id", "reminder_text", "reminder_date", "status")
    )
    for r in reminders:
        r["reminder_date"] = str(r["reminder_date"])

    last_log = DailyLog.objects.filter(user=profile).order_by("-log_date").first()
    log_data = None
    if last_log:
        log_data = {
            "log_date": str(last_log.log_date),
            "mood": last_log.mood,
            "energy": last_log.energy,
            "intensity": last_log.intensity,
            "symptoms": last_log.symptoms,
            "notes": last_log.notes,
        }

    return JsonResponse({
        "cycles_logged": len(cycles),
        "mean_cycle_length": mean,
        "variability": var,
        "variability_type": variability_type(var),
        "current_phase": phase,
        "current_cycle_day": cycle_day,
        "recent_trend": recent_trend(cycles),
        "ewma_series": get_ewma_series(cycles),
        "raw_cycle_lengths": get_cycle_lengths(cycles),
        "latest_prediction": prediction_data,
        "latest_emotional_state": emotion_data,
        "pending_reminders": reminders,
        "last_daily_log": log_data,
    })


@api_login_required
def chart_data(request):
    """
    GET /cycles/chart-data/
    Returns raw cycle lengths + EWMA smoothed series for frontend charts.
    Frontend uses this to draw:
      - Bar/line chart of raw cycle lengths
      - EWMA trend line overlay
      - Prediction point marker
    """
    profile = request.user.userprofile
    cycles = list(CycleRecord.objects.filter(user=profile).order_by("start_date"))
    lengths = get_cycle_lengths(cycles)
    ewma = get_ewma_series(cycles)

    labels = [f"Cycle {i+1}" for i in range(len(lengths))]

    latest_pred = Prediction.objects.filter(user=profile).order_by("-created_at").first()

    return JsonResponse({
        "labels": labels,
        "raw_cycle_lengths": lengths,
        "ewma_series": ewma,
        "mean": mean_cycle_length(cycles),
        "predicted_next": latest_pred.predicted_cycle_length if latest_pred else None,
        "lower_ci": latest_pred.lower_confidence_bound if latest_pred else None,
        "upper_ci": latest_pred.upper_confidence_bound if latest_pred else None,
    })


@api_login_required
def model_comparison(request):
    """
    GET /cycles/model-comparison/
    Runs baseline comparison and returns MAE/RMSE table for all models.
    Used by the frontend to show the model evaluation table.
    """
    profile = request.user.userprofile
    cycles = list(CycleRecord.objects.filter(user=profile).order_by("start_date"))

    if len(cycles) < 3:
        return JsonResponse({"error": "Need at least 3 cycles for model comparison."}, status=400)

    results = run_model_comparison(cycles)
    return JsonResponse({"comparison": results})


@api_login_required
def daily_log(request):
    """
    GET  /cycles/daily-log/ → return today's log
    POST /cycles/daily-log/ → create or update today's log
    """
    profile = request.user.userprofile

    if request.method == "GET":
        log_date_str = request.GET.get("date", str(dt_date.today()))
        try:
            log_date = dt_date.fromisoformat(log_date_str)
        except ValueError:
            return JsonResponse({"error": "Invalid date format."}, status=400)

        log = DailyLog.objects.filter(user=profile, log_date=log_date).first()
        if not log:
            return JsonResponse({"log": None})

        return JsonResponse({
            "log": {
                "log_date": str(log.log_date),
                "mood": log.mood,
                "energy": log.energy,
                "intensity": log.intensity,
                "symptoms": log.symptoms,
                "notes": log.notes,
            }
        })

    if request.method == "POST":
        data = json.loads(request.body)
        log_date_str = data.get("log_date", str(dt_date.today()))
        log_date = dt_date.fromisoformat(log_date_str)

        symptoms = data.get("symptoms", [])
        if isinstance(symptoms, dict):
            symptoms = [k for k, v in symptoms.items() if v]

        log, created = DailyLog.objects.update_or_create(
            user=profile,
            log_date=log_date,
            defaults={
                "mood":      data.get("mood", "neutral"),
                "energy":    int(data.get("energy", 5)),
                "intensity": int(data.get("intensity", 0)),
                "symptoms":  symptoms,
                "notes":     data.get("notes", ""),
            }
        )

        emotional_state_data = None
        email_status = None
        try:
            cycle_records = list(
                CycleRecord.objects.filter(user=profile).order_by("start_date")
            )
            emotional_state_data = classify_emotional_state(log, cycle_records)

            if emotional_state_data and emotional_state_data.get("classification"):
                classification = emotional_state_data["classification"]

                EmotionalState.objects.update_or_create(
                    user=profile,
                    log_date=log.log_date,
                    defaults={
                        "cycle_day": int(emotional_state_data.get("cycle_day") or 14),
                        "selected_emotions": emotional_state_data.get("selected_emotions", []),
                        "predicted_state": classification.get("state", "neutral"),
                        "subtype": classification.get("subtype", "") or "",
                        "confidence_level": classification.get("confidence", "low") or "low",
                        "suggestion": classification.get("suggestion", "") or "",
                        "note": log.notes or "",
                    },
                )

                if created:
                    from apps.reminders.services import send_suggestion_email
                    email_status = send_suggestion_email(
                        request.user,
                        classification.get("state", "neutral"),
                        classification.get("suggestion", ""),
                        emotional_state_data.get("phase"),
                        emotional_state_data.get("cycle_day"),
                    )
        except Exception as exc:
            logger.exception(
                "Failed to classify emotional state for user %s on %s",
                profile.user.id,
                log.log_date,
                exc_info=True,
            )

        return JsonResponse({
            "status": "created" if created else "updated",
            "log": {
                "log_date":  str(log.log_date),
                "mood":      log.mood,
                "energy":    log.energy,
                "intensity": log.intensity,
                "symptoms":  log.symptoms,
            },
            "emotional_state": emotional_state_data,
            "email_status": email_status,
        })

    return JsonResponse({"error": "GET or POST required."}, status=405)


@api_login_required
def all_daily_logs(request):
    """
    GET /cycles/daily-log/all/ → return all daily logs for the user
    Used by the frontend on mount to populate the Insights tab.
    """
    if request.method != "GET":
        return JsonResponse({"error": "GET required."}, status=405)

    profile = request.user.userprofile
    logs = DailyLog.objects.filter(user=profile).order_by("-log_date")

    return JsonResponse({
        "daily_logs": [
            {
                "log_date":  str(log.log_date),                "mood":      log.mood,
                "energy":    log.energy,
                "intensity": log.intensity,
                "symptoms":  log.symptoms if isinstance(log.symptoms, list)
                             else list(log.symptoms.keys()) if isinstance(log.symptoms, dict)
                             else [],
                "notes":     log.notes or "",
            }
            for log in logs
        ]
    })


@api_login_required
def emotional_state(request):
    """
    GET  /cycles/emotional-state/ → latest emotional state
    POST /cycles/emotional-state/ → classify + save emotional state
    """
    profile = request.user.userprofile

    if request.method == "GET":
        state = EmotionalState.objects.filter(user=profile).order_by("-log_date").first()
        if not state:
            return JsonResponse({"emotional_state": None})
        return JsonResponse({
            "emotional_state": {
                "state": state.predicted_state,
                "subtype": state.subtype,
                "confidence_level": state.confidence_level,
                "suggestion": state.suggestion,
                "log_date": str(state.log_date),
                "cycle_day": state.cycle_day,
                "selected_emotions": state.selected_emotions,
            }
        })

    if request.method == "POST":
        data = json.loads(request.body)
        selected_emotions = data.get("selected_emotions", [])
        note = data.get("note", "")
        log_date = dt_date.fromisoformat(data.get("log_date", str(dt_date.today())))

        cycles = list(CycleRecord.objects.filter(user=profile).order_by("start_date"))
        _, cycle_day = get_current_cycle_phase(cycles)
        cycle_day = cycle_day or 14

        from apps.ml_engine.emotional_state import EmotionalStateClassifier
        result = EmotionalStateClassifier.classify(cycle_day, selected_emotions, custom_note=note)

        state, created = EmotionalState.objects.update_or_create(
            user=profile,
            log_date=log_date,
            defaults={
                "cycle_day": cycle_day,
                "selected_emotions": selected_emotions,
                "predicted_state": result["state"],
                "subtype": result.get("subtype", ""),
                "confidence_level": result.get("confidence", "low"),
                "suggestion": result.get("suggestion", ""),
                "note": note,
            }
        )

        return JsonResponse({
            "status": "created" if created else "updated",
            "emotional_state": {
                "state": result["state"],
                "subtype": result.get("subtype", ""),
                "confidence": result.get("confidence", "low"),
                "suggestion": result.get("suggestion", ""),
                "cycle_day": cycle_day,
            }
        })

    return JsonResponse({"error": "GET or POST required."}, status=405)


@api_login_required
def reminders(request):
    """
    GET  /cycles/reminders/         → list pending reminders
    POST /cycles/reminders/dismiss/ → dismiss a reminder
    """
    profile = request.user.userprofile

    if request.method == "GET":
        pending = Reminder.objects.filter(
            user=profile, status="pending"
        ).order_by("reminder_date")

        def _infer_reminder_type(text):
            t = (text or "").lower()
            if "ovulation window" in t:
                return "ovulation"
            if "pms window" in t:
                return "pms-window"
            if "expected in 2 days" in t:
                return "2-day-before"
            if "expected tomorrow" in t:
                return "1-day-before"
            if "expected today" in t:
                return "same-day"
            return "period"

        data = []
        today = dt_date.today()
        for r in pending:
            days_until = (r.reminder_date - today).days
            data.append({
                "id": r.id,
                "message": r.reminder_text,
                "reminder_type": _infer_reminder_type(r.reminder_text),
                "reminder_date": str(r.reminder_date),
                "status": r.status,
                "dismissed": r.status != "pending",
                "days_until": days_until,
            })

        return JsonResponse({"reminders": data})

    if request.method == "POST":
        data = json.loads(request.body)
        reminder_id = data.get("id")
        action = data.get("action", "dismiss")

        try:
            reminder = Reminder.objects.get(id=reminder_id, user=profile)
            reminder.status = "dismissed" if action == "dismiss" else "sent"
            reminder.save()
            return JsonResponse({"status": "updated", "reminder_id": reminder_id})
        except Reminder.DoesNotExist:
            return JsonResponse({"error": "Reminder not found."}, status=404)

    return JsonResponse({"error": "GET or POST required."}, status=405)



