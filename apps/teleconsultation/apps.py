from django.apps import AppConfig


class TeleconsultationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.teleconsultation"
    label = "teleconsultation"
    verbose_name = "Téléconsultation"

    def ready(self):
        from . import signals  # noqa: F401
