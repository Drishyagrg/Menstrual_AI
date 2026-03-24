"""
cycles/services.py — Fully Upgraded.

Fixes & additions over original:
  1. predict_next_start_date now uses ENSEMBLE (ml_engine) not just mean
  2. Prediction result is SAVED to DB after every ensemble run
  3. ModelMetrics saved alongside Prediction
  4. Ovulation estimate added (predicted_date - 14 days)
  5. Cycle phase detection added (menstrual/follicular/ovulation/luteal)
  6. PMS window check added
  7. Auto-create Reminder after prediction
  8. Auto-save Suggestion after prediction
  9. EWMA series exposed for frontend chart
  10. Full model comparison table from baseline_comparison
  11. Confidence interval uses ensemble std_dev (not just raw stdev)
"""

import statistics
import logging
from datetime import timedelta, date
from django.db import transaction
import numpy as np


logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# CORE CYCLE STATISTICS  (Equations 4.1 – 4.4)
# ═══════════════════════════════════════════════════════════

def get_cycle_lengths(cycles):
    """Equation (4.1): Ci = StartDate(i+1) - StartDate(i)"""
    lengths = []
    for i in range(1, len(cycles)):
        delta = (cycles[i].start_date - cycles[i - 1].start_date).days
        if 10 < delta < 200:   # sanity filter
            lengths.append(delta)
    return lengths


def mean_cycle_length(cycles):
    """Equation (4.2): µ = (1/n) * Σ Ci"""
    if len(cycles) < 2:
        return None
    lengths = get_cycle_lengths(cycles)
    if not lengths:
        return None
    return round(sum(lengths) / len(lengths), 2)


def cycle_variability(cycles):
    """
    Equation (4.3): σ = sqrt((1/n) * Σ(Ci - µ)²)
    Standard deviation of cycle lengths.
    Requires at least 3 cycles for meaningful variability.
    """
    if len(cycles) < 3:
        return None
    lengths = get_cycle_lengths(cycles)
    if len(lengths) < 2:
        return None
    return round(statistics.stdev(lengths), 2)


def recent_trend(cycles):
    """
    Equation (4.4): T = Cn - Cn-1
    Short-term directional change in cycle length.
    """
    lengths = get_cycle_lengths(cycles)
    if len(lengths) < 2:
        return None
    return round(lengths[-1] - lengths[-2], 2)


def variability_type(value, threshold=5):
    """
    Cycle Variability Classification — Section 4.8.
    Regular: σ ≤ 2
    Moderately Irregular: 2 < σ ≤ threshold
    Irregular: σ > threshold
    """
    if value is None:
        return "Insufficient data"
    if value <= 2:
        return "Regular"
    if value <= threshold:
        return "Moderately Irregular"
    return "Irregular"


def confidence_interval(final_length, std_dev):
    """
    Equation (4.10): CI = Cfinal ± 1.96 * σ
    95% confidence interval for predicted cycle length.
    """
    if std_dev is None or std_dev == 0:
        return round(final_length - 2, 2), round(final_length + 2, 2)
    lower = round(final_length - 1.96 * std_dev, 2)
    upper = round(final_length + 1.96 * std_dev, 2)
    return lower, upper


# ═══════════════════════════════════════════════════════════
# CYCLE PHASE DETECTION  (NEW)
# ═══════════════════════════════════════════════════════════

def get_current_cycle_phase(cycles):
    """
    Determine current cycle phase based on today's date vs last cycle start.
    Returns: phase name + day number in current cycle.

    Phases:
      Menstrual   → Days 1–5
      Follicular  → Days 6–13
      Ovulation   → Days 14–16
      Luteal      → Days 17–end
    """
    if not cycles:
        return None, None

    last_start = cycles[-1].start_date
    today = date.today()
    cycle_day = (today - last_start).days + 1  # Day 1 = start date

    if cycle_day <= 0:
        return "unknown", cycle_day
    elif cycle_day <= 5:
        phase = "menstrual"
    elif cycle_day <= 13:
        phase = "follicular"
    elif cycle_day <= 16:
        phase = "ovulation"
    else:
        phase = "luteal"

    return phase, cycle_day


