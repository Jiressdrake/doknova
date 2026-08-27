import uuid

from django.conf import settings
from django.db import models

from apps.core.models import BaseModel
from apps.core.validators import validate_document_extension, validate_document_size


def teleconsultation_document_path(instance, filename):
    return f"teleconsultation/{instance.session.room_token}/{filename}"


class TeleconsultationSession(BaseModel):
    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Planifiée"
        WAITING = "WAITING", "En attente"
        ACTIVE = "ACTIVE", "En cours"
        ENDED = "ENDED", "Terminée"
        FAILED = "FAILED", "Échouée"

    appointment = models.OneToOneField(
        "appointments.Appointment", on_delete=models.CASCADE, related_name="teleconsultation_session"
    )
    room_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    status = models.CharField("Statut", max_length=12, choices=Status.choices, default=Status.SCHEDULED)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    patient_joined_at = models.DateTimeField(null=True, blank=True)
    professional_joined_at = models.DateTimeField(null=True, blank=True)
    connection_quality_log = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "Session de téléconsultation"
        verbose_name_plural = "Sessions de téléconsultation"

    def __str__(self):
        return f"Téléconsultation — {self.appointment}"

    def is_participant(self, user):
        return user.id in {self.appointment.patient.user_id, self.appointment.professional.user_id}


class TeleconsultationMessage(models.Model):
    session = models.ForeignKey(TeleconsultationSession, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Message de téléconsultation"
        verbose_name_plural = "Messages de téléconsultation"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["session", "created_at"])]

    def __str__(self):
        return f"{self.sender} — {self.created_at:%H:%M}"


class TeleconsultationDocument(models.Model):
    session = models.ForeignKey(TeleconsultationSession, on_delete=models.CASCADE, related_name="documents")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    file = models.FileField(
        upload_to=teleconsultation_document_path,
        validators=[validate_document_extension, validate_document_size],
    )
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True)
    file_size = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Document de téléconsultation"
        verbose_name_plural = "Documents de téléconsultation"
        ordering = ["-created_at"]

    def __str__(self):
        return self.original_filename
