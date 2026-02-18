from datetime import date
from apps.cycles.models import DailyLog, Suggestion
from apps.reminders.services import check_period_reminder
from apps.cycles.services import (
    predict_next_start_date,
    cycle_variability,
    variability_type,
    mean_cycle_length,
)


def infer_daily_suggestions(user, cycles):
    """
    Combined Suggestion Engine — Section 4.9 + 4.10.
    Rule-based inference using:
    - Period reminder status
    - Predicted period window (±1 day)
    - Mood from latest DailyLog
    - Symptoms from latest DailyLog
    - Cycle variability classification
    """
    if not cycles:
        return ["No cycle data available. Please log your cycles to get personalized suggestions."]

    suggestions = []
    today = date.today()

    # --- Rule 1: Period Reminder ---
    reminder = check_period_reminder(cycles)
    if reminder:
        suggestions.append(reminder)

    # --- Rule 2: Period Window ±1 day ---
    predicted_start = predict_next_start_date(cycles)
    if predicted_start and abs((predicted_start - today).days) <= 1:
        suggestions.append("Your period may start around today.")
        suggestions.append("You may feel tired or experience cramps. Rest and stay hydrated.")

    # --- Rule 3: Mood + Symptom Based (from DailyLog) ---
    latest_log = DailyLog.objects.filter(user=user).order_by("-log_date").first()
    if latest_log:
        mood = latest_log.mood
        symptoms = latest_log.symptoms or {}
        energy = latest_log.energy or 5

        # Mood rules
        if mood in ["low", "sad", "irritable"]:
            suggestions.append("You may feel emotionally sensitive today.")
            suggestions.append("Consider light activities, rest, or talking to someone you trust.")
        elif mood == "happy":
            suggestions.append("You seem to be in a positive mood today. Keep up your routine!")
        elif mood == "neutral":
            suggestions.append("Maintain a balanced routine and stay hydrated.")

        # Symptom rules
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

    # --- Rule 4: Cycle Variability Insight ---
    var_value = cycle_variability(cycles)
    var_type = variability_type(var_value)
    if var_value and var_value > 5:
        suggestions.append(
            f"Your cycle shows irregular patterns (variability: {var_value} days). "
            "Consistent tracking may improve prediction accuracy."
        )
    elif var_value and var_value <= 2:
        suggestions.append("Your cycle is very regular. Keep tracking to maintain this insight.")

    # --- Fallback ---
    if not suggestions:
        suggestions.append("Everything looks stable today. Keep tracking your health consistently.")

    # Optionally persist suggestions
    for s in suggestions:
        Suggestion.objects.create(
            user=user,
            suggestion_text=s,
            suggestion_type="lifestyle",
        )

    return suggestions