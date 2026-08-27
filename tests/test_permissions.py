import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.appointments.services import book_appointment, get_available_slots


@pytest.mark.django_db
class TestAppointmentIsolation:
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

    def test_patient_cannot_view_another_patients_appointment(
        self, client, patient_user, another_patient_user, professional_user
    ):
        appointment = self._book(patient_user, professional_user)
        client.force_login(another_patient_user)
        response = client.get(reverse("appointments:appointment_detail", args=[appointment.pk]))
        assert response.status_code == 404

    def test_anonymous_user_redirected_to_login(self, client, patient_user, professional_user):
        appointment = self._book(patient_user, professional_user)
        response = client.get(reverse("appointments:appointment_detail", args=[appointment.pk]))
        assert response.status_code == 302
        assert "/comptes/connexion/" in response.url

    def test_professional_cannot_access_patient_only_booking_wizard(self, client, professional_user):
        client.force_login(professional_user)
        response = client.get(reverse("appointments:booking_wizard"))
        assert response.status_code == 403

    def test_clinic_admin_cannot_access_professional_space(self, client, clinic_admin_user):
        client.force_login(clinic_admin_user)
        response = client.get(reverse("professionals:availability_manage"))
        assert response.status_code == 403


@pytest.mark.django_db
class TestMedicalRecordIsolation:
    def test_patient_cannot_see_another_patients_medical_record(self, client, patient_user, another_patient_user):
        from apps.patients.models import MedicalRecordEntry

        MedicalRecordEntry.objects.create(
            patient=patient_user.patient_profile,
            title="Note confidentielle",
            entry_type=MedicalRecordEntry.EntryType.CONSULTATION_NOTE,
        )
        client.force_login(another_patient_user)
        response = client.get(reverse("patients:medical_record"))
        assert response.status_code == 200
        assert b"Note confidentielle" not in response.content
