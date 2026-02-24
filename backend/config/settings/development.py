from .base import *  # noqa
from decouple import config

DEBUG = True

ALLOWED_HOSTS = ['localhost', '127.0.0.1']

CORS_ALLOW_ALL_ORIGINS = True

CORS_ALLOWED_ORIGIN_REGEXES = [
    r'^http://localhost:\\d+$',
    r'^http://127\.0\.0\.1:\\d+$',
]

# Development: avoid requiring Redis for cache/throttling.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'dev-cache',
    }
}

# Development-only fallback to SQLite (keeps PostgreSQL as default).
if config('USE_SQLITE', default=False, cast=bool):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Use Django's built-in email console backend during development
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