def classify_emotional_state(log, cycle_records):
    """
    Classify emotional state for a given `DailyLog` using the rule-based engine.

    Returns a structure matching the frontend expectations:
      - `classification`: { state, subtype, confidence, suggestion }
      - `phase`: cycle phase name
      - `cycle_day`: int
      - `selected_emotions`: list of emotions fed into the classifier
    """
    # Import here to avoid import-time coupling across Django apps.
    from apps.ml_engine.emotional_state import EmotionalStateClassifier

    log_date = getattr(log, "log_date", None) or date.today()

    # Determine the most recent cycle start on/before the log date.
    last_start = None
    for c in cycle_records or []:
        if getattr(c, "start_date", None) and c.start_date <= log_date:
            last_start = c.start_date

    if last_start is None:
        cycle_day = 14  # safe default
    else:
        cycle_day = (log_date - last_start).days + 1
        cycle_day = max(1, min(int(cycle_day), 35))

    phase = EmotionalStateClassifier.get_phase(cycle_day)

    mood = getattr(log, "mood", None) or "neutral"
    energy = getattr(log, "energy", 5)
    intensity = getattr(log, "intensity", 0)
    notes = getattr(log, "notes", "") or ""

    # Map DailyLog mood to classifier emotion keys.
    mood_map = {
        "happy": ["happy"],
        "neutral": [],
        "low": ["sad"],
        "sad": ["sad"],
        "irritable": ["irritable"],
    }
    selected_emotions = list(mood_map.get(mood, []))

    # Symptoms arrive from the frontend as a list like ["Cramps", "Fatigue", ...].
    symptoms = getattr(log, "symptoms", []) or []
    if isinstance(symptoms, dict):
        symptoms = [k for k, v in symptoms.items() if v]
    symptoms_lower = {str(s).lower() for s in symptoms if s}

    # Heuristics to enrich selected emotions from numeric fields/symptoms.
    if int(energy) <= 3 or "fatigue" in symptoms_lower:
        selected_emotions.append("tired")
    if int(intensity) >= 6 or "cramps" in symptoms_lower:
        selected_emotions.append("stressed")
    if "mood swings" in symptoms_lower:
        selected_emotions.append("worried")

    # De-duplicate while preserving order.
    seen = set()
    selected_emotions = [e for e in selected_emotions if not (e in seen or seen.add(e))]

    result = EmotionalStateClassifier.classify(
        cycle_day=cycle_day,
        selected_emotions=selected_emotions,
        custom_note=notes,
    )

    return {
        "classification": {
            "state": result.get("state", "neutral"),
            "subtype": result.get("subtype", ""),
            "confidence": result.get("confidence", "low"),
            "suggestion": result.get("suggestion", ""),
            "reason": result.get("reason", ""),
        },
        "phase": phase,
        "cycle_day": cycle_day,
        "selected_emotions": selected_emotions,
    }


# ═══════════════════════════════════════════════════════════
# OVULATION ESTIMATE  (NEW)
# ═══════════════════════════════════════════════════════════

def estimate_ovulation_date(predicted_next_start):
    """
    Ovulation typically occurs ~14 days BEFORE next period.
    Equation: OvulationDate = PredictedNextStart - 14 days
    """
    if predicted_next_start is None:
        return None
    return predicted_next_start - timedelta(days=14)


# ═══════════════════════════════════════════════════════════
# PMS WINDOW CHECK  (NEW)
# ═══════════════════════════════════════════════════════════

def get_pms_window(predicted_next_start):
    """
    PMS typically occurs 7 days before next period.
    Returns: (pms_start_date, is_currently_in_pms)
    """
    if predicted_next_start is None:
        return None, False
    pms_start = predicted_next_start - timedelta(days=7)
    today = date.today()
    in_pms = pms_start <= today <= predicted_next_start
    return pms_start, in_pms


# ═══════════════════════════════════════════════════════════
# EWMA SERIES  (NEW — for frontend chart)
# ═══════════════════════════════════════════════════════════

def get_ewma_series(cycles, alpha=0.4):
    """
    Returns EWMA smoothed series of cycle lengths for charting.
    Used by the frontend to show the smoothed trend line.
    """
    from apps.ml_engine.ewma import ewma_series
    lengths = get_cycle_lengths(cycles)
    if not lengths:
        return []
    return ewma_series(lengths, alpha=alpha)


# ═══════════════════════════════════════════════════════════
# MAIN PREDICTION — ENSEMBLE (UPGRADED from mean-only)
# ═══════════════════════════════════════════════════════════

