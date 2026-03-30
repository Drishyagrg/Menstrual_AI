"""Suggestion inference for daily wellness insights."""

import logging
from datetime import date

logger = logging.getLogger(__name__)


def infer_daily_suggestions(user_profile, cycles):
    """
    Combined Suggestion Engine — Section 4.9 + 4.10.
    Rule-based inference using:
      - Period reminder status (ensemble-based)
      - Predicted period window (±1 day)
      - PMS window detection
      - Ovulation window
      - Mood from latest DailyLog
      - Symptoms from latest DailyLog
      - Cycle variability classification
      - Current cycle phase

    """
    from apps.cycles.models import DailyLog, Suggestion
    from apps.cycles.services import (
        predict_next_start_date,
        cycle_variability,
        variability_type,
        get_current_cycle_phase,
        get_pms_window,
        estimate_ovulation_date,
    )
    from apps.reminders.services import check_period_reminder

    if not cycles:
        return ["No cycle data available. Please log your cycles to get personalized suggestions."]

    suggestions = []
    today = date.today()

    reminder = check_period_reminder(cycles)
    if reminder:
        suggestions.append(reminder)

    predicted_start = predict_next_start_date(cycles)
    if predicted_start and abs((predicted_start - today).days) <= 1:
        suggestions.append("Your period may start around today.")
        suggestions.append("You may feel tired or experience cramps. Rest and stay hydrated.")

    pms_start, in_pms = get_pms_window(predicted_start)
    if in_pms and not reminder:  # avoid duplicate with reminder
        days_until = (predicted_start - today).days if predicted_start else 0
        suggestions.append(
            f"You're in the PMS window ({days_until} days until your period). "
            "Watch out for mood changes, bloating, or fatigue."
        )

    ovulation_date = estimate_ovulation_date(predicted_start)
    if ovulation_date and abs((ovulation_date - today).days) <= 1:
        suggestions.append(
            "You may be near your ovulation window. "
            "Energy and mood are often highest around this time."
        )

    latest_log = DailyLog.objects.filter(
        user=user_profile
    ).order_by("-log_date").first()

    if latest_log:
        mood = latest_log.mood
        symptoms = latest_log.symptoms or {}
        energy = latest_log.energy or 5

        if mood in ["low", "sad", "irritable"]:
            suggestions.append("You may feel emotionally sensitive today.")
            suggestions.append("Consider light activities, rest, or talking to someone you trust.")
        elif mood == "happy":
            suggestions.append("You seem to be in a positive mood today. Keep up your routine!")
        elif mood == "neutral":
            suggestions.append("Maintain a balanced routine and stay hydrated.")

        if symptoms.get("headache"):
            suggestions.append("You may experience headaches. Stay hydrated and rest if needed.")
        if symptoms.get("cramps"):
            suggestions.append("Mild cramps may occur. A warm compress can help ease discomfort.")
        if symptoms.get("fatigue") or energy < 4:
            suggestions.append("You might feel low on energy. Prioritize sleep and balanced nutrition.")
        if symptoms.get("bloating"):
            suggestions.append("Bloating is common around your period. Reduce salt intake and stay active.")
        if symptoms.get("acne"):
            suggestions.append("Hormonal acne can flare around your cycle. Gentle skincare routines help.")

    phase, cycle_day = get_current_cycle_phase(cycles)
    phase_tips = {
        "follicular": "You're in the follicular phase — great time for new projects and exercise!",
        "ovulation":  "Peak energy phase — ideal for social activities and productivity.",
        "luteal":     "Luteal phase — good time for planning, organizing, and winding down.",
        "menstrual":  "Take it easy. Your body is working hard — rest is not laziness.",
    }
    if phase and phase in phase_tips:
        suggestions.append(phase_tips[phase])

    if len(cycles) >= 3:
        var_value = cycle_variability(cycles)
        if var_value and var_value > 5:
            suggestions.append(
                f"Your cycle shows irregular patterns (variability: {var_value} days). "
                "Consistent tracking may improve prediction accuracy."
            )
        elif var_value and var_value <= 2:
            suggestions.append(
                "Your cycle is very regular. Keep tracking to maintain this insight."
            )

    if not suggestions:
        suggestions.append(
            "Everything looks stable today. Keep tracking your health consistently."
        )

    _save_suggestions_for_today(user_profile, suggestions)

    return suggestions


def _save_suggestions_for_today(user_profile, suggestions):
    """
    Save today's suggestions to DB.
    Uses get_or_create keyed on (user, suggestion_text, generated_date)
    to prevent duplicate rows accumulating on repeated calls.
    """
    from apps.cycles.models import Suggestion

    today = date.today()
    for text in suggestions:
        Suggestion.objects.get_or_create(
            user=user_profile,
            suggestion_text=text,
            generated_date=today,
            defaults={"suggestion_type": "lifestyle"},
        )