import json
import numpy as np
from datetime import timedelta

from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt

from apps.cycles.models import CycleRecord, DailyLog, Prediction, ModelMetrics, Reminder
from apps.cycles.services import (
    cycle_variability,
    variability_type,
    mean_cycle_length,
    confidence_interval,
    predict_next_start_date,
    recent_trend,
)
from apps.ml_engine.regression import prepare_cycle_data, train_ridge_model, predict_next_length
from apps.ml_engine.ewma import apply_ewma
from apps.ml_engine.evaluation import evaluate_model


@login_required
def prediction_summary(request):
    """
    Full prediction pipeline — Section 4 System Workflow:
    Feature Engineering → Ridge Regression → EWMA Smoothing →
    Final Prediction → Confidence Interval → Variability Classification → Save
    """
    cycles = list(CycleRecord.objects.filter(user=request.user.userprofile).order_by("start_date"))

    if len(cycles) < 3:
        return JsonResponse({
            "error": "Not enough data. Please log at least 3 cycles to get predictions."
        }, status=400)

    # --- Step 1: Prepare data ---
    cycle_lengths = prepare_cycle_data(cycles)

    # --- Step 2: Ridge Regression (Section 4.4.1) ---
    model, last_length, features = train_ridge_model(cycle_lengths)
    if model is None:
        return JsonResponse({"error": "Model training failed. Log more cycles."}, status=400)

    regression_pred = predict_next_length(model, cycle_lengths)

    # --- Step 3: EWMA Smoothing (Section 4.5, Equation 4.7) ---
    ewma_pred = apply_ewma(cycle_lengths)

    # --- Step 4: Final Prediction — Equation (4.8) ---
    # Combine regression + EWMA for stability
    final_length = round((regression_pred + ewma_pred) / 2, 2)

    # --- Step 5: Next Date — Equation (4.9): Dnext = Dlast + Cfinal ---
    last_start = cycles[-1].start_date
    predicted_date = last_start + timedelta(days=int(final_length))

    # --- Step 6: Confidence Interval — Equation (4.10): CI = Cfinal ± 1.96σ ---
    std_dev = float(np.std(cycle_lengths))
    ci_lower, ci_upper = confidence_interval(final_length, std_dev)

    # --- Step 7: Variability Classification (Section 4.8) ---
    var_value = cycle_variability(cycles)
    var_type = variability_type(var_value)

    # --- Step 8: Model Evaluation ---
    mae, rmse = evaluate_model(model, cycle_lengths)

    # --- Step 9: Save Prediction to DB ---
    prediction = Prediction.objects.create(
        user=request.user.userprofile,
        predicted_cycle_length=final_length,
        predicted_next_start_date=predicted_date,
        lower_confidence_bound=ci_lower,
        upper_confidence_bound=ci_upper,
        mae=mae,
        rmse=rmse,
    )

    # Save model metrics
    if mae is not None and rmse is not None:
        ModelMetrics.objects.create(
            prediction=prediction,
            mae=mae,
            rmse=rmse,
            training_data_size=len(cycle_lengths),
        )

    # --- Step 10: Generate Reminders (Section 4.9) ---
    _generate_reminders(request.user.userprofile, prediction, predicted_date)

    return JsonResponse({
        "predicted_cycle_length": final_length,
        "predicted_next_date": str(predicted_date),
        "confidence_interval": {
            "lower": ci_lower,
            "upper": ci_upper,
        },
        "variability": {
            "std_dev": var_value,
            "type": var_type,
        },
        "features": features,   # mean, std_dev, trend (feature engineering output)
        "model_evaluation": {
            "mae": mae,
            "rmse": rmse,
            "training_samples": len(cycle_lengths),
        },
        "prediction_id": prediction.id,
    })


def _generate_reminders(user_profile, prediction, predicted_date):
    """
    Reminder Generation — Section 4.9.
    R1 = Dnext - 2  (Equation 4.11)
    R2 = Dnext - 1  (Equation 4.12)
    R3 = Dnext      (Equation 4.13)
    """
    Reminder.objects.filter(user=user_profile, prediction=prediction).delete()
    reminders = [
        (predicted_date - timedelta(days=2), "Your period is expected in 2 days. Take care."),
        (predicted_date - timedelta(days=1), "Your period is expected tomorrow. Prepare accordingly."),
        (predicted_date,                     "Your period is expected today. Stay comfortable."),
    ]
    for r_date, r_text in reminders:
        Reminder.objects.create(
            user=user_profile,
            prediction=prediction,
            reminder_text=r_text,
            reminder_date=r_date,
        )


@login_required
@csrf_exempt
def daily_log(request):
    """POST/GET daily symptom + lifestyle log."""
    user = request.user.userprofile

    if request.method == "POST":
        data = json.loads(request.body)
        log, created = DailyLog.objects.update_or_create(
            user=user,
            log_date=data.get("log_date"),
            defaults={
                "mood": data.get("mood"),
                "energy": data.get("energy", 5),
                "intensity": data.get("intensity", 0),
                "symptoms": data.get("symptoms", {}),
                "notes": data.get("notes", ""),
            }
        )
        return JsonResponse({"status": "success", "created": created})

    elif request.method == "GET":
        logs = DailyLog.objects.filter(user=user).order_by("-log_date")
        data = [
            {
                "date": str(l.log_date),
                "mood": l.mood,
                "energy": l.energy,
                "intensity": l.intensity,
                "symptoms": l.symptoms,
                "notes": l.notes,
            }
            for l in logs
        ]
        return JsonResponse({"daily_logs": data})

    return JsonResponse({"error": "Method not allowed"}, status=405)