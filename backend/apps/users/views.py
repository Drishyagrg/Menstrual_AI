import json
from django.http import JsonResponse
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from core.decorators import api_login_required
from .models import UserProfile


@ensure_csrf_cookie
def csrf_view(request):
    """GET: Set the CSRF cookie so the frontend can read it."""
    return JsonResponse({"detail": "CSRF cookie set"})


@csrf_exempt
def register_view(request):
    """POST: Register a new user + create UserProfile."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    username = data.get("username", "").strip()
    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return JsonResponse({"error": "Username and password are required."}, status=400)

    if User.objects.filter(username=username).exists():
        return JsonResponse({"error": "Username already taken."}, status=400)

    user = User.objects.create_user(username=username, email=email, password=password)
    UserProfile.objects.create(
        user=user,
        date_of_birth=data.get("date_of_birth"),
        height_cm=data.get("height_cm"),
        weight_kg=data.get("weight_kg"),
    )
    login(request, user)
    return JsonResponse({"status": "registered", "user_id": user.id, "username": user.username})


@csrf_exempt
def login_view(request):
    """POST: Authenticate and start session."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    user = authenticate(
        request,
        username=data.get("username", ""),
        password=data.get("password", ""),
    )
    if user is None:
        return JsonResponse({"error": "Invalid credentials."}, status=401)

    login(request, user)
    return JsonResponse({"status": "logged_in", "user_id": user.id, "username": user.username})


@api_login_required
def logout_view(request):
    """POST: End session."""
    logout(request)
    return JsonResponse({"status": "logged_out"})


@api_login_required
def me_view(request):
    """GET: Return current user profile info."""
    profile = request.user.userprofile
    return JsonResponse({
        "user_id": request.user.id,
        "username": request.user.username,
        "email": request.user.email,
        "date_of_birth": str(profile.date_of_birth) if profile.date_of_birth else None,
        "height_cm": profile.height_cm,
        "weight_kg": profile.weight_kg,
    })
