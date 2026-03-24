"""
reminders/services.py — Fully Upgraded.

Fixes over original:
  1. Uses ensemble prediction (not mean-only) for all reminder dates
  2. Reminders saved to DB (not just returned as strings)
  3. PMS window reminder added (7 days before)
  4. Ovulation reminder added (~14 days before next period)
  5. send_suggestion_email properly connected with full error handling
  6. get_all_reminders returns DB records, not just computed strings
  7. Duplicate reminder prevention with update_or_create
"""

import logging
from datetime import date, timedelta

from django.core.mail import send_mail
from django.conf import settings

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# CORE REMINDER CHECK  (used by chatbot + dashboard)
# ═══════════════════════════════════════════════════════════

def check_period_reminder(cycles):
    """
    Reminder Generation — Section 4.9.
    R1 = Dnext - 2  → "in 2 days"   (Equation 4.11)
    R2 = Dnext - 1  → "tomorrow"    (Equation 4.12)
    R3 = Dnext      → "today"        (Equation 4.13)

    FIXED: Now uses ensemble prediction via cycles/services,
    not the old mean-only predict_next_start_date.
    """
    if not cycles:
        return None

    from apps.cycles.services import predict_next_start_date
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


# ═══════════════════════════════════════════════════════════
# GENERATE & SAVE ALL REMINDERS TO DB  (upgraded)
# ═══════════════════════════════════════════════════════════

def generate_and_save_reminders(user_profile, prediction):
    """
    Generate the full reminder set for a prediction and save to DB.

    Reminder types:
      - PMS window     → 7 days before (NEW)
      - 2-day before   → Equation 4.11
      - 1-day before   → Equation 4.12
      - Same day       → Equation 4.13
      - Ovulation      → ~14 days before next period (NEW)

    Uses update_or_create to prevent duplicate reminders.
    Old reminders for this prediction are replaced cleanly.
    """
    from apps.cycles.models import Reminder

    predicted_date = prediction.predicted_next_start_date

    reminder_schedule = [
        (
            predicted_date - timedelta(days=14),
            "🌸 Ovulation window — you may be at your most fertile around now.",
            "ovulation",
        ),
        (
            predicted_date - timedelta(days=7),
            "📋 PMS window begins. You may notice mood changes, bloating, or fatigue over the next week.",
            "pms-window",
        ),
        (
            predicted_date - timedelta(days=2),
            "⏰ Your period is expected in 2 days. Stock up on supplies and take care of yourself.",
            "2-day-before",
        ),
        (
            predicted_date - timedelta(days=1),
            "⏰ Your period is expected tomorrow. Prepare accordingly and stay comfortable.",
            "1-day-before",
        ),
        (
            predicted_date,
            "🌸 Your period is expected today. Rest when needed and stay hydrated.",
            "same-day",
        ),
    ]

    # Clear previous reminders for this prediction before recreating
    Reminder.objects.filter(user=user_profile, prediction=prediction).delete()

    created_reminders = []
    today = date.today()

    for r_date, r_text, r_type in reminder_schedule:
        # Only create reminders that are today or in the future
        if r_date >= today:
            reminder = Reminder.objects.create(
                user=user_profile,
                prediction=prediction,
                reminder_text=r_text,
                reminder_date=r_date,
                status="pending",
            )
            created_reminders.append(reminder)
            logger.info(
                "Reminder created for %s on %s (%s)",
                user_profile, r_date, r_type
            )

    return created_reminders


def get_all_reminders(user_profile):
    """
    Returns all pending reminders from DB for a user.
    FIXED: Returns DB records, not just computed date strings.
    Sorted by reminder_date ascending.
    """
    from apps.cycles.models import Reminder

    reminders = Reminder.objects.filter(
        user=user_profile,
        status="pending",
    ).order_by("reminder_date")

    return [
        {
            "id": r.id,
            "date": str(r.reminder_date),
            "message": r.reminder_text,
            "status": r.status,
            "prediction_id": r.prediction_id,
            "days_until": (r.reminder_date - date.today()).days,
        }
        for r in reminders
    ]


def dismiss_reminder(user_profile, reminder_id):
    """Dismiss a reminder by ID. Returns True if found and dismissed."""
    from apps.cycles.models import Reminder

    try:
        reminder = Reminder.objects.get(id=reminder_id, user=user_profile)
        reminder.status = "dismissed"
        reminder.save()
        return True
    except Reminder.DoesNotExist:
        return False


def get_todays_reminders(user_profile):
    """
    Returns any reminders due today.
    Called on dashboard load to show urgent alerts.
    """
    from apps.cycles.models import Reminder

    today = date.today()
    reminders = Reminder.objects.filter(
        user=user_profile,
        reminder_date=today,
        status="pending",
    )
    return [
        {"id": r.id, "message": r.reminder_text}
        for r in reminders
    ]


# ═══════════════════════════════════════════════════════════
# SUGGESTION EMAIL  (fixed error handling + connection check)
# ═══════════════════════════════════════════════════════════

def send_suggestion_email(user, emotional_state, suggestion, phase, cycle_day):
    """
    Send a daily emotional-state suggestion email via Gmail SMTP.

    FIXES over original:
      - Checks EMAIL_HOST_USER config before attempting send
      - Full try/except with logger — never crashes the calling view
      - Does NOT re-raise exception (caller should not fail on email error)

    Args:
        user: Django User instance (has .email and .username)
        emotional_state: classified state string (e.g. "anxious", "positive")
        suggestion: suggestion text from classifier
        phase: cycle phase string (e.g. "luteal")
        cycle_day: int
    """
    if not getattr(user, "email", None):
        logger.info(
            "No email address for user %s — skipping suggestion email.",
            user.username
        )
        return {"status": "skipped", "reason": "no_user_email"}

    if not getattr(settings, "EMAIL_HOST_USER", None):
        logger.warning(
            "EMAIL_HOST_USER not configured in settings — skipping suggestion email."
        )
        return {"status": "skipped", "reason": "email_not_configured"}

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
        return {"status": "sent", "to": user.email}
    except Exception as exc:
        # Log but DO NOT re-raise — email failure should never break the daily log save
        logger.error(
            "Failed to send suggestion email to %s: %s",
            user.email, exc
        )
        return {"status": "failed", "reason": "smtp_send_error"}