from datetime import timedelta

from django.utils import timezone

from .constants import FALLBACK_FEATURES, TRIAL_DURATION_DAYS, TRIAL_PLAN_SLUG_CLINIC, TRIAL_PLAN_SLUG_PROFESSIONAL
from .exceptions import SubscriptionFeatureRequiredError
from .models import Subscription, SubscriptionHistory, SubscriptionInvoice, SubscriptionPayment, SubscriptionPlan


def get_active_subscription(professional=None, clinic=None):
    """Retourne l'abonnement TRIAL ou ACTIVE pour un professionnel ou clinique,
    ou None si aucun abonnement valide n'existe."""
    if professional is not None:
        try:
            sub = professional.subscription
            if sub.is_valid:
                return sub
        except Subscription.DoesNotExist:
            pass
    elif clinic is not None:
        try:
            sub = clinic.subscription
            if sub.is_valid:
                return sub
        except Subscription.DoesNotExist:
            pass
    return None


def has_feature(feature_key, professional=None, clinic=None):
    """Vérifie si un professionnel ou une clinique a accès à une fonctionnalité
    selon son abonnement actuel. Retourne True pour les fonctionnalités de base
    (FALLBACK_FEATURES) même sans abonnement valide."""
    if feature_key in FALLBACK_FEATURES:
        return True

    owner = professional or clinic
    if owner is None:
        return False

    try:
        if professional is not None:
            sub = professional.subscription
        else:
            sub = clinic.subscription
        return sub.has_feature(feature_key)
    except Subscription.DoesNotExist:
        return feature_key in FALLBACK_FEATURES


def require_feature(feature_key, professional=None, clinic=None):
    """Lève SubscriptionFeatureRequiredError si la feature n'est pas accessible.
    Utilisé en point de contrôle strict (book_appointment, room entry)."""
    if not has_feature(feature_key, professional=professional, clinic=clinic):
        raise SubscriptionFeatureRequiredError(feature_key)


def _get_plan(slug):
    return SubscriptionPlan.objects.get(slug=slug, is_active=True)


def _record_history(subscription, from_status, to_status, from_plan=None, to_plan=None, actor=None, note=""):
    SubscriptionHistory.objects.create(
        subscription=subscription,
        from_status=from_status,
        to_status=to_status,
        from_plan=from_plan,
        to_plan=to_plan,
        changed_by=actor,
        note=note,
    )


def create_trial_subscription(professional=None, clinic=None):
    """Crée un abonnement d'essai gratuit 14 jours sur le plan Professional.
    Appelée automatiquement lors de l'inscription d'un professionnel ou d'une clinique."""
    plan_slug = TRIAL_PLAN_SLUG_PROFESSIONAL if professional else TRIAL_PLAN_SLUG_CLINIC
    try:
        plan = _get_plan(plan_slug)
    except SubscriptionPlan.DoesNotExist:
        return None

    now = timezone.now()
    trial_end = now + timedelta(days=TRIAL_DURATION_DAYS)

    subscription = Subscription.objects.create(
        professional=professional,
        clinic=clinic,
        plan=plan,
        status=Subscription.Status.TRIAL,
        trial_end=trial_end,
        current_period_start=now,
        current_period_end=trial_end,
    )
    _record_history(subscription, from_status="", to_status=Subscription.Status.TRIAL, to_plan=plan, note="Essai gratuit automatique à l'inscription.")
    return subscription


def generate_invoice(subscription, billing_period_start, billing_period_end, amount=None):
    if amount is None:
        amount = subscription.plan.monthly_price
    invoice = SubscriptionInvoice.objects.create(
        subscription=subscription,
        amount=amount,
        currency=subscription.plan.currency,
        status=SubscriptionInvoice.Status.ISSUED,
        billing_period_start=billing_period_start,
        billing_period_end=billing_period_end,
        issued_at=timezone.now(),
        due_at=timezone.now() + timedelta(days=7),
    )
    return invoice


def process_subscription_payment(invoice, payment_method, provider_name=None):
    """Traite le paiement d'une facture d'abonnement via le provider configuré.
    Retourne (SubscriptionPayment, success: bool)."""
    from apps.payments.services import get_payment_provider

    provider = get_payment_provider(override=provider_name)
    metadata = {"invoice_id": str(invoice.id), "subscription_id": str(invoice.subscription_id)}
    result = provider.create_payment_intent(amount=invoice.amount, currency=invoice.currency, metadata=metadata)

    provider_name_key = (provider_name or "stub").upper()
    if provider_name_key not in [c[0] for c in SubscriptionPayment.Provider.choices]:
        provider_name_key = "STUB"

    payment = SubscriptionPayment.objects.create(
        invoice=invoice,
        provider=provider_name_key,
        provider_transaction_id=result.provider_transaction_id,
        amount=invoice.amount,
        status=SubscriptionPayment.Status.SUCCEEDED if result.success else SubscriptionPayment.Status.FAILED,
        payment_method=payment_method,
        raw_provider_payload=result.raw_response or {"error": result.error},
    )

    if result.success:
        invoice.status = SubscriptionInvoice.Status.PAID
        invoice.save(update_fields=["status"])

    return payment, result.success


