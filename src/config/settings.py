"""CampusService баптаулары.

Барлық құпиялар мен ортаға тәуелді мәндер орта айнымалыларынан оқылады
(NFR-06, NFR-13). Үлгі: `.env.example`.
"""
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

SRC_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        raise ImproperlyConfigured(f"Орта айнымалысы берілмеген: {name}")
    return value


def env_bool(name, default="0"):
    return env(name, default).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", required=True)
DEBUG = env_bool("DJANGO_DEBUG")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# QR кодтағы жалпыға ашық мекенжай (5-кезең). Бос болса — Render берген RENDER_EXTERNAL_URL,
# ол да болмаса — сұраудың өз мекенжайы (жергілікті орта).
PUBLIC_BASE_URL = env("DJANGO_PUBLIC_BASE_URL", "") or env("RENDER_EXTERNAL_URL", "")

# Render web service өзінің onrender.com атауын осы айнымалыда береді (docs/adr/0003).
RENDER_EXTERNAL_HOSTNAME = env("RENDER_EXTERNAL_HOSTNAME", "")
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_EXTERNAL_HOSTNAME}")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
    "accounts",
    "campus",
    "tickets",
    "mailer",
    "deadlines",
    "community",
    "bagdar",
    "news",
    "careers",
    "library",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "core.middleware.LanguageMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [SRC_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "accounts.context_processors.role",
                "bagdar.context_processors.assistant",
            ],
        },
    },
]

def database_from_env():
    """DATABASE_URL (Render) немесе POSTGRES_* (жергілікті Docker Compose, CI)."""
    url = env("DATABASE_URL", "")
    if url:
        parts = urlparse(url)
        if parts.scheme not in ("postgres", "postgresql"):
            raise ImproperlyConfigured("DATABASE_URL must be a postgresql:// URL")
        return {
            "NAME": unquote(parts.path.lstrip("/")),
            "USER": unquote(parts.username or ""),
            "PASSWORD": unquote(parts.password or ""),
            "HOST": parts.hostname or "",
            "PORT": str(parts.port or 5432),
        }
    return {
        "NAME": env("POSTGRES_DB", "campusservice"),
        "USER": env("POSTGRES_USER", "campusservice"),
        "PASSWORD": env("POSTGRES_PASSWORD", required=True),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
    }


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        **database_from_env(),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}

# NFR-06: құпиясөздер Argon2id хэшімен сақталады.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "home"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Тілдер (NFR-10): әдепкі тіл — қазақ тілі.
LANGUAGE_CODE = "kk"
LANGUAGES = [
    ("kk", "Қазақша"),
    ("ru", "Русский"),
    ("en", "English"),
]
LOCALE_PATHS = [SRC_DIR / "locale"]
USE_I18N = True

TIME_ZONE = "Asia/Almaty"
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [SRC_DIR / "static"]
STATIC_ROOT = Path(env("DJANGO_STATIC_ROOT", str(SRC_DIR.parent / "staticfiles")))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not DEBUG
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}

# ---------- Аватарлар ----------
# Жергілікті — MEDIA_ROOT/avatars (Docker томы). Render-де — бөлек Cloudflare R2 bucket,
# тек аватарларға арналған жеке кілттермен (README, «Аватарлар: R2»). Bucket жабық: суреттер
# тек кірген пайдаланушыларға Django арқылы беріледі (accounts.views.avatar).
MEDIA_ROOT = Path(env("DJANGO_MEDIA_ROOT", str(SRC_DIR.parent / "media")))
AVATAR_S3_BUCKET = env("AVATAR_S3_BUCKET", "")
if AVATAR_S3_BUCKET:
    STORAGES["avatars"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": AVATAR_S3_BUCKET,
            "endpoint_url": env("AVATAR_S3_ENDPOINT_URL", ""),
            "access_key": env("AVATAR_S3_ACCESS_KEY_ID", ""),
            "secret_key": env("AVATAR_S3_SECRET_ACCESS_KEY", ""),
            "region_name": "auto",
            "signature_version": "s3v4",
            "default_acl": None,
            "querystring_auth": True,
            "file_overwrite": False,
            "location": env("AVATAR_S3_PREFIX", "avatars"),
            # Аватар әрқашан WebP (accounts.profile.process_avatar). Python 3.12 slim образында
            # mimetypes .webp-ті білмейді, сондықтан түрі анық беріледі (әйтпесе application/octet-stream).
            "object_parameters": {"ContentType": "image/webp", "CacheControl": "private, max-age=604800"},
        },
    }
