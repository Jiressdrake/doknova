from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.db import models

from apps.core.models import TimeStampedModel


class Notification(TimeStampedModel):
    class NotificationType(models.TextChoices):
        APPOINTMENT_CONFIRMED = "APPOINTMENT_CONFIRMED", "Rendez-vous confirmé"
        APPOINTMENT_REMINDER = "APPOINTMENT_REMINDER", "Rappel de rendez-vous"
        APPOINTMENT_CANCELLED = "APPOINTMENT_CANCELLED", "Rendez-vous annulé"
        PROFESSIONAL_VALIDATED = "PROFESSIONAL_VALIDATED", "Validation professionnel"
        NEW_MESSAGE = "NEW_MESSAGE", "Nouveau message"
        PAYMENT_RECEIVED = "PAYMENT_RECEIVED", "Paiement reçu"
        SYSTEM = "SYSTEM", "Système"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications", verbose_name="Destinataire"
    )
    notification_type = models.CharField("Type", max_length=32, choices=NotificationType.choices, db_index=True)
    title = models.CharField("Titre", max_length=255)
    body = models.TextField("Contenu", blank=True)
    target_content_type = models.ForeignKey(
        "contenttypes.ContentType", null=True, blank=True, on_delete=models.SET_NULL
    )
    target_object_id = models.CharField(max_length=64, null=True, blank=True)
    target = GenericForeignKey("target_content_type", "target_object_id")
    is_read = models.BooleanField("Lue", default=False, db_index=True)
    read_at = models.DateTimeField("Lue le", null=True, blank=True)

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "is_read", "created_at"])]

    def __str__(self):
        return f"{self.title} → {self.recipient}"


class NotificationDeliveryLog(TimeStampedModel):
    class Channel(models.TextChoices):
        EMAIL = "EMAIL", "Email"
        SMS = "SMS", "SMS"
        PUSH = "PUSH", "Push"
        IN_APP = "IN_APP", "Application"

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        SENT = "SENT", "Envoyé"
        FAILED = "FAILED", "Échoué"
        DELIVERED = "DELIVERED", "Délivré"

    notification = models.ForeignKey(
        Notification, on_delete=models.CASCADE, null=True, blank=True, related_name="delivery_logs"
    )
    channel = models.CharField("Canal", max_length=10, choices=Channel.choices)
    status = models.CharField("Statut", max_length=10, choices=Status.choices, default=Status.PENDING)
    provider_response = models.JSONField("Réponse du fournisseur", default=dict, blank=True)
    recipient_address = models.CharField("Destinataire", max_length=255, blank=True)
    sent_at = models.DateTimeField("Envoyé le", null=True, blank=True)

    class Meta:
        verbose_name = "Journal d'envoi"
        verbose_name_plural = "Journaux d'envoi"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.channel} — {self.status} — {self.recipient_address}"


class ScheduledNotification(TimeStampedModel):
    """Notification créée depuis l'administration, envoyée immédiatement ou
    à une date programmée, à un utilisateur précis ou à toute une audience."""

    class Audience(models.TextChoices):
        SINGLE_USER = "SINGLE_USER", "Utilisateur spécifique"
        ALL_PATIENTS = "ALL_PATIENTS", "Tous les patients"
        ALL_PROFESSIONALS = "ALL_PROFESSIONALS", "Tous les professionnels"
        ALL_CLINIC_ADMINS = "ALL_CLINIC_ADMINS", "Tous les établissements"
        ALL_USERS = "ALL_USERS", "Tous les utilisateurs"

    title = models.CharField("Titre", max_length=255)
    body = models.TextField("Contenu")
    audience = models.CharField("Audience", max_length=20, choices=Audience.choices)
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="scheduled_notifications_received",
        verbose_name="Destinataire",
    )
    scheduled_at = models.DateTimeField("Programmée pour")
    sent_at = models.DateTimeField("Envoyée le", null=True, blank=True)
    recipient_count = models.PositiveIntegerField("Nombre de destinataires", default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "Notification programmée"
        verbose_name_plural = "Notifications programmées"
        ordering = ["-scheduled_at"]
        indexes = [models.Index(fields=["sent_at", "scheduled_at"])]

    def __str__(self):
        return f"{self.title} ({self.get_audience_display()})"

    @property
    def is_sent(self):
        return self.sent_at is not None


class NotificationPreference(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="notification_preference"
    )
    email_appointment_reminders = models.BooleanField("Rappels par email", default=True)
    sms_appointment_reminders = models.BooleanField("Rappels par SMS", default=True)
    email_marketing = models.BooleanField("Communications marketing par email", default=False)

    class Meta:
        verbose_name = "Préférence de notification"
        verbose_name_plural = "Préférences de notification"

    def __str__(self):
        return f"Préférences de {self.user}"
