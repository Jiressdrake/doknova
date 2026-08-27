from datetime import datetime, timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.audit import log_action
from apps.core.models import AuditLog
from apps.professionals.models import Availability, AvailabilityException

from .exceptions import InvalidStatusTransitionError, SlotUnavailableError
from .models import Appointment, AppointmentStatusHistory

ALLOWED_TRANSITIONS = {
    Appointment.Status.PENDING: {Appointment.Status.CONFIRMED, Appointment.Status.CANCELLED},
    Appointment.Status.CONFIRMED: {
        Appointment.Status.CANCELLED,
        Appointment.Status.COMPLETED,
        Appointment.Status.NO_SHOW,
    },
    Appointment.Status.CANCELLED: set(),
    Appointment.Status.COMPLETED: set(),
    Appointment.Status.NO_SHOW: set(),
}


def _slots_cache_version(professional):
    """Compteur de version par praticien, utilisé pour invalider le cache de
    créneaux sans dépendre d'une suppression par motif (non portable entre
    backends de cache — django-redis le supporte, LocMemCache non)."""
    version_key = f"slots_version:{professional.user_id}"
    version = cache.get(version_key)
    if version is None:
        version = 1
        cache.set(version_key, version, None)
    return version


def _slots_cache_key(professional, date_from, date_to):
    version = _slots_cache_version(professional)
    return f"slots:{professional.user_id}:v{version}:{date_from.isoformat()}:{date_to.isoformat()}"


def get_available_slots(professional, date_from, date_to):
    """Génère dynamiquement les créneaux disponibles d'un professionnel sur
    une plage de dates, à partir de ses Availability/AvailabilityException et
    des Appointment déjà actifs. Résultat mis en cache Redis."""
    cache_key = _slots_cache_key(professional, date_from, date_to)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    current_tz = timezone.get_current_timezone()
    now = timezone.now()
    min_notice = timedelta(minutes=settings.APPOINTMENT_MIN_BOOKING_NOTICE_MINUTES)

    availabilities = list(Availability.objects.filter(professional=professional, is_active=True))
    exceptions = {
        exc.date: exc
        for exc in AvailabilityException.objects.filter(professional=professional, date__range=(date_from, date_to))
    }
    existing_appointments = list(
        Appointment.objects.filter(
            professional=professional,
            status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
            start_at__date__range=(date_from, date_to),
        ).values_list("start_at", "end_at")
    )

    slots = []
    current_date = date_from
    while current_date <= date_to:
        exception = exceptions.get(current_date)
        if exception and exception.is_unavailable:
            current_date += timedelta(days=1)
            continue

        day_availabilities = [
            a
            for a in availabilities
            if a.weekday == current_date.weekday()
            and (not a.valid_from or a.valid_from <= current_date)
            and (not a.valid_until or a.valid_until >= current_date)
        ]

        for availability in day_availabilities:
            start_time = availability.start_time
            end_time = availability.end_time
            if exception and not exception.is_unavailable and exception.start_time and exception.end_time:
                start_time = exception.start_time
                end_time = exception.end_time

            slot_start = timezone.make_aware(datetime.combine(current_date, start_time), current_tz)
            day_end = timezone.make_aware(datetime.combine(current_date, end_time), current_tz)
            duration = timedelta(minutes=availability.slot_duration_minutes)

            while slot_start + duration <= day_end:
                slot_end = slot_start + duration
                if slot_start >= now + min_notice:
                    overlaps = any(
                        slot_start < existing_end and slot_end > existing_start
                        for existing_start, existing_end in existing_appointments
                    )
                    if not overlaps:
                        slots.append((slot_start, slot_end))
                slot_start = slot_end

        current_date += timedelta(days=1)

    slots.sort(key=lambda s: s[0])
    cache.set(cache_key, slots, settings.AVAILABLE_SLOTS_CACHE_TTL_SECONDS)
    return slots


def invalidate_slots_cache(professional):
    version_key = f"slots_version:{professional.user_id}"
    try:
        cache.incr(version_key)
    except ValueError:
        cache.set(version_key, 2, None)


