from celery import shared_task
from django.utils import timezone


@shared_task
def notify_expiring_subscriptions():
    """Notifie les professionnels/cliniques dont l'abonnement expire dans 7 jours ou moins."""
    from datetime import timedelta

    from .models import Subscription
    from .services import notify_expiring_soon

    cutoff = timezone.now() + timedelta(days=7)
    expiring = Subscription.objects.filter(
        status__in=[Subscription.Status.TRIAL, Subscription.Status.ACTIVE],
        current_period_end__lte=cutoff,
    ).select_related("professional__user", "clinic__owner")

    for subscription in expiring:
        notify_expiring_soon(subscription, days_remaining=subscription.days_remaining)


@shared_task
def deactivate_expired_subscriptions():
    """Passe en EXPIRED les abonnements dont la période est échue."""
    from .models import Subscription
    from .services import expire_subscription

    now = timezone.now()
    expired = Subscription.objects.filter(
        status__in=[Subscription.Status.TRIAL, Subscription.Status.ACTIVE],
        current_period_end__lt=now,
    )
    for subscription in expired:
        expire_subscription(subscription)
