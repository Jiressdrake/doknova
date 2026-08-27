from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["*"]

# PostgreSQL est la cible de production (voir base.py / DATABASE_URL).
# En local, si aucune base PostgreSQL n'est accessible, on retombe sur SQLite
# pour ne pas bloquer le développement (bascule automatique, sans config requise).
if env.bool("USE_SQLITE", default=True):  # noqa: F405
    DATABASES["default"] = {  # noqa: F405
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",  # noqa: F405
    }

# Idem pour Redis (cache / Celery / Channels) : bascule sur des backends en
# mémoire locale si aucun serveur Redis n'est disponible en local.
if not env.bool("USE_REDIS", default=False):  # noqa: F405
    CACHES["default"] = {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}  # noqa: F405
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}  # noqa: F405
    CELERY_TASK_ALWAYS_EAGER = True  # noqa: F405
    CELERY_TASK_EAGER_PROPAGATES = True

INSTALLED_APPS += ["debug_toolbar"]  # noqa: F405
MIDDLEWARE = ["debug_toolbar.middleware.DebugToolbarMiddleware"] + MIDDLEWARE  # noqa: F405

INTERNAL_IPS = ["127.0.0.1"]

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"  # noqa: F405

STATICFILES_STORAGE = "django.contrib.staticfiles.storage.StaticFilesStorage"  # noqa: F405
