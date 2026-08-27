import datetime

import pytest
from django.core import mail
from django.utils import timezone

from apps.appointments.exceptions import InvalidStatusTransitionError, SlotUnavailableError
from apps.appointments.models import Appointment
from apps.appointments.services import (
    book_appointment,
    cancel_appointment,
    get_available_slots,
    transition_to,
)


@pytest.mark.django_db
class TestGetAvailableSlots:
    def test_returns_slots_within_availability_window(self, professional_user):
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        profile = professional_user.professional_profile
        slots = get_available_slots(profile, tomorrow, tomorrow)

        weekday_has_availability = profile.availabilities.filter(weekday=tomorrow.weekday()).exists()
        if weekday_has_availability:
            assert len(slots) > 0
            first_start, first_end = slots[0]
            assert (first_end - first_start) == datetime.timedelta(minutes=30)

    def test_booked_slot_excluded_from_availability(self, patient_user, professional_user):
        profile = professional_user.professional_profile
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        slots_before = get_available_slots(profile, tomorrow, tomorrow)
        assert len(slots_before) > 0
        start_at, end_at = slots_before[0]

        book_appointment(
            patient=patient_user.patient_profile,
            professional=profile,
            start_at=start_at,
            end_at=end_at,
            location_type=Appointment.LocationType.IN_PERSON,
        )

        slots_after = get_available_slots(profile, tomorrow, tomorrow)
        assert start_at not in [s for s, _ in slots_after]


@pytest.mark.django_db
class TestBookAppointment:
    def test_book_appointment_creates_confirmed_appointment_and_sends_notifications(
        self, patient_user, professional_user
    ):
        profile = professional_user.professional_profile
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        start_at, end_at = get_available_slots(profile, tomorrow, tomorrow)[0]

        appointment = book_appointment(
            patient=patient_user.patient_profile,
            professional=profile,
            start_at=start_at,
            end_at=end_at,
            location_type=Appointment.LocationType.IN_PERSON,
            reason_for_visit="Bilan annuel",
        )

        assert appointment.status == Appointment.Status.CONFIRMED
        assert appointment.consultation_fee == profile.consultation_fee
        assert appointment.status_history.count() == 1
        assert len(mail.outbox) >= 1

    def test_double_booking_raises_slot_unavailable(self, patient_user, another_patient_user, professional_user):
        profile = professional_user.professional_profile
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        start_at, end_at = get_available_slots(profile, tomorrow, tomorrow)[0]

        book_appointment(
            patient=patient_user.patient_profile,
            professional=profile,
            start_at=start_at,
            end_at=end_at,
            location_type=Appointment.LocationType.IN_PERSON,
        )

        with pytest.raises(SlotUnavailableError):
            book_appointment(
                patient=another_patient_user.patient_profile,
                professional=profile,
                start_at=start_at,
                end_at=end_at,
                location_type=Appointment.LocationType.IN_PERSON,
            )

    def test_teleconsultation_booking_creates_session(self, patient_user, professional_user):
        profile = professional_user.professional_profile
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        start_at, end_at = get_available_slots(profile, tomorrow, tomorrow)[0]

        appointment = book_appointment(
            patient=patient_user.patient_profile,
            professional=profile,
            start_at=start_at,
            end_at=end_at,
            location_type=Appointment.LocationType.TELECONSULTATION,
        )

        assert hasattr(appointment, "teleconsultation_session")


@pytest.mark.django_db
class TestTransitionTo:
    def _book(self, patient_user, professional_user):
        profile = professional_user.professional_profile
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        start_at, end_at = get_available_slots(profile, tomorrow, tomorrow)[0]
        return book_appointment(
            patient=patient_user.patient_profile,
            professional=profile,
            start_at=start_at,
            end_at=end_at,
            location_type=Appointment.LocationType.IN_PERSON,
        )

    def test_valid_transition_confirmed_to_completed(self, patient_user, professional_user):
        appointment = self._book(patient_user, professional_user)
        transition_to(appointment, Appointment.Status.COMPLETED, actor=professional_user)
        appointment.refresh_from_db()
        assert appointment.status == Appointment.Status.COMPLETED

    def test_invalid_transition_raises(self, patient_user, professional_user):
        appointment = self._book(patient_user, professional_user)
        transition_to(appointment, Appointment.Status.COMPLETED, actor=professional_user)
        with pytest.raises(InvalidStatusTransitionError):
            transition_to(appointment, Appointment.Status.CONFIRMED, actor=professional_user)

    def test_cancel_appointment_frees_the_slot(self, patient_user, another_patient_user, professional_user):
        appointment = self._book(patient_user, professional_user)
        cancel_appointment(appointment, actor=patient_user, reason="Empêchement")
        appointment.refresh_from_db()
        assert appointment.status == Appointment.Status.CANCELLED

        rebooked = book_appointment(
            patient=another_patient_user.patient_profile,
            professional=professional_user.professional_profile,
            start_at=appointment.start_at,
            end_at=appointment.end_at,
            location_type=Appointment.LocationType.IN_PERSON,
        )
        assert rebooked.status == Appointment.Status.CONFIRMED
