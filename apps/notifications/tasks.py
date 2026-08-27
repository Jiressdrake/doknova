from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import strip_tags

from .models import Notification, NotificationDeliveryLog, ScheduledNotification
from .sms.services import get_sms_provider

EMAIL_TEMPLATES = {
    Notification.NotificationType.APPOINTMENT_CONFIRMED: "emails/appointment_confirmation.html",
    Notification.NotificationType.APPOINTMENT_REMINDER: "emails/appointment_reminder.html",
    Notification.NotificationType.APPOINTMENT_CANCELLED: "emails/appointment_cancelled.html",
    Notification.NotificationType.PROFESSIONAL_VALIDATED: "emails/professional_validated.html",
}


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_email_notification(notification_id):
    notification = Notification.objects.select_related("recipient").get(id=notification_id)
    preference = getattr(notification.recipient, "notification_preference", None)
    if preference and not preference.email_appointment_reminders and "REMINDER" in notification.notification_type:
        return

    template = EMAIL_TEMPLATES.get(notification.notification_type, "emails/system_notification.html")
    html_body = render_to_string(
        template,
        {"notification": notification, "recipient": notification.recipient, "SITE_URL": settings.SITE_URL},
    )

    log = NotificationDeliveryLog.objects.create(
        notification=notification,
        channel=NotificationDeliveryLog.Channel.EMAIL,
        recipient_address=notification.recipient.email,
    )
    try:
        send_mail(
            subject=notification.title,
            message=strip_tags(html_body),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[notification.recipient.email],
            html_message=html_body,
            fail_silently=False,
        )
    except Exception as exc:
        log.status = NotificationDeliveryLog.Status.FAILED
        log.provider_response = {"error": str(exc)}
        log.save(update_fields=["status", "provider_response"])
        raise
    else:
        log.status = NotificationDeliveryLog.Status.SENT
        log.sent_at = timezone.now()
        log.save(update_fields=["status", "sent_at"])


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_sms_notification(notification_id):
    notification = Notification.objects.select_related("recipient").get(id=notification_id)
    preference = getattr(notification.recipient, "notification_preference", None)
    if preference and not preference.sms_appointment_reminders:
        return
    phone = str(notification.recipient.phone_number) if notification.recipient.phone_number else ""
    if not phone:
        return

    log = NotificationDeliveryLog.objects.create(
        notification=notification, channel=NotificationDeliveryLog.Channel.SMS, recipient_address=phone
    )
    result = get_sms_provider().send(to=phone, message=f"{notification.title} — {notification.body}")
    log.status = NotificationDeliveryLog.Status.SENT if result.success else NotificationDeliveryLog.Status.FAILED
    log.provider_response = result.raw_response or {"error": result.error}
    log.sent_at = timezone.now() if result.success else None
    log.save(update_fields=["status", "provider_response", "sent_at"])


@shared_task
def dispatch_due_scheduled_notifications():
    from .services import dispatch_scheduled_notification

    due = ScheduledNotification.objects.filter(sent_at__isnull=True, scheduled_at__lte=timezone.now())
    for scheduled_notification in due:
        dispatch_scheduled_notification(scheduled_notification)
