import json
import numpy as np
from datetime import timedelta

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from core.decorators import api_login_required

from apps.cycles.models import CycleRecord, DailyLog, Prediction, ModelMetrics, Reminder
from apps.cycles.services import (
    cycle_variability,
    variability_type,
    mean_cycle_length,
    confidence_interval,
    predict_next_start_date,
    recent_trend,
)
from apps.ml_engine.regression import (
    prepare_cycle_data, train_ridge_model, predict_next_length,
    ensemble_predict, compute_features,
)
from apps.ml_engine.evaluation import evaluate_model, evaluate_all_models


@api_login_required
def prediction_summary(request):
    """
    Full prediction pipeline — Section 4 System Workflow (Upgraded):
    Feature Engineering → Ensemble (Ridge + RF + SVR) → EWMA Smoothing →
    Final Prediction → Confidence Interval → Variability Classification →
    Model Comparison Table → Save → Reminders
    """
    cycles = list(CycleRecord.objects.filter(user=request.user.userprofile).order_by("start_date"))

    if len(cycles) < 3:
        return JsonResponse({
            "error": "Not enough data. Please log at least 3 cycles to get predictions."
        }, status=400)

    # Step 1: Prepare data
    cycle_lengths = prepare_cycle_data(cycles)
    features = compute_features(cycle_lengths)

    # Step 2: Ensemble Prediction (Ridge + Random Forest + SVR + EWMA)
    ensemble_pred, model_results = ensemble_predict(cycle_lengths)
    if ensemble_pred is None:
        return JsonResponse({"error": "Model training failed. Log more cycles."}, status=400)

    # Step 3: Final prediction comes directly from the weighted ensemble
    # (EWMA is already included as the 4th signal inside ensemble_predict)
    final_length = ensemble_pred

    # Extract ensemble metadata
    ensemble_meta = model_results.get("_ensemble", {})
    confidence_level = ensemble_meta.get("confidence", "unknown")

    # Step 5: Next Date : Dnext = Dlast + Cfinal
    last_start = cycles[-1].start_date
    predicted_date = last_start + timedelta(days=int(final_length))

    # Step 6: Confidence Interval — Equation (4.10): CI = Cfinal ± 1.96σ
    std_dev = float(np.std(cycle_lengths))
    ci_lower, ci_upper = confidence_interval(final_length, std_dev)

    # Step 7: Variability Classification
    var_value = cycle_variability(cycles)
    var_type = variability_type(var_value)

    # Step 8: Model Comparison Table (MAE & RMSE for each model)
    # Filter out _ensemble metadata key for evaluation
    trainable_results = {k: v for k, v in model_results.items() if k != "_ensemble"}
    model_comparison = evaluate_all_models(trainable_results, cycle_lengths)

    # Best model MAE/RMSE for saving
    best_mae = min((v["mae"] for v in model_comparison.values() if v["mae"] is not None), default=None)
    best_rmse = min((v["rmse"] for v in model_comparison.values() if v["rmse"] is not None), default=None)

    # Step 9: Save Prediction to DB
    prediction = Prediction.objects.create(
        user=request.user.userprofile,
        predicted_cycle_length=final_length,
        predicted_next_start_date=predicted_date,
        lower_confidence_bound=ci_lower,
        upper_confidence_bound=ci_upper,
        mae=best_mae,
        rmse=best_rmse,
    )

    # Save model metrics
    if best_mae is not None and best_rmse is not None:
        ModelMetrics.objects.create(
            prediction=prediction,
            mae=best_mae,
            rmse=best_rmse,
            training_data_size=len(cycle_lengths),
        )

    # Step 10: Generate Reminders
    _generate_reminders(request.user.userprofile, prediction, predicted_date)

    # Build individual model predictions for response
    individual_predictions = {}
    for name, info in model_results.items():
        if name != "_ensemble":
            individual_predictions[name] = info["prediction"]

    return JsonResponse({
        "predicted_cycle_length": final_length,
        "predicted_next_date": str(predicted_date),
        "confidence_interval": {
            "lower": ci_lower,
            "upper": ci_upper,
        },
        "prediction_confidence": confidence_level,
        "model_spread": ensemble_meta.get("spread"),
        "variability": {
            "std_dev": var_value,
            "type": var_type,
        },
        "features": features,
        "individual_predictions": individual_predictions,
        "model_comparison": model_comparison,
        "model_evaluation": {
            "best_mae": best_mae,
            "best_rmse": best_rmse,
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


@api_login_required
@csrf_exempt
def daily_log(request):
    """POST/GET daily symptom + lifestyle log.
    POST now also triggers emotional state classification and email suggestion.
    """
    from apps.ml_engine.emotional_state import EmotionalStateClassifier
    from apps.cycles.models import EmotionalState
    from apps.reminders.services import send_suggestion_email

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

        # --- Auto-classify emotional state from mood ---
        cycles = list(CycleRecord.objects.filter(user=user).order_by("start_date"))
        cycle_day = 14  # default mid-cycle
        if cycles:
            from datetime import date
            last_start = cycles[-1].start_date
            cycle_day = max(1, min((date.today() - last_start).days, 35))

        mood = data.get("mood", "neutral")
        mapped_emotions = [mood]
        stress = data.get("energy", 5)
        # If stress/energy is very low, add "tired" to emotions
        if stress is not None and int(stress) <= 3:
            mapped_emotions.append("tired")
        # If intensity is high, add relevant emotion
        intensity = data.get("intensity", 0)
        if intensity and int(intensity) >= 6:
            mapped_emotions.append("stressed")

        result = EmotionalStateClassifier.classify(
            cycle_day=cycle_day,
            selected_emotions=mapped_emotions,
        )

        # Save emotional state to DB
        EmotionalState.objects.update_or_create(
            user=user,
            log_date=log.log_date,
            defaults={
                "cycle_day": cycle_day,
                "selected_emotions": mapped_emotions,
                "predicted_state": result["state"],
                "subtype": result.get("subtype", ""),
                "confidence_level": result.get("confidence", "low"),
                "suggestion": result.get("suggestion", ""),
                "note": data.get("notes", ""),
            },
        )

        # Send suggestion email via Gmail
        try:
            send_suggestion_email(
                user=request.user,
                emotional_state=result["state"],
                suggestion=result.get("suggestion", ""),
                phase=EmotionalStateClassifier.get_phase(cycle_day),
                cycle_day=cycle_day,
            )
        except Exception as e:
            # Don't fail the log save if email fails
            import logging
            logging.getLogger(__name__).warning(f"Email send failed: {e}")

        return JsonResponse({
            "status": "success",
            "created": created,
            "emotional_state": {
                "classification": result,
                "cycle_day": cycle_day,
                "phase": EmotionalStateClassifier.get_phase(cycle_day),
                "selected_emotions": mapped_emotions,
            },
        })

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


@api_login_required
@csrf_exempt
def emotional_state_view(request):
    """
    POST: Classify emotional state using pure rule-based classifier.
    GET:  Classify from latest daily log (backward-compatible).
    No ML, no training — works immediately for every user.
    """
    from apps.ml_engine.emotional_state import EmotionalStateClassifier
    from apps.cycles.models import EmotionalState

    user = request.user.userprofile
    cycles = list(CycleRecord.objects.filter(user=user).order_by("start_date"))

    # Compute cycle day from latest cycle
    cycle_day = 14  # default mid-cycle
    if cycles:
        from datetime import date
        last_start = cycles[-1].start_date
        cycle_day = max(1, min((date.today() - last_start).days, 35))

    if request.method == "POST":
        # New flow: user selects emotions directly
        data = json.loads(request.body)
        selected_emotions = data.get("emotions", [])
        custom_note = data.get("note", "")
        req_cycle_day = data.get("cycle_day", cycle_day)

        result = EmotionalStateClassifier.classify(
            cycle_day=req_cycle_day,
            selected_emotions=selected_emotions,
            custom_note=custom_note,
        )

        # Save to DB
        EmotionalState.objects.update_or_create(
            user=user,
            log_date=data.get("log_date", None) or __import__("datetime").date.today(),
            defaults={
                "cycle_day": req_cycle_day,
                "selected_emotions": selected_emotions,
                "predicted_state": result["state"],
                "subtype": result.get("subtype", ""),
                "confidence_level": result.get("confidence", "low"),
                "suggestion": result.get("suggestion", ""),
                "note": custom_note,
            },
        )

        return JsonResponse({
            "classification": result,
            "cycle_day": req_cycle_day,
            "phase": EmotionalStateClassifier.get_phase(req_cycle_day),
            "selected_emotions": selected_emotions,
        })

    # GET: backward-compatible — classify from latest daily log
    latest_log = DailyLog.objects.filter(user=user).order_by("-log_date").first()
    if not latest_log:
        return JsonResponse(
            {"error": "No daily log found. Please log today's check-in or POST emotions directly."},
            status=400,
        )

    # Map old mood field to emotion list for rule-based classifier
    mood = latest_log.mood or "neutral"
    mapped_emotions = [mood]  # e.g. ["happy"], ["sad"], ["irritable"]

    result = EmotionalStateClassifier.classify(
        cycle_day=cycle_day,
        selected_emotions=mapped_emotions,
    )

    # Save to DB
    EmotionalState.objects.update_or_create(
        user=user,
        log_date=latest_log.log_date,
        defaults={
            "cycle_day": cycle_day,
            "selected_emotions": mapped_emotions,
            "predicted_state": result["state"],
            "subtype": result.get("subtype", ""),
            "confidence_level": result.get("confidence", "low"),
            "suggestion": result.get("suggestion", ""),
            "note": "",
        },
    )

    return JsonResponse({
        "log_date": str(latest_log.log_date),
        "classification": result,
        "cycle_day": cycle_day,
        "phase": EmotionalStateClassifier.get_phase(cycle_day),
        "selected_emotions": mapped_emotions,
    })
