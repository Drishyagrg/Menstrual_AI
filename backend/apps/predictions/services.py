from datetime import date 
from apps.cycles.services import (
    predict_next_start_date,
    cycle_variability,
)

def infer_daily_state(cycles):
    if not cycles:
        return []
    
    today = date.today()
    last_cycle = cycles[-1]
    predicted_start = predict_next_start_date(cycles)

    suggestions = []

    #period window(+- 1 day)
    if predicted_start and abs((predicted_start - today).days) <=1:
        suggestions.append("Your period may start around today.")
        suggestions.append("You may feel tired, low, or experience cramps.")

    #Symptom-based rules (last recorded cycle)
    symptoms = last_cycle.symptoms or {}

    if symptoms.get("mood") in ["low", "sad","irritable"]:
        suggestions.append("You might feel emotionally low today.")
        suggestions.append("Try resting, talking to someone, or engaging in light activities you enjoy.")

    if symptoms.get("headaches"):
        suggestions.append("You may experience headaches today.")
        suggestions.append("Stay hydrated and consider over-the-counter pain relief if needed.")

    variability = cycle_variability(cycles)
    if variability and variability > 5:
        suggestions.append("Your cycle shows irregular patterns. Regular tracking may help.")

    return suggestions
