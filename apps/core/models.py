import uuid

from django.contrib.contenttypes.fields import GenericForeignKey
from django.db import models


class UUIDModel(models.Model):
    """Identifiant non énumérable — recommandé pour toute ressource sensible."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField("Créé le", auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField("Modifié le", auto_now=True)

    class Meta:
        abstract = True


class BaseModel(UUIDModel, TimeStampedModel):
    class Meta:
        abstract = True


class AddressMixin(models.Model):
    street = models.CharField("Adresse", max_length=255, blank=True)
    city = models.CharField("Ville", max_length=100, blank=True, db_index=True)
    postal_code = models.CharField("Code postal", max_length=20, blank=True)
    country = models.CharField("Pays", max_length=100, default="Cameroun")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        abstract = True


class AuditLog(TimeStampedModel):
    class Action(models.TextChoices):
        CREATE = "CREATE", "Création"
        UPDATE = "UPDATE", "Modification"
        DELETE = "DELETE", "Suppression"
        LOGIN = "LOGIN", "Connexion"
        LOGIN_FAILED = "LOGIN_FAILED", "Échec de connexion"
        VALIDATE_PROFESSIONAL = "VALIDATE_PROFESSIONAL", "Validation professionnel"
        REJECT_PROFESSIONAL = "REJECT_PROFESSIONAL", "Rejet professionnel"
        BOOK_APPOINTMENT = "BOOK_APPOINTMENT", "Réservation rendez-vous"
        CANCEL_APPOINTMENT = "CANCEL_APPOINTMENT", "Annulation rendez-vous"
        VIEW_MEDICAL_RECORD = "VIEW_MEDICAL_RECORD", "Consultation dossier médical"
        PAYMENT_RECEIVED = "PAYMENT_RECEIVED", "Paiement reçu"
        OTHER = "OTHER", "Autre"

    actor = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
        verbose_name="Auteur",
    )
    action = models.CharField("Action", max_length=32, choices=Action.choices, db_index=True)
    target_content_type = models.ForeignKey(
        "contenttypes.ContentType", null=True, blank=True, on_delete=models.SET_NULL
    )
    target_object_id = models.CharField(max_length=64, null=True, blank=True)
    target = GenericForeignKey("target_content_type", "target_object_id")
    metadata = models.JSONField("Détails", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("Adresse IP", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["actor", "created_at"]),
            models.Index(fields=["target_content_type", "target_object_id"]),
            models.Index(fields=["action", "created_at"]),
        ]
        verbose_name = "Journal d'audit"
        verbose_name_plural = "Journaux d'audit"

    def __str__(self):
        return f"{self.get_action_display()} — {self.created_at:%d/%m/%Y %H:%M}"