def predict_next_start_date(cycles):
    """
    Equation (4.9): Dnext = Dlast + Cfinal
    UPGRADED: Cfinal now comes from ENSEMBLE (Ridge+RF+SVR+EWMA)
    Falls back to mean if < 3 cycles.
    """
    if not cycles:
        return None

    # Fallback for < 3 cycles: use simple mean
    if len(cycles) < 3:
        mean = mean_cycle_length(cycles)
        if mean is None:
            return None
        return cycles[-1].start_date + timedelta(days=int(mean))

    # Full ensemble prediction
    try:
        from apps.ml_engine.regression import ensemble_predict, prepare_cycle_data
        cycle_lengths = prepare_cycle_data(cycles)
        final_length, _ = ensemble_predict(cycle_lengths)
        if final_length is not None:
            return cycles[-1].start_date + timedelta(days=int(round(final_length)))
    except Exception as e:
        logger.warning(f"Ensemble prediction failed, falling back to mean: {e}")

    # Final fallback
    mean = mean_cycle_length(cycles)
    if mean is None:
        return None
    return cycles[-1].start_date + timedelta(days=int(mean))


# ═══════════════════════════════════════════════════════════
# FULL PREDICTION PIPELINE — saves to DB  (NEW)
# ═══════════════════════════════════════════════════════════

def run_full_prediction(user_profile, cycles):
    """
    Full prediction pipeline:
      1. Run ensemble prediction
      2. Compute confidence interval
      3. Save Prediction to DB
      4. Save ModelMetrics to DB
      5. Auto-create Reminder (7 days before predicted date)
      6. Auto-save Suggestion
      7. Return full prediction dict for API response

    This is what the prediction view should call — not predict_next_start_date directly.
    """
    from apps.cycles.models import Prediction, ModelMetrics, Reminder, Suggestion
    from apps.ml_engine.regression import ensemble_predict, prepare_cycle_data
    from apps.ml_engine.evaluation import evaluate_all_models

    if len(cycles) < 2:
        return {"error": "Need at least 2 cycle records for prediction."}

    # ── Step 1: Prepare data ──────────────────────────────
    cycle_lengths = prepare_cycle_data(cycles)
    std_dev = float(np.std(cycle_lengths)) if len(cycle_lengths) >= 2 else 2.0

    # ── Step 2: Ensemble predict ──────────────────────────
    final_length = None
    model_results = {}

    if len(cycles) >= 3:
        try:
            final_length, model_results = ensemble_predict(cycle_lengths)
        except Exception as e:
            logger.error(f"Ensemble failed: {e}")

    # Fallback to mean
    if final_length is None:
        mean = mean_cycle_length(cycles)
        final_length = mean if mean else 28.0

    final_length = round(float(final_length), 2)

    # ── Step 3: Dates ─────────────────────────────────────
    last_start = cycles[-1].start_date
    predicted_next_start = last_start + timedelta(days=int(round(final_length)))
    ovulation_date = estimate_ovulation_date(predicted_next_start)
    pms_start, in_pms = get_pms_window(predicted_next_start)

    # ── Step 4: Confidence interval ───────────────────────
    # Use ensemble spread if available, else raw std_dev
    ensemble_info = model_results.get("_ensemble", {})
    spread = ensemble_info.get("spread", std_dev)
    lower_ci, upper_ci = confidence_interval(final_length, spread)
    confidence_label = ensemble_info.get("confidence", "medium")

    # Add data-size caveat for small data
    if len(cycles) < 6:
        confidence_label += " (limited data — log more cycles for better accuracy)"

    # ── Step 5: Evaluate models ───────────────────────────
    mae, rmse = None, None
    model_comparison = {}

    if model_results:
        try:
            model_comparison = evaluate_all_models(model_results, cycle_lengths)
            # Use ensemble MAE/RMSE for Prediction record
            ensemble_eval = model_comparison.get("ridge") or model_comparison.get("ewma")
            if ensemble_eval:
                mae = ensemble_eval.get("mae")
                rmse = ensemble_eval.get("rmse")
        except Exception as e:
            logger.warning(f"Model evaluation failed: {e}")

    # ── Step 6: Save Prediction to DB ─────────────────────
    prediction = Prediction.objects.create(
        user=user_profile,
        predicted_cycle_length=final_length,
        predicted_next_start_date=predicted_next_start,
        lower_confidence_bound=lower_ci,
        upper_confidence_bound=upper_ci,
        mae=mae,
        rmse=rmse,
    )

    # ── Step 7: Save ModelMetrics ─────────────────────────
    ModelMetrics.objects.create(
        prediction=prediction,
        mae=mae or 0.0,
        rmse=rmse or 0.0,
        training_data_size=len(cycle_lengths),
    )

    # ── Step 8: Auto-create Reminder (7 days before) ──────
    reminder_date = predicted_next_start - timedelta(days=7)
    if reminder_date >= date.today():
        Reminder.objects.update_or_create(
            user=user_profile,
            prediction=prediction,
            defaults={
                "reminder_text": (
                    f"Your next period is predicted around {predicted_next_start}. "
                    f"PMS symptoms may begin around {pms_start}."
                ),
                "reminder_date": reminder_date,
                "status": "pending",
            }
        )

    # ── Step 9: Auto-save Suggestion ──────────────────────
    phase, cycle_day = get_current_cycle_phase(cycles)
    suggestion_text = _get_phase_suggestion(phase, in_pms)
    if suggestion_text:
        Suggestion.objects.create(
            user=user_profile,
            suggestion_text=suggestion_text,
            suggestion_type="cycle",
        )

    # ── Step 10: Build individual model predictions dict ──
    individual_preds = {}
    for model_name, info in model_results.items():
        if model_name.startswith("_"):
            continue
        individual_preds[model_name] = {
            "prediction": info.get("prediction"),
            "weight": info.get("weight"),
            "mae": model_comparison.get(model_name, {}).get("mae"),
            "rmse": model_comparison.get(model_name, {}).get("rmse"),
        }

    return {
        "prediction_id": prediction.id,
        "predicted_cycle_length": final_length,
        "predicted_next_start_date": str(predicted_next_start),
        "ovulation_estimate": str(ovulation_date) if ovulation_date else None,
        "pms_window_start": str(pms_start) if pms_start else None,
        "currently_in_pms": in_pms,
        "lower_confidence_bound": lower_ci,
        "upper_confidence_bound": upper_ci,
        "confidence": confidence_label,
        "mae": mae,
        "rmse": rmse,
        "current_phase": phase,
        "current_cycle_day": cycle_day,
        "models_used": ensemble_info.get("models_used", 1),
        "individual_models": individual_preds,
        "model_comparison": model_comparison,
        "cycles_logged": len(cycles),
    }


