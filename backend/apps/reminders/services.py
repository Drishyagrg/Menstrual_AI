from datetime import date, timedelta
import logging

from django.core.mail import send_mail
from django.conf import settings

from apps.cycles.services import predict_next_start_date

logger = logging.getLogger(__name__)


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


def send_suggestion_email(user, emotional_state, suggestion, phase, cycle_day):
    """
    Send a daily emotional-state suggestion email via Gmail SMTP.

    Args:
        user: Django User instance (has .email)
        emotional_state: classified state string (e.g. "anxious", "positive")
        suggestion: suggestion text from classifier
        phase: cycle phase string (e.g. "luteal")
        cycle_day: int
    """
    if not user.email:
        logger.info("No email address for user %s — skipping suggestion email.", user.username)
        return

    if not settings.EMAIL_HOST_USER:
        logger.warning("EMAIL_HOST_USER not configured — skipping suggestion email.")
        return

    subject = f"🌸 Your Daily Wellness Suggestion — {emotional_state.title()}"

    body = (
        f"Hi {user.first_name or user.username},\n\n"
        f"Based on your daily check-in today, here's your personalized suggestion:\n\n"
        f"  Emotional State:  {emotional_state}\n"
        f"  Cycle Phase:      {phase} (day {cycle_day})\n\n"
        f"  💡 Suggestion:\n"
        f"  {suggestion}\n\n"
        f"Remember, this is not medical advice. "
        f"If symptoms are severe or worsening, consider professional support.\n\n"
        f"Take care of yourself! 🌷\n"
        f"— Period Tracker App"
    )

    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        logger.info("Suggestion email sent to %s", user.email)
    except Exception as exc:
        logger.error("Failed to send suggestion email to %s: %s", user.email, exc)
        raise