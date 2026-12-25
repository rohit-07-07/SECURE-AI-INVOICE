import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
load_dotenv(ROOT / ".env.local")
env = os.environ
SECRET_KEY = env["SECRET_KEY"]
ALLOWED_HOSTS = env.get("HOSTS", "localhost,127.0.0.1").split(",")
ROOT_URLCONF = "core.urls"
INSTALLED_APPS = ["ledger"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATABASES = {
    "default": dict(
        ENGINE="django.db.backends.postgresql",
        NAME=env.get("PGDATABASE", "postgres"),
        USER=env.get("PGUSER", "invoice_app"),
        PASSWORD=env["PGPASSWORD"],
        HOST=env.get("PGHOST", "127.0.0.1"),
        PORT=env.get("PGPORT", "55439"),
        OPTIONS={"sslmode": env.get("PGSSLMODE", "require")},
    )
}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.settings.headers",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
WHITENOISE_ROOT = ROOT / "static"
CSRF_COOKIE_SECURE = env.get("LOCAL") != "1"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Strict"
SECURE_SSL_REDIRECT = CSRF_COOKIE_SECURE
TRUST_PROXY = env.get("TRUST_PROXY") == "1"
if TRUST_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
DATA_UPLOAD_MAX_MEMORY_SIZE = 200000
FILE_UPLOAD_MAX_MEMORY_SIZE = 6000000
DATA_UPLOAD_MAX_NUMBER_FILES = 1
USE_TZ = True
TIME_ZONE = "Asia/Kolkata"


def headers(next_handler):
    def middleware(request):
        response = next_handler(request)
        # WhiteNoise streams synchronous files. Buffer only our two small, bounded bundles under ASGI.
        if (
            hasattr(request, "scope")
            and request.path in ("/app.js", "/app.css")
            and response.streaming
            and not response.is_async
            and int(response.get("Content-Length", "0")) <= 2_000_000
        ):
            from django.http import HttpResponse
            from contextlib import closing

            with closing(response) as stream:
                response = HttpResponse(
                    b"".join(stream.streaming_content),
                    status=stream.status_code,
                    headers=dict(stream.headers),
                )
        response["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
        )
        response["Content-Security-Policy"] += "; img-src " + (
            env.get("MEDIA_ORIGIN", "http://127.0.0.1:9010")
            if not CSRF_COOKIE_SECURE
            else env.get("MEDIA_ORIGIN", chr(39) + "none" + chr(39))
        )
        url = ("wss://" if CSRF_COOKIE_SECURE else "ws://") + request.get_host()
        response["Content-Security-Policy"] += "; connect-src 'self' " + url
        response["Cache-Control"] = "no-store"
        return response

    return middleware


WHITENOISE_ALLOW_ALL_ORIGINS = False

EMAIL_BACKEND = env.get(
    "EMAIL_BACKEND",
    (
        "django.core.mail.backends.filebased.EmailBackend"
        if not CSRF_COOKIE_SECURE
        else "django.core.mail.backends.smtp.EmailBackend"
    ),
)
EMAIL_FILE_PATH = Path(env.get("DEMO_OUTBOX", ROOT / ".services" / "outbox"))
EMAIL_HOST = env.get("SMTP_HOST", "localhost")
EMAIL_PORT = int(env.get("SMTP_PORT", "587"))
EMAIL_HOST_USER = env.get("SMTP_USER", "")
EMAIL_HOST_PASSWORD = env.get("SMTP_PASSWORD", "")
EMAIL_USE_TLS = CSRF_COOKIE_SECURE
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = env.get("SMTP_FROM", "folio@example.invalid")
SECURE_HSTS_SECONDS = 31536000 if CSRF_COOKIE_SECURE else 0
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE
MIDDLEWARE.append("django.middleware.clickjacking.XFrameOptionsMiddleware")
if CSRF_COOKIE_SECURE and env.get("MEDIA_VOLUME"):
    from ledger.vault import origin

    origin()
    if env.get("PGSSLMODE") != "verify-full":
        raise RuntimeError("Production requires a verified PostgreSQL certificate")
SECURE_HSTS_INCLUDE_SUBDOMAINS = (
    CSRF_COOKIE_SECURE and env.get("HSTS_SUBDOMAINS") == "1"
)
SECURE_HSTS_PRELOAD = SECURE_HSTS_INCLUDE_SUBDOMAINS and env.get("HSTS_PRELOAD") == "1"