def _get_phase_suggestion(phase, in_pms):
    """Generate a phase-appropriate suggestion string."""
    if in_pms:
        return "You're in the PMS window. Stay hydrated, rest well, and be gentle with yourself."
    suggestions = {
        "menstrual":  "It's your period phase. Rest is important — prioritize sleep and iron-rich foods.",
        "follicular": "You're in the follicular phase — great time for exercise and starting new things!",
        "ovulation":  "You're near ovulation — energy and mood are typically highest now. Enjoy it!",
        "luteal":     "You're in the luteal phase. Good time for planning and organizing.",
    }
    return suggestions.get(phase, "")


# ═══════════════════════════════════════════════════════════
# BASELINE COMPARISON  (NEW — for model comparison endpoint)
# ═══════════════════════════════════════════════════════════

def run_model_comparison(cycles):
    """
    Run full baseline comparison (Naive / Ridge / RF / SVR / EWMA / Ensemble).
    Returns comparison table dict for the API response.
    """
    from apps.ml_engine.baseline_comparison import run_comparison
    from apps.ml_engine.regression import prepare_cycle_data

    if len(cycles) < 3:
        return {"error": "Need at least 3 cycles to run model comparison."}

    cycle_lengths = prepare_cycle_data(cycles)
    results = run_comparison(cycle_lengths, label=f"User Data ({len(cycles)} cycles)")
    return results

"""
ACID-safe wrappers for Flowcare's critical write operations.


Why @transaction.atomic?
  ATOMIC_REQUESTS=True covers the whole request, but these wrappers make the
  intent explicit and also protect calls made from management commands,
  background tasks, or tests that run outside an HTTP request.
"""




