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
CSRF_COOKIE_SAMESITE = "Strict"
SECURE_SSL_REDIRECT = CSRF_COOKIE_SECURE
if env.get("TRUST_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
DATA_UPLOAD_MAX_MEMORY_SIZE = 200000
FILE_UPLOAD_MAX_MEMORY_SIZE = 6000000
DATA_UPLOAD_MAX_NUMBER_FILES = 1
USE_TZ = True
TIME_ZONE = "Asia/Kolkata"


def headers(next_handler):
    def middleware(request):
        response = next_handler(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
        )
        response["Content-Security-Policy"] += "; img-src " + (
            env.get("MEDIA_ORIGIN", "http://127.0.0.1:9010")
            if not CSRF_COOKIE_SECURE
            else env.get("MEDIA_ORIGIN", chr(39) + "none" + chr(39))
        )
        response["Cache-Control"] = "no-store"
        return response

    return middleware


WHITENOISE_ALLOW_ALL_ORIGINS = False
