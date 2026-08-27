import datetime

import pytest
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from apps.appointments.models import Appointment, AppointmentStatusHistory
from apps.messaging.models import Conversation
from apps.messaging.services import (
    can_message,
    get_or_create_conversation,
    send_message,
    total_unread_count,
    unread_count,
)


def _create_confirmed_appointment(patient_user, professional_user):
    """Crée un RDV confirmé + l'entrée d'historique associée, à l'image de ce
    que fait apps.appointments.services.book_appointment en production —
    can_message() se base sur cet historique, pas sur le statut courant."""
    start = timezone.now() + datetime.timedelta(days=1)
    appointment = Appointment.objects.create(
        patient=patient_user.patient_profile,
        professional=professional_user.professional_profile,
        start_at=start,
        end_at=start + datetime.timedelta(minutes=30),
        location_type=Appointment.LocationType.IN_PERSON,
        status=Appointment.Status.CONFIRMED,
        consultation_fee=professional_user.professional_profile.consultation_fee,
    )
    AppointmentStatusHistory.objects.create(
        appointment=appointment, from_status="", to_status=Appointment.Status.CONFIRMED
    )
    return appointment


@pytest.mark.django_db
class TestCanMessage:
    def test_denied_without_confirmed_appointment(self, patient_user, professional_user):
        assert can_message(patient_user.patient_profile, professional_user.professional_profile) is False

    def test_allowed_with_confirmed_appointment(self, patient_user, professional_user):
        _create_confirmed_appointment(patient_user, professional_user)
        assert can_message(patient_user.patient_profile, professional_user.professional_profile) is True

    def test_denied_with_only_pending_appointment(self, patient_user, professional_user):
        start = timezone.now() + datetime.timedelta(days=1)
        Appointment.objects.create(
            patient=patient_user.patient_profile,
            professional=professional_user.professional_profile,
            start_at=start,
            end_at=start + datetime.timedelta(minutes=30),
            location_type=Appointment.LocationType.IN_PERSON,
            status=Appointment.Status.PENDING,
            consultation_fee=professional_user.professional_profile.consultation_fee,
        )
        assert can_message(patient_user.patient_profile, professional_user.professional_profile) is False

    def test_stays_allowed_after_appointment_cancelled(self, patient_user, professional_user):
        appointment = _create_confirmed_appointment(patient_user, professional_user)
        appointment.status = Appointment.Status.CANCELLED
        appointment.save(update_fields=["status"])
        # Une fois débloqué par un RDV confirmé, l'accès reste ouvert même si
        # ce RDV est ensuite annulé (décision produit : pas de fermeture rétroactive).
        assert can_message(patient_user.patient_profile, professional_user.professional_profile) is True


@pytest.mark.django_db
class TestGetOrCreateConversation:
    def test_raises_without_confirmed_appointment(self, patient_user, professional_user):
        with pytest.raises(PermissionDenied):
            get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)

    def test_creates_conversation_when_allowed(self, patient_user, professional_user):
        _create_confirmed_appointment(patient_user, professional_user)
        conversation = get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)
        assert conversation.patient == patient_user.patient_profile
        assert conversation.professional == professional_user.professional_profile

    def test_idempotent(self, patient_user, professional_user):
        _create_confirmed_appointment(patient_user, professional_user)
        c1 = get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)
        c2 = get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)
        assert c1.pk == c2.pk
        assert Conversation.objects.count() == 1


@pytest.mark.django_db
class TestIsParticipant:
    def test_patient_and_professional_are_participants(self, patient_user, professional_user):
        _create_confirmed_appointment(patient_user, professional_user)
        conversation = get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)
        assert conversation.is_participant(patient_user) is True
        assert conversation.is_participant(professional_user) is True

    def test_other_patient_is_not_a_participant(self, patient_user, professional_user, another_patient_user):
        _create_confirmed_appointment(patient_user, professional_user)
        conversation = get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)
        assert conversation.is_participant(another_patient_user) is False


@pytest.mark.django_db
class TestMessagesAndUnread:
    def test_send_message_creates_notification_and_message(self, patient_user, professional_user):
        _create_confirmed_appointment(patient_user, professional_user)
        conversation = get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)
        message = send_message(conversation, patient_user, "Bonjour docteur")
        assert message.content == "Bonjour docteur"
        assert conversation.messages.count() == 1

    def test_unread_count_excludes_own_messages(self, patient_user, professional_user):
        _create_confirmed_appointment(patient_user, professional_user)
        conversation = get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)
        send_message(conversation, patient_user, "Bonjour")
        assert unread_count(conversation, professional_user) == 1
        assert unread_count(conversation, patient_user) == 0

    def test_total_unread_count_across_conversations(self, patient_user, professional_user):
        _create_confirmed_appointment(patient_user, professional_user)
        conversation = get_or_create_conversation(patient_user.patient_profile, professional_user.professional_profile)
        send_message(conversation, patient_user, "Bonjour")
        send_message(conversation, patient_user, "Vous êtes là ?")
        assert total_unread_count(professional_user) == 2
        assert total_unread_count(patient_user) == 0