# ─────────────────────────────────────────────────────────────────────────────
# 1. Save daily log + emotional state together (all-or-nothing)
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def save_log_and_emotion(profile, log_date, log_data, emotion_result, cycle_day):
    """
    Saves DailyLog and EmotionalState in one atomic transaction.

    If the EmotionalState save fails (e.g. DB constraint), the DailyLog
    is also rolled back — the DB never has a log without its emotion record.

    Usage in views.py:
        from .services import save_log_and_emotion
        save_log_and_emotion(profile, log_date, log_data, result, cycle_day)    """
    from .models import DailyLog, EmotionalState

    symptoms = log_data.get("symptoms", [])
    if isinstance(symptoms, dict):
        symptoms = [k for k, v in symptoms.items() if v]

    log, created = DailyLog.objects.update_or_create(
        user=profile,
        log_date=log_date,
        defaults={
            "mood":      log_data.get("mood", "neutral"),
            "energy":    int(log_data.get("energy", 5)),
            "intensity": int(log_data.get("intensity", 0)),
            "symptoms":  symptoms,
            "notes":     log_data.get("notes", ""),
        }
    )

    EmotionalState.objects.update_or_create(
        user=profile,
        log_date=log_date,
        defaults={
            "cycle_day":        cycle_day,
            "selected_emotions": [log_data.get("mood", "neutral")],
            "predicted_state":  emotion_result["state"],
            "subtype":          emotion_result.get("subtype", ""),
            "confidence_level": emotion_result.get("confidence", "low"),
            "suggestion":       emotion_result.get("suggestion", ""),
            "note":             log_data.get("notes", ""),
        }
    )

    return log, created


# ─────────────────────────────────────────────────────────────────────────────
# 2. Save prediction + metrics + reminders together (all-or-nothing)
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def save_prediction_with_reminders(profile, prediction_data):
    """
    Saves Prediction, ModelMetrics, and 3 Reminders atomically.

    If reminder creation fails, the Prediction is rolled back too.
    You never get a Prediction with no reminders, or reminders pointing
    to a non-existent Prediction.

    prediction_data keys:
        predicted_cycle_length, predicted_next_start_date,
        lower_confidence_bound, upper_confidence_bound,
        mae, rmse, training_data_size
    """

    from .models import Prediction, ModelMetrics, Reminder

    # Delete old pending reminders so they don't pile up
    old_predictions = Prediction.objects.filter(user=profile).order_by("-created_at")
    if old_predictions.exists():
        Reminder.objects.filter(
            user=profile,
            prediction__in=old_predictions,
            status="pending"
        ).delete()

    # Save prediction
    prediction = Prediction.objects.create(
        user=profile,
        predicted_cycle_length=prediction_data["predicted_cycle_length"],
        predicted_next_start_date=prediction_data["predicted_next_start_date"],
        lower_confidence_bound=prediction_data["lower_confidence_bound"],
        upper_confidence_bound=prediction_data["upper_confidence_bound"],
        mae=prediction_data.get("mae"),
        rmse=prediction_data.get("rmse"),
    )

    # Save model metrics
    if prediction_data.get("mae") and prediction_data.get("rmse"):
        ModelMetrics.objects.create(
            prediction=prediction,
            mae=prediction_data["mae"],
            rmse=prediction_data["rmse"],
            training_data_size=prediction_data.get("training_data_size", 0),
        )

    # Save 3 reminders (R1, R2, R3 per Section 4.9)
    next_date = prediction_data["predicted_next_start_date"]
    reminders = [
        (next_date - timedelta(days=2), "Your period is expected in 2 days. Take care."),
        (next_date - timedelta(days=1), "Your period is expected tomorrow. Prepare accordingly."),
        (next_date,                     "Your period is expected today. Stay comfortable."),
    ]
    for r_date, r_text in reminders:
        Reminder.objects.create(
            user=profile,
            prediction=prediction,
            reminder_date=r_date,
            reminder_text=r_text,
        )

    return prediction


# ─────────────────────────────────────────────────────────────────────────────
# 3. Delete cycle + cascade safely
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def delete_cycle_safe(profile, start_date):
    """
    Deletes a cycle record by start_date.
+   Returns the count of deleted records.
    """
    from .models import CycleRecord
    deleted, _ = CycleRecord.objects.filter(user=profile, start_date=start_date).delete()
    return deleted