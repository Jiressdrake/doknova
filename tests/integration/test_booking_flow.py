import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.appointments.services import get_available_slots


@pytest.mark.django_db
class TestBookingFlowIntegration:
    def test_full_booking_flow_search_to_confirmation(self, client, patient_user, professional_user):
        client.force_login(patient_user)

        # Étape 1 — recherche du praticien
        response = client.get(reverse("appointments:booking_wizard"), {"step": "specialty"})
        assert response.status_code == 200
        assert professional_user.get_full_name().encode() in response.content

        # Étape 2 — calendrier
        professional_id = professional_user.professional_profile.pk
        response = client.get(
            reverse("appointments:booking_wizard"), {"step": "calendar", "professional": professional_id}
        )
        assert response.status_code == 200

        # Étape 3 — créneaux disponibles
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        slots = get_available_slots(professional_user.professional_profile, tomorrow, tomorrow)
        assert slots, "Le professionnel de test doit avoir au moins un créneau disponible demain"
        slot_token = slots[0][0].strftime("%Y%m%dT%H%M")

        response = client.get(
            reverse("appointments:booking_wizard"),
            {"step": "slots", "professional": professional_id, "date": tomorrow.isoformat()},
        )
        assert response.status_code == 200

        # Étape 4 — confirmation
        response = client.get(
            reverse("appointments:booking_wizard"),
            {"step": "confirm", "professional": professional_id, "slot": slot_token},
        )
        assert response.status_code == 200

        # Étape 5 — soumission
        response = client.post(
            reverse("appointments:booking_wizard"),
            {
                "professional": professional_id,
                "slot": slot_token,
                "location_type": Appointment.LocationType.IN_PERSON,
                "reason_for_visit": "Consultation de suivi",
            },
        )
        assert response.status_code == 302

        appointment = Appointment.objects.get(patient=patient_user.patient_profile)
        assert appointment.status == Appointment.Status.CONFIRMED
        assert appointment.reason_for_visit == "Consultation de suivi"

        # Étape 6 — annulation
        response = client.post(reverse("appointments:appointment_cancel", args=[appointment.pk]))
        assert response.status_code == 302
        appointment.refresh_from_db()
        assert appointment.status == Appointment.Status.CANCELLED
