import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel

from .constants import FALLBACK_FEATURES


class SubscriptionPlan(models.Model):
    class Target(models.TextChoices):
        PROFESSIONAL = "PROFESSIONAL", "Professionnel de santé"
        CLINIC = "CLINIC", "Établissement"

    slug = models.SlugField("Identifiant", unique=True)
    target = models.CharField("Type de compte", max_length=16, choices=Target.choices, db_index=True)
    name = models.CharField("Nom", max_length=100)
    description = models.TextField("Description", blank=True)
    monthly_price = models.DecimalField("Prix mensuel (XAF)", max_digits=10, decimal_places=0)
    annual_price = models.DecimalField("Prix annuel (XAF)", max_digits=10, decimal_places=0, null=True, blank=True)
    currency = models.CharField("Devise", max_length=3, default="XAF")
    features = models.JSONField("Fonctionnalités", default=list)
    is_active = models.BooleanField("Actif", default=True)
    sort_order = models.PositiveSmallIntegerField("Ordre d'affichage", default=0)

    class Meta:
        verbose_name = "Offre d'abonnement"
        verbose_name_plural = "Offres d'abonnement"
        ordering = ["sort_order"]

    def __str__(self):
        return f"{self.name} ({self.get_target_display()})"

    def save(self, *args, **kwargs):
        if not self.annual_price and self.monthly_price:
            self.annual_price = (self.monthly_price * 12 * Decimal("0.80")).quantize(Decimal("1"))
        super().save(*args, **kwargs)

    @property
    def annual_savings(self):
        if self.annual_price and self.monthly_price:
            return (self.monthly_price * 12) - self.annual_price
        return 0


class Subscription(TimeStampedModel):
    class Status(models.TextChoices):
        TRIAL = "TRIAL", "Période d'essai"
        ACTIVE = "ACTIVE", "Actif"
        EXPIRED = "EXPIRED", "Expiré"
        SUSPENDED = "SUSPENDED", "Suspendu"
        CANCELLED = "CANCELLED", "Annulé"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    professional = models.OneToOneField(
        "professionals.ProfessionalProfile",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subscription",
    )
    clinic = models.OneToOneField(
        "clinics.Clinic",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subscription",
    )
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField("Statut", max_length=12, choices=Status.choices, default=Status.TRIAL, db_index=True)
    trial_end = models.DateTimeField("Fin de l'essai", null=True, blank=True)
    current_period_start = models.DateTimeField("Début de la période")
    current_period_end = models.DateTimeField("Fin de la période / expiration", db_index=True)
    auto_renew = models.BooleanField("Renouvellement automatique", default=True)
    cancelled_at = models.DateTimeField("Annulé le", null=True, blank=True)

    class Meta:
        verbose_name = "Abonnement"
        verbose_name_plural = "Abonnements"
        indexes = [
            models.Index(fields=["status", "current_period_end"]),
        ]

    def __str__(self):
        owner = self.professional or self.clinic
        return f"{owner} — {self.plan.name} ({self.get_status_display()})"

    def has_feature(self, feature_key):
        if self.status in (self.Status.TRIAL, self.Status.ACTIVE):
            if self.status == self.Status.TRIAL and self.trial_end and self.trial_end <= timezone.now():
                return feature_key in FALLBACK_FEATURES
            return feature_key in self.plan.features
        return feature_key in FALLBACK_FEATURES

    @property
    def is_valid(self):
        if self.status == self.Status.TRIAL:
            return self.trial_end is None or self.trial_end > timezone.now()
        return self.status == self.Status.ACTIVE

    @property
    def days_remaining(self):
        end = self.trial_end if self.status == self.Status.TRIAL and self.trial_end else self.current_period_end
        delta = end - timezone.now()
        return max(0, delta.days)


def _invoice_number():
    return f"SUB-{uuid.uuid4().hex[:10].upper()}"


class SubscriptionInvoice(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        ISSUED = "ISSUED", "Émise"
        PAID = "PAID", "Payée"
        CANCELLED = "CANCELLED", "Annulée"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE, related_name="invoices")
    invoice_number = models.CharField("N° facture", max_length=32, unique=True, default=_invoice_number)
    amount = models.DecimalField("Montant", max_digits=12, decimal_places=0)
    currency = models.CharField("Devise", max_length=3, default="XAF")
    status = models.CharField("Statut", max_length=10, choices=Status.choices, default=Status.ISSUED)
    billing_period_start = models.DateTimeField("Début de la période facturée")
    billing_period_end = models.DateTimeField("Fin de la période facturée")
    issued_at = models.DateTimeField("Émise le", null=True, blank=True)
    due_at = models.DateTimeField("Échéance", null=True, blank=True)

    class Meta:
        verbose_name = "Facture d'abonnement"
        verbose_name_plural = "Factures d'abonnement"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.invoice_number} — {self.amount} {self.currency}"


class SubscriptionPayment(TimeStampedModel):
    class Provider(models.TextChoices):
        STUB = "STUB", "Stub (test)"
        STRIPE = "STRIPE", "Stripe"
        ORANGE_MONEY = "ORANGE_MONEY", "Orange Money"
        MTN_MOMO = "MTN_MOMO", "MTN Mobile Money"
        PAYPAL = "PAYPAL", "PayPal"

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        SUCCEEDED = "SUCCEEDED", "Réussi"
        FAILED = "FAILED", "Échoué"
        REFUNDED = "REFUNDED", "Remboursé"

    class Method(models.TextChoices):
        MOBILE_MONEY = "MOBILE_MONEY", "Mobile Money"
        CARD = "CARD", "Carte bancaire"
        PAYPAL = "PAYPAL", "PayPal"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(SubscriptionInvoice, on_delete=models.CASCADE, related_name="payments")
    provider = models.CharField("Fournisseur", max_length=16, choices=Provider.choices)
    provider_transaction_id = models.CharField("ID transaction", max_length=255, blank=True, db_index=True)
    amount = models.DecimalField("Montant", max_digits=12, decimal_places=0)
    status = models.CharField("Statut", max_length=12, choices=Status.choices, default=Status.PENDING)
    payment_method = models.CharField("Moyen de paiement", max_length=16, choices=Method.choices)
    raw_provider_payload = models.JSONField("Réponse brute", default=dict, blank=True)

    class Meta:
        verbose_name = "Paiement abonnement"
        verbose_name_plural = "Paiements abonnements"
        ordering = ["-created_at"]


class SubscriptionHistory(models.Model):
    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField("Statut initial", max_length=12, blank=True)
    to_status = models.CharField("Nouveau statut", max_length=12)
    from_plan = models.ForeignKey(
        SubscriptionPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    to_plan = models.ForeignKey(
        SubscriptionPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    changed_at = models.DateTimeField(auto_now_add=True)
    note = models.TextField("Note", blank=True)

    class Meta:
        verbose_name = "Historique d'abonnement"
        verbose_name_plural = "Historiques d'abonnement"
        ordering = ["-changed_at"]

    def __str__(self):
        return f"{self.subscription} : {self.from_status} → {self.to_status}"