else:
    STORAGES["avatars"] = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(MEDIA_ROOT / "avatars")},
    }
# Render-де диск уақытша: R2 бапталмаса, аватар жүктеу өшіріледі (файлдар келесі deploy-да жоғалмауы үшін).
AVATARS_ENABLED = bool(AVATAR_S3_BUCKET) or not os.environ.get("RENDER")

# ---------- Өтінім фотосуреттері (CS-15) ----------
# Аватарлармен бір жабық R2 bucket, бөлек префикс (TICKET_PHOTO_S3_PREFIX). Файлға тікелей
# сілтеме жоқ: сурет тек tickets.views.photo арқылы, өтінімді көру құқығы тексерілгеннен кейін беріледі.
TICKET_PHOTO_S3_PREFIX = env("TICKET_PHOTO_S3_PREFIX", "ticket-photos")
if AVATAR_S3_BUCKET:
    STORAGES["ticket_photos"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            **{k: v for k, v in STORAGES["avatars"]["OPTIONS"].items() if k != "object_parameters"},
            "location": TICKET_PHOTO_S3_PREFIX,
            # ContentType файл атауынан (.jpg / .png) анықталады.
            "object_parameters": {"CacheControl": "private, max-age=0"},
        },
    }
else:
    STORAGES["ticket_photos"] = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(MEDIA_ROOT / "ticket-photos")},
    }
# Render-де R2 бапталмаса, жүктеу өшірулі (уақытша дискідегі файлдар deploy-да жоғалады).
TICKET_PHOTOS_ENABLED = bool(AVATAR_S3_BUCKET) or not os.environ.get("RENDER")

# ---------- «Бағдар» ИИ-көмекшісі (docs/adr/0005-bagdar-assistant.md) ----------
# OpenAI-үйлесімді Chat Completions API: Ollama (…/v1), Groq, Gemini OpenAI endpoint т.б.
# Кілт тек серверде. Модель бапталмаса не қолжетімсіз болса — кірістірілген кеңестер.
BAGDAR_ENABLED = env_bool("BAGDAR_ENABLED", "1")
BAGDAR_LLM_BASE_URL = env("BAGDAR_LLM_BASE_URL", "")
BAGDAR_LLM_API_KEY = env("BAGDAR_LLM_API_KEY", "")
BAGDAR_LLM_MODEL = env("BAGDAR_LLM_MODEL", "")
BAGDAR_LLM_TIMEOUT = float(env("BAGDAR_LLM_TIMEOUT", "20"))

