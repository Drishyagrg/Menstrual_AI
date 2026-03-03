"""
Utility decorators for API views.
Replaces Django's @login_required to return JSON 401 instead of HTML redirect.
Auto-creates UserProfile if missing.
"""
from functools import wraps
from django.http import JsonResponse


def api_login_required(view_func):
    """Like @login_required but returns 401 JSON instead of 302 redirect.
    Also ensures UserProfile exists (e.g. for superusers created via CLI)."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Authentication required."}, status=401)
        # Auto-create UserProfile if missing (covers createsuperuser)
        if not hasattr(request.user, 'userprofile') or request.user.userprofile is None:
            from apps.users.models import UserProfile
            try:
                request.user.userprofile
            except Exception:
                UserProfile.objects.create(user=request.user)
        return view_func(request, *args, **kwargs)
    return wrapper
