"""Reminder API views."""

import json
import logging
from django.http import JsonResponse

from core.decorators import api_login_required
from apps.cycles.models import CycleRecord

from .services import (
    check_period_reminder,
    get_all_reminders,
    get_todays_reminders,
    dismiss_reminder,
)

logger = logging.getLogger(__name__)


@api_login_required
def reminder_status(request):
    """
    GET /reminders/status/
    Returns today's active period reminder message (if any).
    Used by chatbot and dashboard alert banner.
    """
    cycles = list(
        CycleRecord.objects.filter(
            user=request.user.userprofile
        ).order_by("start_date")
    )

    reminder = check_period_reminder(cycles)

    return JsonResponse({
        "reminder": reminder,
        "has_reminder": reminder is not None,
    })


@api_login_required
def all_reminders(request):
    """
    GET /reminders/all/
    Returns all pending reminders from DB for this user.
    """
    reminders = get_all_reminders(request.user.userprofile)
    return JsonResponse({
        "reminders": reminders,
        "count": len(reminders),
    })


@api_login_required
def todays_reminders(request):
    """
    GET /reminders/today/
    Returns reminders due exactly today.
    """
    reminders = get_todays_reminders(request.user.userprofile)
    return JsonResponse({
        "reminders": reminders,
        "has_urgent": len(reminders) > 0,
    })


@api_login_required
def dismiss(request):
    """
    POST /reminders/dismiss/
    Body: { "id": <reminder_id> }
    Marks a reminder as dismissed.
    """
    if request.method != "POST":
        return JsonResponse({"error": "POST required."}, status=405)

    data = json.loads(request.body)
    reminder_id = data.get("id")

    if not reminder_id:
        return JsonResponse({"error": "reminder id is required."}, status=400)

    success = dismiss_reminder(request.user.userprofile, reminder_id)

    if success:
        return JsonResponse({"status": "dismissed", "id": reminder_id})
    return JsonResponse({"error": "Reminder not found."}, status=404)

