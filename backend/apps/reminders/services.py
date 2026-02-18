from datetime import date, timedelta
from apps.cycles.services import predict_next_start_date


def check_period_reminder(cycles):
    """
    Reminder Generation — Section 4.9.
    R1 = Dnext - 2  → "in 2 days"   (Equation 4.11)
    R2 = Dnext - 1  → "tomorrow"    (Equation 4.12)
    R3 = Dnext      → "today"        (Equation 4.13)
    """
    if not cycles:
        return None

    predicted_start = predict_next_start_date(cycles)
    if not predicted_start:
        return None

    today = date.today()
    days_left = (predicted_start - today).days

    if days_left == 2:
        return "Your period is expected in 2 days. Take care of yourself."
    if days_left == 1:
        return "Your period is expected tomorrow. Prepare accordingly."
    if days_left == 0:
        return "Your period is expected today. Stay comfortable and rest when needed."

    return None


def get_all_reminders(cycles):
    """
    Returns all upcoming reminder messages and their dates.
    Useful for the reminder dashboard / notification system.
    """
    if not cycles:
        return []

    predicted_start = predict_next_start_date(cycles)
    if not predicted_start:
        return []

    return [
        {
            "date": str(predicted_start - timedelta(days=2)),
            "message": "Your period is expected in 2 days. Take care.",
            "type": "2-day-before",
        },
        {
            "date": str(predicted_start - timedelta(days=1)),
            "message": "Your period is expected tomorrow. Prepare accordingly.",
            "type": "1-day-before",
        },
        {
            "date": str(predicted_start),
            "message": "Your period is expected today. Stay comfortable.",
            "type": "same-day",
        },
    ]