GEMINI_API_KEY = env("GEMINI_API_KEY", "")
BAGDAR_RATE_PER_MINUTE = int(env("BAGDAR_RATE_PER_MINUTE", "5"))
BAGDAR_RATE_PER_DAY = int(env("BAGDAR_RATE_PER_DAY", "50"))
BAGDAR_MAX_INPUT = int(env("BAGDAR_MAX_INPUT", "500"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------- HTTPS (4-кезең, docs/adr/0003) ----------
# DJANGO_HTTPS=1 — сайт HTTPS терминациясы бар прокси артында (Render).
# Жергілікті Docker Compose HTTP арқылы жұмыс істейді, сондықтан әдепкі мән 0.
HTTPS = env_bool("DJANGO_HTTPS")
if HTTPS:
    # Render прокси HTTPS-ті өзі аяқтап, сұрауды HTTP арқылы X-Forwarded-Proto тақырыбымен жібереді.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    # Render денсаулық тексеруі ішкі HTTP сұрауымен келеді; оны HTTPS-ке бағыттамаймыз.
    SECURE_REDIRECT_EXEMPT = [r"^health/$"]
    SECURE_HSTS_SECONDS = int(env("DJANGO_HSTS_SECONDS", "2592000"))  # 30 күн
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True  # campusservice.onrender.com-ның ішкі атаулары жоқ
    SECURE_HSTS_PRELOAD = False
    # HSTS preload тізіміне тек өз домені (apex) қосылады; ортақ onrender.com ішкі атауы үшін бұл мүмкін емес.
    SILENCED_SYSTEM_CHECKS = ["security.W021"]

SESSION_COOKIE_SECURE = HTTPS or env_bool("DJANGO_SECURE_COOKIES")
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
LANGUAGE_COOKIE_SECURE = SESSION_COOKIE_SECURE
LANGUAGE_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# ---------- Кіру әрекеттерін шектеу (accounts/throttle.py) ----------
# Клиенттің IP мекенжайы алынатын тақырып. Прокси артында: X-Forwarded-For (бірінші мекенжай).
# Бос болса, REMOTE_ADDR қолданылады. Мән Render-ге шыққаннан кейін журнал арқылы тексеріледі (ADR-0003).
CLIENT_IP_HEADER = env("DJANGO_CLIENT_IP_HEADER", "")
LOGIN_THROTTLE = {
    "window_minutes": int(env("LOGIN_THROTTLE_WINDOW_MINUTES", "15")),
    "lock_minutes": int(env("LOGIN_THROTTLE_LOCK_MINUTES", "15")),
    # Бір email + бір IP; бір email (кез келген IP); бір IP (кез келген email).
    "limits": {"account_ip": 5, "account": 10, "ip": 30},
}
AUTHENTICATION_BACKENDS = ["accounts.backends.ThrottledModelBackend"]
# Құпиясөзді қалпына келтіру сілтемесінің мерзімі (accounts/password_reset.py): 1 сағат.
PASSWORD_RESET_TIMEOUT = 60 * 60

# ---------- Email (6-кезең, docs/adr/0004) ----------
# Барлық мәндер орта айнымалыларынан; құпиясөз репозиторийге де, журналға да түспейді (NFR-06).
EMAIL_BACKEND = env("DJANGO_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", "1")
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", "0")
EMAIL_TIMEOUT = int(env("EMAIL_TIMEOUT", "15"))
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "CampusService <no-reply@localhost>")
# Жаңа өтінімдер туралы хат баратын IT кезекші қызметінің ортақ мекенжайы. Бос болса, хат жасалмайды.
IT_DUTY_EMAIL = env("IT_DUTY_EMAIL", "")
# Outbox өңдеушісі gunicorn ішінде (gunicorn.conf.py → mailer/worker.py).
OUTBOX_WORKER = env_bool("OUTBOX_WORKER", "0")
# 3-кезең: жаңа тіркелу email кодымен расталады. SMTP әлі бапталмаған ортада уақытша 0 қоюға болады —
# онда жаңа аккаунт бұрынғыдай бірден кіреді (растау профильден өз еркімен).
EMAIL_VERIFICATION_REQUIRED = env_bool("EMAIL_VERIFICATION_REQUIRED", "1")
OUTBOX_POLL_SECONDS = int(env("OUTBOX_POLL_SECONDS", "30"))
# Хаттағы сілтемелер үшін: PUBLIC_BASE_URL бос болғанда (жергілікті орта).
LOCAL_BASE_URL = env("DJANGO_LOCAL_BASE_URL", "http://localhost:8000")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", "INFO")},
    "loggers": {"mailer": {"level": "INFO"}},
}
