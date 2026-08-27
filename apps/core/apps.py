import mimetypes

from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    label = "core"
    verbose_name = "Plateforme"

    def ready(self):
        mimetypes.add_type("application/manifest+json", ".webmanifest")
