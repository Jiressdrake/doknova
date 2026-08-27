from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from .models import Notification, ScheduledNotification


def create_notification(recipient, notification_type, title, body, target=None, send_sms=None):
    """Crée une notification et déclenche les envois email/SMS asynchrones.

    ``send_sms`` : None = comportement par défaut (SMS pour APPOINTMENT_REMINDER),
    True = forcer l'envoi SMS, False = désactiver le SMS même pour APPOINTMENT_REMINDER.
    Utilisé par les tâches de rappel pour conditionner le SMS à l'abonnement du professionnel.
    """
    notification = Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title,
        body=body,
        target=target,
    )

    _push_realtime(notification)

    from .tasks import send_email_notification, send_sms_notification

    send_email_notification.delay(notification.id)

    should_sms = send_sms if send_sms is not None else (
        notification_type == Notification.NotificationType.APPOINTMENT_REMINDER
    )
    if should_sms:
        send_sms_notification.delay(notification.id)

    return notification


def _push_realtime(notification):
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        f"user_{notification.recipient_id}",
        {
            "type": "notification.message",
            "payload": {
                "id": notification.id,
                "title": notification.title,
                "body": notification.body,
                "notification_type": notification.notification_type,
                "created_at": notification.created_at.isoformat(),
            },
        },
    )


def mark_all_read(user):
    Notification.objects.filter(recipient=user, is_read=False).update(is_read=True, read_at=timezone.now())


def mark_read(notification):
    notification.is_read = True
    notification.read_at = timezone.now()
    notification.save(update_fields=["is_read", "read_at"])


def resolve_audience_users(scheduled_notification):
    from apps.accounts.models import User

    audience = scheduled_notification.audience
    if audience == ScheduledNotification.Audience.SINGLE_USER:
        return [scheduled_notification.target_user] if scheduled_notification.target_user else []
    if audience == ScheduledNotification.Audience.ALL_PATIENTS:
        return list(User.objects.filter(role=User.Role.PATIENT, is_active=True))
    if audience == ScheduledNotification.Audience.ALL_PROFESSIONALS:
        return list(User.objects.filter(role=User.Role.PROFESSIONAL, is_active=True))
    if audience == ScheduledNotification.Audience.ALL_CLINIC_ADMINS:
        return list(User.objects.filter(role=User.Role.CLINIC_ADMIN, is_active=True))
    if audience == ScheduledNotification.Audience.ALL_USERS:
        return list(User.objects.filter(is_active=True))
    return []


def dispatch_scheduled_notification(scheduled_notification):
    """Crée une Notification réelle pour chaque destinataire résolu de
    l'audience, puis marque la notification programmée comme envoyée."""
    if scheduled_notification.is_sent:
        return scheduled_notification

    recipients = resolve_audience_users(scheduled_notification)
    for recipient in recipients:
        create_notification(
            recipient=recipient,
            notification_type=Notification.NotificationType.SYSTEM,
            title=scheduled_notification.title,
            body=scheduled_notification.body,
        )

    scheduled_notification.sent_at = timezone.now()
    scheduled_notification.recipient_count = len(recipients)
    scheduled_notification.save(update_fields=["sent_at", "recipient_count"])
    return scheduled_notification
