import json
from django.http import JsonResponse
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from core.decorators import api_login_required
from .models import UserProfile
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.core.mail import BadHeaderError
from django.conf import settings
import logging


logger = logging.getLogger(__name__)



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

    if not email or not password:
        return JsonResponse({"error": "Email and password are required."}, status=400)

    if User.objects.filter(email=email).exists():
        return JsonResponse({"error": "Email already registered."}, status=400)

    user = User.objects.create_user(username=username, email=email, password=password)
    UserProfile.objects.create(
        user=user,
        date_of_birth=data.get("date_of_birth"),
        height_cm=data.get("height_cm"),
        weight_kg=data.get("weight_kg"),
    )
    login(request, user)
    return JsonResponse({"status": "registered", "user_id": user.id, "email": user.email})


@csrf_exempt
def login_view(request):
    """POST: Authenticate and start session."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not email or not password:
        return JsonResponse({"error": "Email and password are required."}, status=400)

    try:
        matched_user = User.objects.get(email__iexact=email)
    except User.DoesNotExist:
        return JsonResponse({"error": "Invalid credentials."}, status=401)

    user = authenticate(
        request,
        username=matched_user.username,
        password=password,
    )
    if user is None:
        return JsonResponse({"error": "Invalid credentials."}, status=401)

    login(request, user)
    return JsonResponse({"status": "logged_in", "user_id": user.id, "email": user.email})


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


@csrf_exempt
def forgot_password_view(request):
    """POST: Send password reset email."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    email = data.get("email", "").strip()

    try:
        user = User.objects.get(email=email)
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))

        frontend_base = (getattr(settings, "FRONTEND_URL", "") or "http://localhost:5173").rstrip("/")
        reset_link = f"{frontend_base}/reset-password/{uid}/{token}/"

        try:
            send_mail(
                subject="Reset your password",
                message=f"Hi {user.username},\n\nClick the link below to reset your password:\n{reset_link}\n\nThis link expires in 24 hours.\nIf you did not request this, ignore this email.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
        except (BadHeaderError, Exception):
            logger.exception("Password reset email send failed for user_id=%s", user.id)
    except User.DoesNotExist:
        pass  # don't reveal whether email exists or not

    # always return success — security best practice
    return JsonResponse({"status": "If that email exists, a reset link has been sent."})


@csrf_exempt
def reset_password_view(request):
    """POST: Reset password using token from email."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    data = json.loads(request.body)
    uid      = data.get("uid", "")
    token    = data.get("token", "")
    password = data.get("password", "")

    if not uid or not token or not password:
        return JsonResponse({"error": "All fields required."}, status=400)

    try:
        user_id = force_str(urlsafe_base64_decode(uid))
        user = User.objects.get(pk=user_id)
    except (User.DoesNotExist, ValueError):
        return JsonResponse({"error": "Invalid reset link."}, status=400)

    if not default_token_generator.check_token(user, token):
        return JsonResponse({"error": "Reset link expired or already used."}, status=400)

    user.set_password(password)
    user.save()
    return JsonResponse({"status": "Password reset successful."})