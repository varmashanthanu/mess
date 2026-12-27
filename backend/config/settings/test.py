"""Local-only AI-DLC tests; never use production storage or external workers."""

import getpass
import os

from django.core.exceptions import ImproperlyConfigured

# Set every required field before base settings can search an environment file.
# The trusted runner optionally loads ENV_FILE first, without printing its values.
os.environ["ENV_FILENAME"] = ""
os.environ.setdefault("DJANGO_SECRET_KEY", "mess-local-tests-only-not-for-deployment")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_DB", "mess_aidlc")
os.environ.setdefault("POSTGRES_USER", getpass.getuser())
os.environ.setdefault("POSTGRES_PASSWORD", "")

if os.environ["POSTGRES_HOST"] not in {"127.0.0.1", "localhost", "::1"}:
    raise ImproperlyConfigured("AI-DLC tests require loopback PostgreSQL")
if not os.environ["POSTGRES_DB"].startswith("mess_aidlc"):
    raise ImproperlyConfigured("Use a dedicated POSTGRES_DB starting with mess_aidlc")

from .base import *  # noqa: E402,F401,F403

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
DATABASES["default"]["CONN_MAX_AGE"] = 0  # noqa: F405
DATABASES["default"]["TEST"] = {  # noqa: F405
    "NAME": "test_" + os.environ["POSTGRES_DB"]
}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
CELERY_BROKER_URL = "memory://"
CELERY_RESULT_BACKEND = "cache+memory://"
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": []}  # noqa: F405
WAVE_API_KEY = WAVE_MERCHANT_ID = WAVE_WEBHOOK_SECRET = ""
ORANGE_MONEY_API_KEY = ORANGE_MONEY_CLIENT_ID = ORANGE_MONEY_CLIENT_SECRET = ""
FREE_MONEY_API_KEY = SMS_API_KEY = FCM_SERVER_KEY = ""
