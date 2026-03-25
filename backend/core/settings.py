"""
Django settings for core project — FlowCare · cycle wellness
Fixed for production readiness.

Changes from original:
  1. CorsMiddleware moved to FIRST in MIDDLEWARE
  2. ATOMIC_REQUESTS + CONN_MAX_AGE added to DATABASES
  3. STATIC_ROOT added
  4. HTTPS security headers block added (activates only when DEBUG=False)
  5. CSRF_TRUSTED_ORIGINS uses its own env key
  6. SECRET_KEY crashes loudly if missing in production (no insecure fallback)
  7. SESSION_COOKIE_HTTPONLY added
  8. CONN_MAX_AGE added for connection pooling
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


# ── Security ──────────────────────────────────────────────────────────────────

DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() in ("true", "1", "yes")

# In production: crash loudly if SECRET_KEY not set, never fall back to insecure default
if DEBUG:
    SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "django-insecure-local-dev-only-not-for-production")
else:
    SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
    if not SECRET_KEY:
        raise ValueError("DJANGO_SECRET_KEY environment variable is not set. Cannot start in production.")

ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")


# ── Application definition ────────────────────────────────────────────────────

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "corsheaders",
    # Project apps
    "apps.users.apps.UsersConfig",
    "apps.cycles.apps.CyclesConfig",
    "apps.predictions.apps.PredictionsConfig",
    "apps.reminders.apps.RemindersConfig",
    "apps.chatbot.apps.ChatbotConfig",
    "apps.ml_engine.apps.MlEngineConfig",
]

MIDDLEWARE = [
    # FIX 1: CorsMiddleware must be FIRST — before SecurityMiddleware.
    # If it comes after, CORS headers are missing on 403/500 error responses,
    # which causes the browser to show a confusing CORS error instead of the real error.
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"


# ── Database ──────────────────────────────────────────────────────────────────

DATABASES = {
    "default": {
        "ENGINE": os.getenv("DB_ENGINE", "django.db.backends.postgresql"),
        "NAME": os.getenv("DB_NAME") or (None if not DEBUG else "flowcare_db"),
        "USER": os.getenv("DB_USER") or (None if not DEBUG else "postgres"),
        "PASSWORD": os.getenv("DB_PASSWORD") or (None if not DEBUG else ""),
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT", "5432"),
        # FIX 2: ACID — every HTTP request is one transaction.
        # If any DB write fails mid-request, everything in that request rolls back.
        # Example: saving DailyLog succeeds but EmotionalState fails →
        # DailyLog is also rolled back. DB never ends up in a half-saved state.
        "ATOMIC_REQUESTS": True,

        # FIX 3: Reuse DB connections instead of opening a new one per request.
        # Without this, every API call opens + closes a PostgreSQL connection
        # which adds ~5-20ms latency per request unnecessarily.
        "CONN_MAX_AGE": 60,  # keep connections alive for 60 seconds

        "OPTIONS": {
            "connect_timeout": 10,
        },
    }
}


# ── Password validation ───────────────────────────────────────────────────────

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# ── Internationalisation ──────────────────────────────────────────────────────

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


# ── Static files ──────────────────────────────────────────────────────────────

STATIC_URL = "static/"

# FIX 4: STATIC_ROOT is required for `python manage.py collectstatic`.
# Without it, production servers (nginx/gunicorn) cannot serve your CSS/JS.
# Run `python manage.py collectstatic` before deploying.
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ── CORS ──────────────────────────────────────────────────────────────────────

CORS_ALLOWED_ORIGINS = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
).split(",")

CORS_ALLOW_CREDENTIALS = True  # required for session cookies to be sent cross-origin


# ── CSRF & Session ────────────────────────────────────────────────────────────

# FIX 5: CSRF_TRUSTED_ORIGINS uses its own env key, not CORS_ALLOWED_ORIGINS.
# They often match but are conceptually different:
#   CORS = what origins can call the API
#   CSRF = what origins Django trusts for state-changing requests (POST/PUT/DELETE)
CSRF_TRUSTED_ORIGINS = os.getenv(
    "CSRF_TRUSTED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
).split(",")

CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SAMESITE = "Lax"

# FIX 6: Prevent JavaScript from reading the session cookie.
# Without this, an XSS attack on your frontend can steal the session cookie
# and impersonate the user to your API.
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # must stay False — JS needs to read CSRF token to send it


# ── HTTPS security headers (only in production) ───────────────────────────────

# FIX 7: These settings are safe to have here — they only matter when
# your server actually has HTTPS. In local dev (HTTP) they are harmless.
if not DEBUG:
    # Force all traffic to HTTPS
    SECURE_SSL_REDIRECT = True

    # Tell browsers to only connect via HTTPS for 1 year
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

    # Session and CSRF cookies only sent over HTTPS
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

    # Prevent browsers from sniffing content types (stops some XSS vectors)
    SECURE_CONTENT_TYPE_NOSNIFF = True

    # Enable browser's built-in XSS filter
    SECURE_BROWSER_XSS_FILTER = True

    # Prevent the site from being embedded in iframes (clickjacking protection)
    X_FRAME_OPTIONS = "DENY"


# ── DRF ──────────────────────────────────────────────────────────────────────

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}


# ── Email (Gmail SMTP) ────────────────────────────────────────────────────────

EMAIL_BACKEND    = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST       = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT       = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS    = os.getenv("EMAIL_USE_TLS", "True").lower() in ("true", "1", "yes")
EMAIL_HOST_USER  = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "noreply@flowcare.app")


FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")