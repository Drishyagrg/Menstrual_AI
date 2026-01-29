from datetime import date, timedelta
from apps.cycles.services import predict_next_start_date

def check_period_reminder(cycles):
    """
    Returns reminder message if period is expected soon 
    """

    if not cycles:
        return None
    
    predicted_start = predict_next_start_date(cycles)
    if not predicted_start:
        return None
    
    today = date.today()
    days_left = (predicted_start - today).days

    if days_left ==2:
        return "Your period is expected in 2 days. Take care."
    if days_left ==1:
        return "Your period is expected tomorrow. Prepare accordingly."
    if days_left ==0:
        return "Your period is expected today. Stay comfortable."

    return None