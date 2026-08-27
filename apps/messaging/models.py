import uuid

from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class Conversation(BaseModel):
    """Fil de discussion persistant entre un patient et un professionnel,
    débloqué dès qu'un rendez-vous confirmé existe entre eux (voir
    apps.messaging.services.get_or_create_conversation). Contrairement à
    TeleconsultationSession, n'est pas lié à un rendez-vous précis : reste
    accessible même après ou en dehors d'un rendez-vous actif."""

    patient = models.ForeignKey(
        "patients.PatientProfile", on_delete=models.CASCADE, related_name="conversations"
    )
    professional = models.ForeignKey(
        "professionals.ProfessionalProfile", on_delete=models.CASCADE, related_name="conversations"
    )

    class Meta:
        verbose_name = "Conversation"
        verbose_name_plural = "Conversations"
        constraints = [
            models.UniqueConstraint(fields=["patient", "professional"], name="unique_conversation_per_pair")
        ]

    def __str__(self):
        return f"{self.patient} ↔ {self.professional}"

    def is_participant(self, user):
        return user.id in {self.patient.user_id, self.professional.user_id}

    def other_participant(self, user):
        return self.professional.user if user.id == self.patient.user_id else self.patient.user


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Message"
        verbose_name_plural = "Messages"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["conversation", "created_at"])]

    def __str__(self):
        return f"{self.sender} — {self.created_at:%d/%m/%Y %H:%M}"


class CallSession(models.Model):
    class Status(models.TextChoices):
        RINGING = "RINGING", "Sonnerie"
        ACTIVE = "ACTIVE", "En cours"
        ENDED = "ENDED", "Terminé"
        MISSED = "MISSED", "Manqué"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="calls")
    room_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    initiator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    status = models.CharField("Statut", max_length=10, choices=Status.choices, default=Status.RINGING)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Appel"
        verbose_name_plural = "Appels"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Appel — {self.conversation} ({self.get_status_display()})"
