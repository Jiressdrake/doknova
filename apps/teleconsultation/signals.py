from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.appointments.models import Appointment

from .models import TeleconsultationSession


@receiver(post_save, sender=Appointment)
def sync_teleconsultation_session_status(sender, instance, **kwargs):
    if instance.status == Appointment.Status.CANCELLED:
        TeleconsultationSession.objects.filter(
            appointment=instance,
            status__in=[TeleconsultationSession.Status.SCHEDULED, TeleconsultationSession.Status.WAITING],
        ).update(status=TeleconsultationSession.Status.FAILED)
