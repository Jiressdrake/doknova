from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from .models import Appointment


def _send_reminder(appointment, horizon_label):
    from apps.notifications.services import create_notification
    from apps.subscriptions.services import has_feature as sub_has_feature

    has_sms = sub_has_feature("sms_reminders", professional=appointment.professional)

    create_notification(
        recipient=appointment.patient.user,
        notification_type="APPOINTMENT_REMINDER",
        title="Rappel de rendez-vous",
        body=(
            f"Rappel : vous avez rendez-vous avec {appointment.professional} {horizon_label}, "
            f"le {appointment.start_at:%d/%m/%Y à %H:%M}."
        ),
        target=appointment,
        send_sms=has_sms,
    )


@shared_task
def send_due_reminders_24h():
    now = timezone.now()
    window = timedelta(minutes=settings.APPOINTMENT_REMINDER_24H_WINDOW_MINUTES)
    target = now + timedelta(hours=24)
    appointments = Appointment.objects.filter(
        status=Appointment.Status.CONFIRMED,
        reminder_24h_sent=False,
        start_at__range=(target - window, target + window),
    ).select_related("patient__user", "professional__user")
    for appointment in appointments:
        _send_reminder(appointment, "demain")
        appointment.reminder_24h_sent = True
        appointment.save(update_fields=["reminder_24h_sent"])


@shared_task
def send_due_reminders_1h():
    now = timezone.now()
    window = timedelta(minutes=settings.APPOINTMENT_REMINDER_1H_WINDOW_MINUTES)
    target = now + timedelta(hours=1)
    appointments = Appointment.objects.filter(
        status=Appointment.Status.CONFIRMED,
        reminder_1h_sent=False,
        start_at__range=(target - window, target + window),
    ).select_related("patient__user", "professional__user")
    for appointment in appointments:
        _send_reminder(appointment, "dans 1 heure")
        appointment.reminder_1h_sent = True
        appointment.save(update_fields=["reminder_1h_sent"])


@shared_task
def mark_no_shows():
    from .services import transition_to

    cutoff = timezone.now() - timedelta(minutes=30)
    appointments = Appointment.objects.filter(status=Appointment.Status.CONFIRMED, end_at__lt=cutoff)
    for appointment in appointments:
        transition_to(appointment, Appointment.Status.NO_SHOW, note="Marqué automatiquement par le système.")


@shared_task
def cleanup_expired_pending_appointments():
    from .services import transition_to

    cutoff = timezone.now() - timedelta(minutes=settings.APPOINTMENT_PENDING_TIMEOUT_MINUTES)
    appointments = Appointment.objects.filter(status=Appointment.Status.PENDING, created_at__lt=cutoff)
    for appointment in appointments:
        transition_to(appointment, Appointment.Status.CANCELLED, note="Expiré : non confirmé à temps.")