def activate_subscription(subscription, plan, actor=None, billing_period="monthly"):
    """Passe un abonnement (essai ou expiré) en ACTIVE après paiement réussi."""
    from_status = subscription.status
    from_plan = subscription.plan

    now = timezone.now()
    period_end = now + timedelta(days=30 if billing_period == "monthly" else 365)

    subscription.plan = plan
    subscription.status = Subscription.Status.ACTIVE
    subscription.current_period_start = now
    subscription.current_period_end = period_end
    subscription.trial_end = None
    subscription.cancelled_at = None
    subscription.save(update_fields=["plan", "status", "current_period_start", "current_period_end", "trial_end", "cancelled_at"])

    _record_history(subscription, from_status=from_status, to_status=Subscription.Status.ACTIVE,
                    from_plan=from_plan, to_plan=plan, actor=actor, note="Activation après paiement réussi.")

    invoice = generate_invoice(subscription, billing_period_start=now, billing_period_end=period_end)
    invoice.status = SubscriptionInvoice.Status.PAID
    invoice.save(update_fields=["status"])

    _notify_subscription_activated(subscription)
    return subscription


def cancel_subscription(subscription, actor=None):
    from_status = subscription.status
    subscription.status = Subscription.Status.CANCELLED
    subscription.cancelled_at = timezone.now()
    subscription.auto_renew = False
    subscription.save(update_fields=["status", "cancelled_at", "auto_renew"])
    _record_history(subscription, from_status=from_status, to_status=Subscription.Status.CANCELLED, actor=actor)
    _notify_subscription_cancelled(subscription)
    return subscription


def expire_subscription(subscription):
    from_status = subscription.status
    subscription.status = Subscription.Status.EXPIRED
    subscription.save(update_fields=["status"])
    _record_history(subscription, from_status=from_status, to_status=Subscription.Status.EXPIRED,
                    note="Expiration automatique (période échue).")
    _notify_subscription_expired(subscription)
    return subscription


def suspend_subscription(subscription, actor=None, note=""):
    from_status = subscription.status
    subscription.status = Subscription.Status.SUSPENDED
    subscription.save(update_fields=["status"])
    _record_history(subscription, from_status=from_status, to_status=Subscription.Status.SUSPENDED,
                    actor=actor, note=note or "Suspension administrative.")
    return subscription


def reactivate_subscription(subscription, actor=None):
    from_status = subscription.status
    now = timezone.now()
    period_end = now + timedelta(days=30)
    subscription.status = Subscription.Status.ACTIVE
    subscription.current_period_start = now
    subscription.current_period_end = period_end
    subscription.save(update_fields=["status", "current_period_start", "current_period_end"])
    _record_history(subscription, from_status=from_status, to_status=Subscription.Status.ACTIVE,
                    actor=actor, note="Réactivation par l'administrateur.")
    return subscription


def extend_subscription(subscription, days, actor=None, note=""):
    from_end = subscription.current_period_end
    subscription.current_period_end = from_end + timedelta(days=days)
    if subscription.status == Subscription.Status.EXPIRED:
        subscription.status = Subscription.Status.ACTIVE
    subscription.save(update_fields=["current_period_end", "status"])
    _record_history(subscription, from_status=subscription.status, to_status=subscription.status,
                    actor=actor, note=note or f"Extension de {days} jours.")
    return subscription


def _get_subscriber_user(subscription):
    if subscription.professional:
        return subscription.professional.user
    if subscription.clinic:
        return subscription.clinic.owner
    return None


def _notify_subscription_activated(subscription):
    from apps.notifications.services import create_notification

    user = _get_subscriber_user(subscription)
    if user:
        create_notification(
            recipient=user,
            notification_type="SYSTEM",
            title="Abonnement activé",
            body=f"Votre abonnement {subscription.plan.name} est maintenant actif. Profitez de toutes vos fonctionnalités.",
            target=subscription,
        )


def _notify_subscription_cancelled(subscription):
    from apps.notifications.services import create_notification

    user = _get_subscriber_user(subscription)
    if user:
        create_notification(
            recipient=user,
            notification_type="SYSTEM",
            title="Abonnement annulé",
            body="Votre abonnement a été annulé. Vous gardez un accès Starter jusqu'à la fin de la période payée.",
            target=subscription,
        )


def _notify_subscription_expired(subscription):
    from apps.notifications.services import create_notification

    user = _get_subscriber_user(subscription)
    if user:
        create_notification(
            recipient=user,
            notification_type="SYSTEM",
            title="Abonnement expiré",
            body="Votre abonnement a expiré. Renouvelez-le pour retrouver toutes vos fonctionnalités.",
            target=subscription,
        )


def notify_expiring_soon(subscription, days_remaining):
    from apps.notifications.services import create_notification

    user = _get_subscriber_user(subscription)
    if user:
        create_notification(
            recipient=user,
            notification_type="SYSTEM",
            title=f"Votre abonnement expire dans {days_remaining} jour(s)",
            body=f"L'abonnement {subscription.plan.name} expire le {subscription.current_period_end.strftime('%d/%m/%Y')}. Renouvelez pour continuer sans interruption.",
            target=subscription,
        )
