import uuid

from django.db import models

from apps.core.models import TimeStampedModel


def generate_invoice_number():
    return f"DN-{uuid.uuid4().hex[:10].upper()}"


class Invoice(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        ISSUED = "ISSUED", "Émise"
        PAID = "PAID", "Payée"
        CANCELLED = "CANCELLED", "Annulée"
        REFUNDED = "REFUNDED", "Remboursée"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    appointment = models.OneToOneField(
        "appointments.Appointment", on_delete=models.SET_NULL, null=True, blank=True, related_name="invoice"
    )
    patient = models.ForeignKey("patients.PatientProfile", on_delete=models.CASCADE, related_name="invoices")
    invoice_number = models.CharField(max_length=32, unique=True, default=generate_invoice_number)
    amount = models.DecimalField("Montant", max_digits=10, decimal_places=2)
    currency = models.CharField("Devise", max_length=3, default="XAF")
    status = models.CharField("Statut", max_length=10, choices=Status.choices, default=Status.DRAFT)
    issued_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Facture"
        verbose_name_plural = "Factures"
        ordering = ["-created_at"]

    def __str__(self):
        return self.invoice_number


class Payment(TimeStampedModel):
    class Provider(models.TextChoices):
        STUB = "STUB", "Stub (test)"
        STRIPE = "STRIPE", "Stripe"

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        PROCESSING = "PROCESSING", "En cours"
        SUCCEEDED = "SUCCEEDED", "Réussi"
        FAILED = "FAILED", "Échoué"
        REFUNDED = "REFUNDED", "Remboursé"

    class Method(models.TextChoices):
        CARD = "CARD", "Carte bancaire"
        MOBILE_MONEY = "MOBILE_MONEY", "Mobile Money"
        CASH = "CASH", "Espèces"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    provider = models.CharField("Fournisseur", max_length=10, choices=Provider.choices, default=Provider.STUB)
    provider_transaction_id = models.CharField(max_length=255, blank=True, db_index=True)
    amount = models.DecimalField("Montant", max_digits=10, decimal_places=2)
    status = models.CharField("Statut", max_length=12, choices=Status.choices, default=Status.PENDING)
    payment_method = models.CharField("Moyen de paiement", max_length=20, choices=Method.choices)
    raw_provider_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "Paiement"
        verbose_name_plural = "Paiements"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["invoice", "status"]),
            models.Index(fields=["provider", "provider_transaction_id"]),
        ]

    def __str__(self):
        return f"{self.amount} {self.invoice.currency} — {self.status}"