def book_appointment(
    patient,
    professional,
    start_at,
    end_at,
    location_type,
    reason_for_visit="",
    clinic=None,
    patient_city="",
    patient_quartier="",
    patient_latitude=None,
    patient_longitude=None,
):
    if location_type == Appointment.LocationType.TELECONSULTATION:
        from apps.subscriptions.services import has_feature as sub_has_feature

        if not sub_has_feature("teleconsultation", professional=professional):
            raise SlotUnavailableError(
                "Ce praticien ne dispose pas d'un abonnement actif incluant la téléconsultation."
            )

    try:
        with transaction.atomic():
            appointment = Appointment.objects.create(
                patient=patient,
                professional=professional,
                clinic=clinic,
                start_at=start_at,
                end_at=end_at,
                location_type=location_type,
                status=Appointment.Status.CONFIRMED,
                reason_for_visit=reason_for_visit,
                patient_city=patient_city,
                patient_quartier=patient_quartier,
                patient_latitude=patient_latitude,
                patient_longitude=patient_longitude,
                consultation_fee=professional.consultation_fee,
            )
    except IntegrityError as exc:
        raise SlotUnavailableError("Ce créneau vient d'être réservé par un autre patient.") from exc

    AppointmentStatusHistory.objects.create(
        appointment=appointment, from_status="", to_status=Appointment.Status.CONFIRMED
    )
    invalidate_slots_cache(professional)
    log_action(AuditLog.Action.BOOK_APPOINTMENT, actor=patient.user, target=appointment)

    if location_type == Appointment.LocationType.TELECONSULTATION:
        from apps.teleconsultation.services import create_teleconsultation_session

        create_teleconsultation_session(appointment)

    from apps.notifications.services import create_notification

    create_notification(
        recipient=patient.user,
        notification_type="APPOINTMENT_CONFIRMED",
        title="Rendez-vous confirmé",
        body=f"Votre rendez-vous avec {professional} est confirmé pour le {start_at:%d/%m/%Y à %H:%M}.",
        target=appointment,
    )
    create_notification(
        recipient=professional.user,
        notification_type="APPOINTMENT_CONFIRMED",
        title="Nouveau rendez-vous",
        body=f"Nouveau rendez-vous avec {patient} le {start_at:%d/%m/%Y à %H:%M}.",
        target=appointment,
    )
    return appointment


def transition_to(appointment, new_status, actor=None, note=""):
    allowed = ALLOWED_TRANSITIONS.get(appointment.status, set())
    if new_status not in allowed:
        raise InvalidStatusTransitionError(f"Transition {appointment.status} → {new_status} non autorisée.")

    old_status = appointment.status
    update_fields = ["status"]
    appointment.status = new_status
    if new_status == Appointment.Status.CANCELLED:
        appointment.cancelled_by = actor
        update_fields.append("cancelled_by")
    appointment.save(update_fields=update_fields)

    AppointmentStatusHistory.objects.create(
        appointment=appointment, from_status=old_status, to_status=new_status, changed_by=actor, note=note
    )
    invalidate_slots_cache(appointment.professional)

    action = AuditLog.Action.CANCEL_APPOINTMENT if new_status == Appointment.Status.CANCELLED else AuditLog.Action.OTHER
    log_action(action, actor=actor, target=appointment, metadata={"from": old_status, "to": new_status})

    if new_status == Appointment.Status.CANCELLED:
        from apps.notifications.services import create_notification

        other_party = (
            appointment.professional.user if actor == appointment.patient.user else appointment.patient.user
        )
        create_notification(
            recipient=other_party,
            notification_type="APPOINTMENT_CANCELLED",
            title="Rendez-vous annulé",
            body=f"Le rendez-vous du {appointment.start_at:%d/%m/%Y à %H:%M} a été annulé.",
            target=appointment,
        )
    return appointment


def cancel_appointment(appointment, actor, reason=""):
    appointment.cancellation_reason = reason
    appointment.save(update_fields=["cancellation_reason"])
    return transition_to(appointment, Appointment.Status.CANCELLED, actor=actor, note=reason)
