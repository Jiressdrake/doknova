import datetime

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.appointments.models import Appointment


@pytest.mark.django_db
class TestAppointmentConstraints:
    def _make_appointment(self, patient_user, professional_user, start_at, status=Appointment.Status.CONFIRMED):
        return Appointment.objects.create(
            patient=patient_user.patient_profile,
            professional=professional_user.professional_profile,
            start_at=start_at,
            end_at=start_at + datetime.timedelta(minutes=30),
            location_type=Appointment.LocationType.IN_PERSON,
            status=status,
            consultation_fee=professional_user.professional_profile.consultation_fee,
        )

    def test_cannot_double_book_same_professional_slot(self, patient_user, another_patient_user, professional_user):
        start_at = timezone.now() + datetime.timedelta(days=2)
        self._make_appointment(patient_user, professional_user, start_at)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                self._make_appointment(another_patient_user, professional_user, start_at)

    def test_cancelled_slot_can_be_rebooked(self, patient_user, another_patient_user, professional_user):
        start_at = timezone.now() + datetime.timedelta(days=2)
        self._make_appointment(patient_user, professional_user, start_at, status=Appointment.Status.CANCELLED)
        # Ne lève pas : la contrainte ne porte que sur les statuts actifs.
        self._make_appointment(another_patient_user, professional_user, start_at)

    def test_end_at_must_be_after_start_at(self, patient_user, professional_user):
        start_at = timezone.now() + datetime.timedelta(days=2)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Appointment.objects.create(
                    patient=patient_user.patient_profile,
                    professional=professional_user.professional_profile,
                    start_at=start_at,
                    end_at=start_at - datetime.timedelta(minutes=30),
                    location_type=Appointment.LocationType.IN_PERSON,
                    consultation_fee=10000,
                )
