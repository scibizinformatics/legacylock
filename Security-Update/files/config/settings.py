"""Django settings. All secrets and environment-specific values come from environment variables."""
import os
import sys
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

try:  # optional convenience for local development
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass


def env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and value in (None, ""):
        raise RuntimeError(f"Environment variable {name} is required.")
    return value


def env_bool(name, default=False):
    return str(os.environ.get(name, str(default))).lower() in ("1", "true", "yes")


# Only `manage.py test`: a bare "test" anywhere in argv (e.g. `--username test`) must not weaken production settings.
TESTING = sys.argv[1:2] == ["test"]
DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = env("DJANGO_SECRET_KEY", "insecure-dev-key-change-me" if (DEBUG or TESTING) else None, required=True)
ADMIN_URL = env("ADMIN_URL", "admin/").strip("/") + "/"  # move it in production to reduce scanning noise
ALLOWED_HOSTS = [h for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "rest_framework_simplejwt", "rest_framework_simplejwt.token_blacklist", "corsheaders",
    "apps.common", "apps.accounts", "apps.switches", "apps.beneficiaries", "apps.contracts",
    "apps.checkins", "apps.transactions", "apps.claims", "apps.recovery", "apps.notifications",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages"]},
}]

if env_bool("USE_SQLITE", False):  # local convenience / CI only; production uses PostgreSQL
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "dms"), "USER": env("POSTGRES_USER", "dms"),
        "PASSWORD": env("POSTGRES_PASSWORD", ""), "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"), "ATOMIC_REQUESTS": False,
    }}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher",
                    "django.contrib.auth.hashers.PBKDF2PasswordHasher"]

LANGUAGE_CODE, TIME_ZONE, USE_I18N, USE_TZ = "en-us", "UTC", True, True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CORS_ALLOWED_ORIGINS = [o for o in env("CORS_ALLOWED_ORIGINS", "").split(",") if o]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle",
                                 "rest_framework.throttling.UserRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "60/min", "user": "300/min", "auth": "10/min", "claim": "10/hour",
                               "claim_challenge": "30/hour", "chain": "120/min"},
    # Number of reverse proxies in front of Django. 0 = ignore X-Forwarded-For (cannot be spoofed to dodge
    # rate limits). Set 1 behind a single nginx/Caddy so each client is throttled by its real IP.
    "NUM_PROXIES": int(env("NUM_PROXIES", "0")),
    "EXCEPTION_HANDLER": "apps.common.handlers.api_exception_handler",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("JWT_ACCESS_MINUTES", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(env("JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True, "BLACKLIST_AFTER_ROTATION": True,
}

if not DEBUG and not TESTING:
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ---------------------------------------------------------------- BCH / CashScript
BCH_NETWORK = env("BCH_NETWORK", "chipnet")  # chipnet | mainnet | testnet | regtest
CONTRACT_ADDRESS_TYPE = env("CONTRACT_ADDRESS_TYPE", "p2sh32")
CASHSCRIPT_ARTIFACT_PATH = env("CASHSCRIPT_ARTIFACT_PATH", str(BASE_DIR / "contracts" / "artifacts" / "DeadMansSwitch.json"))
BCH_PROVIDER_CLASS = env("BCH_PROVIDER_CLASS", "blockchain.bch_service.ElectrumProvider")
ELECTRUM_HOST = env("ELECTRUM_HOST", "chipnet.imaginary.cash")  # verify before use (Week 1 spike)
ELECTRUM_PORT = int(env("ELECTRUM_PORT", "50002"))
ELECTRUM_USE_SSL = env_bool("ELECTRUM_USE_SSL", True)
ELECTRUM_VERIFY_TLS = env_bool("ELECTRUM_VERIFY_TLS", True)
ELECTRUM_TIMEOUT = int(env("ELECTRUM_TIMEOUT", "15"))

# Minimum is the contract granularity (512 s) so short periods can be used for testing.
# Production deployments may raise it via the environment.
MIN_INACTIVITY_SECONDS = int(env("MIN_INACTIVITY_SECONDS", "512"))
MAX_INACTIVITY_SECONDS = 65535 * 512  # BIP68 time-based maximum (~388 days)
MIN_RELEASE_SATS = 546
MINER_FEE_SATS = int(env("MINER_FEE_SATS", "1000"))  # baked into each contract at instantiation
MIN_CONFIRMATIONS = int(env("MIN_CONFIRMATIONS", "1"))
CLAIM_CHALLENGE_TTL_SECONDS = int(env("CLAIM_CHALLENGE_TTL_SECONDS", "600"))
REQUIRE_BENEFICIARY_SIGNATURE = env_bool("REQUIRE_BENEFICIARY_SIGNATURE", False)
APPROACHING_FRACTION = float(env("APPROACHING_FRACTION", "0.2"))
PENDING_TX_TTL_SECONDS = int(env("PENDING_TX_TTL_SECONDS", "7200"))

CELERY_BROKER_URL = env("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_BEAT_SCHEDULE = {
    "sync-contracts": {"task": "apps.contracts.tasks.sync_all_contracts", "schedule": 60.0},
}

LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}

if TESTING:  # fast hashing and no HTTPS redirect for the Django test runner only
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": [], "DEFAULT_THROTTLE_RATES": {
        "anon": "1000/min", "user": "1000/min", "auth": "1000/min", "claim": "1000/min",
        "claim_challenge": "1000/min", "chain": "1000/min"}}
