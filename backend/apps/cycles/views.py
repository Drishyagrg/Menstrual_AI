from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from .models import CycleRecord


@login_required
def user_cycles(request):
    cycles = CycleRecord.objects.filter(
        user=request.user.userprofile
    ).order_by("start_date")

    data = []
    for c in cycles:
        data.append({
            "start_date": c.start_date,
            "end_date": c.end_date,
            "flow_intensity": c.flow_intensity,
            "symptoms": c.symptoms,
        })

    return JsonResponse({"cycles": data})
