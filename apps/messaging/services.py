from django.core.exceptions import PermissionDenied
from django.db.models import F, Max
from django.utils import timezone

from .models import CallSession, Conversation, Message


def can_message(patient, professional):
    """Autorisé dès qu'un rendez-vous a été confirmé au moins une fois entre
    les deux — reste ouvert ensuite, y compris si ce rendez-vous est plus
    tard annulé ou marqué terminé (on vérifie l'historique des statuts, pas
    le statut courant, précisément pour ne jamais fermer rétroactivement
    l'accès une fois débloqué)."""
    from apps.appointments.models import Appointment, AppointmentStatusHistory

    return AppointmentStatusHistory.objects.filter(
        appointment__patient=patient,
        appointment__professional=professional,
        to_status=Appointment.Status.CONFIRMED,
    ).exists()


def get_or_create_conversation(patient, professional):
    if not can_message(patient, professional):
        raise PermissionDenied(
            "Un rendez-vous confirmé est nécessaire pour échanger avec ce praticien."
        )
    conversation, _ = Conversation.objects.get_or_create(patient=patient, professional=professional)
    return conversation


def conversations_for_user(user):
    if user.is_patient:
        return (
            Conversation.objects.filter(patient=user.patient_profile)
            .select_related("professional__user")
            .annotate(last_message_at=Max("messages__created_at"))
            .order_by(F("last_message_at").desc(nulls_last=True))
        )
    if user.is_professional:
        return (
            Conversation.objects.filter(professional=user.professional_profile)
            .select_related("patient__user")
            .annotate(last_message_at=Max("messages__created_at"))
            .order_by(F("last_message_at").desc(nulls_last=True))
        )
    return Conversation.objects.none()


def unread_count(conversation, user):
    return conversation.messages.exclude(sender=user).filter(read_at__isnull=True).count()


def total_unread_count(user):
    conversations = conversations_for_user(user)
    return Message.objects.filter(conversation__in=conversations, read_at__isnull=True).exclude(sender=user).count()


def mark_conversation_read(conversation, user):
    conversation.messages.exclude(sender=user).filter(read_at__isnull=True).update(read_at=timezone.now())


def send_message(conversation, sender, content):
    message = Message.objects.create(conversation=conversation, sender=sender, content=content)

    from apps.notifications.services import create_notification

    recipient = conversation.other_participant(sender)
    create_notification(
        recipient=recipient,
        notification_type="NEW_MESSAGE",
        title="Nouveau message",
        body=f"{sender.get_full_name() or sender.email} vous a envoyé un message.",
        target=conversation,
        send_sms=False,
    )
    return message


def start_call(conversation, initiator):
    return CallSession.objects.create(conversation=conversation, initiator=initiator)
