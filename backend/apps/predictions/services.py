from datetime import date
from apps.cycles.models import DailyLog
from apps.reminders.services import check_period_reminder
from apps.cycles.services import (
    predict_next_start_date,
    cycle_variability,
)


# def infer_daily_state(cycles):
#     if not cycles:
#         return []
    
#     today = date.today()
#     last_cycle = cycles[-1]
#     predicted_start = predict_next_start_date(cycles)

#     suggestions = []

#     #period window(+- 1 day)
#     if predicted_start and abs((predicted_start - today).days) <=1:
#         suggestions.append("Your period may start around today.")
#         suggestions.append("You may feel tired, low, or experience cramps.")

#     #Symptom-based rules (last recorded cycle)
#     symptoms = last_cycle.symptoms or {}

#     if symptoms.get("mood") in ["low", "sad","irritable"]:
#         suggestions.append("You might feel emotionally low today.")
#         suggestions.append("Try resting, talking to someone, or engaging in light activities you enjoy.")

#     if symptoms.get("headaches"):
#         suggestions.append("You may experience headaches today.")
#         suggestions.append("Stay hydrated and consider over-the-counter pain relief if needed.")

#     variability = cycle_variability(cycles)
#     if variability and variability > 5:
#         suggestions.append("Your cycle shows irregular patterns. Regular tracking may help.")

#     return suggestions


def infer_daily_suggestions(user, cycles):
    """
    Combined intelligent suggestion engine.
    Used by chatbot or daily suggestion API.
    """

    if not cycles:
        return ["No cycle data available. Please log your cycles."]

    suggestions = []
    today = date.today()

    # 1. Period Reminder
    reminder = check_period_reminder(cycles)
    if reminder:
        suggestions.append(reminder)

    predicted_start = predict_next_start_date(cycles)

    # Period window ±1 day
    if predicted_start and abs((predicted_start - today).days) <= 1:
        suggestions.append("Your period may start around today.")
        suggestions.append("You may feel tired, low, or experience cramps.")

    # Daily Log Based Suggestions
    latest_log = DailyLog.objects.filter(user=user).order_by("-log_date").first()

    if latest_log:
        mood = latest_log.mood
        symptoms = latest_log.symptoms or {}

        # Mood-based logic
        if mood in ["low", "sad", "irritable"]:
            suggestions.append("You may feel emotionally sensitive today.")
            suggestions.append("Consider light activities, rest, or talking to someone you trust.")

        elif mood == "happy":
            suggestions.append("You seem to be in a positive mood today. Keep up your routine!")

        elif mood == "neutral":
            suggestions.append("Maintain a balanced routine and stay hydrated.")

        # Symptom-based logic
        if symptoms.get("headache"):
            suggestions.append("You may experience headaches. Stay hydrated and rest if needed.")

        if symptoms.get("cramps"):
            suggestions.append("Mild cramps may occur. Warm compress can help.")

        if symptoms.get("fatigue"):
            suggestions.append("You might feel low on energy. Prioritize sleep and nutrition.")

  
    #  Cycle Variability Insight
    
    variability = cycle_variability(cycles)

    if variability and variability > 5:
        suggestions.append(
            "Your cycle shows irregular patterns. Consistent tracking may improve prediction accuracy."
        )

    # Final fallback
    if not suggestions:
        suggestions.append("Everything looks stable today. Keep tracking your health.")

    return suggestions
