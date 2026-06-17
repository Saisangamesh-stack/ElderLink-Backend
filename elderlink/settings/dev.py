"""Development settings — SQLite3, verbose logging, DEBUG=True."""
from .base import *  # noqa: F401, F403
from .base import ROOT_DIR, env

DEBUG = True
SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-insecure-secret-key-change-in-prod")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "0.0.0.0"])

# Database: SQLite only
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ROOT_DIR / "db.sqlite3",
    }
}

# Cache: Redis if available, else in-memory (for tests / first-run)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# CORS — allow everything in dev
CORS_ALLOW_ALL_ORIGINS = True

# Email — console by default (prints OTP emails to the terminal); set
# EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend in .env to send real mail.
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")

# Logging — human-readable
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {"format": "{levelname} {asctime} {module} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "root": {"handlers": ["console"], "level": "DEBUG"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "elderlink": {"handlers": ["console"], "level": "DEBUG", "propagate": False},
    },
}

# Notifier: console (prints OTP to terminal)
NOTIFIER_BACKEND = "notifications.backends.console.ConsoleBackend"
