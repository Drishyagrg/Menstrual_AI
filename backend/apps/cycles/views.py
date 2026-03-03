import json
from datetime import timedelta
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from core.decorators import api_login_required
from .models import CycleRecord


@api_login_required
def user_cycles(request):
    cycles = CycleRecord.objects.filter(
        user=request.user.userprofile
    ).order_by("start_date")

    data = []
    for c in cycles:
        data.append({
            "id": c.id,
            "start_date": str(c.start_date),
            "end_date": str(c.end_date),
            "flow_intensity": c.flow_intensity,
            "symptoms": c.symptoms,
        })

    return JsonResponse({"cycles": data})


@api_login_required
@csrf_exempt
def create_cycle(request):
    """POST: Create a new CycleRecord for the logged-in user."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    start_date = data.get("start_date")
    if not start_date:
        return JsonResponse({"error": "start_date is required."}, status=400)

    from datetime import date as dt_date
    # Parse start_date
    start = dt_date.fromisoformat(start_date)

    # end_date defaults to start + period_length (or 5 days)
    period_length = int(data.get("period_length", 5))
    end_date_str = data.get("end_date")
    end = dt_date.fromisoformat(end_date_str) if end_date_str else start + timedelta(days=period_length - 1)

    flow_intensity = data.get("flow_intensity", "medium")
    symptoms = data.get("symptoms", {})

    profile = request.user.userprofile

    # Avoid duplicates (same user + same start date)
    cycle, created = CycleRecord.objects.update_or_create(
        user=profile,
        start_date=start,
        defaults={
            "end_date": end,
            "flow_intensity": flow_intensity,
            "symptoms": symptoms,
        }
    )

    return JsonResponse({
        "status": "created" if created else "updated",
        "cycle": {
            "id": cycle.id,
            "start_date": str(cycle.start_date),
            "end_date": str(cycle.end_date),
            "flow_intensity": cycle.flow_intensity,
            "symptoms": cycle.symptoms,
        }
    })


@api_login_required
@csrf_exempt
def delete_cycle(request):
    """POST: Delete a CycleRecord by start_date."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    start_date = data.get("start_date")
    if not start_date:
        return JsonResponse({"error": "start_date is required."}, status=400)

    profile = request.user.userprofile
    deleted, _ = CycleRecord.objects.filter(user=profile, start_date=start_date).delete()

    return JsonResponse({"status": "deleted", "count": deleted})
