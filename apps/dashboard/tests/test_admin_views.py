import pytest
from django.urls import reverse

from apps.professionals.models import ProfessionalProfile


@pytest.mark.django_db
class TestAdminAccessControl:
    def test_patient_cannot_access_admin_overview(self, client, patient_user):
        client.force_login(patient_user)
        response = client.get(reverse("dashboard:admin_overview"))
        assert response.status_code == 403

    def test_professional_cannot_access_admin_overview(self, client, professional_user):
        client.force_login(professional_user)
        response = client.get(reverse("dashboard:admin_overview"))
        assert response.status_code == 403

    def test_anonymous_redirected_to_login(self, client):
        response = client.get(reverse("dashboard:admin_overview"))
        assert response.status_code == 302
        assert "/comptes/connexion/" in response.url

    def test_platform_admin_can_access_all_admin_views(self, client, platform_admin_user):
        client.force_login(platform_admin_user)
        urls = [
            reverse("dashboard:admin_overview"),
            reverse("dashboard:admin_user_list"),
            reverse("dashboard:admin_professional_list"),
            reverse("dashboard:admin_appointment_calendar"),
            reverse("dashboard:admin_clinic_list"),
            reverse("dashboard:admin_notification_list"),
            reverse("dashboard:admin_audit_log"),
            reverse("dashboard:admin_system_info"),
        ]
        for url in urls:
            response = client.get(url)
            assert response.status_code == 200, f"{url} returned {response.status_code}"


@pytest.mark.django_db
class TestAdminUserActions:
    def test_suspend_user(self, client, platform_admin_user, patient_user):
        client.force_login(platform_admin_user)
        assert patient_user.is_active is True
        response = client.post(reverse("dashboard:admin_user_suspend", args=[patient_user.pk]))
        assert response.status_code == 302
        patient_user.refresh_from_db()
        assert patient_user.is_active is False

    def test_activate_user(self, client, platform_admin_user, patient_user):
        patient_user.is_active = False
        patient_user.save(update_fields=["is_active"])
        client.force_login(platform_admin_user)
        client.post(reverse("dashboard:admin_user_activate", args=[patient_user.pk]))
        patient_user.refresh_from_db()
        assert patient_user.is_active is True

    def test_cannot_suspend_self(self, client, platform_admin_user):
        client.force_login(platform_admin_user)
        response = client.post(reverse("dashboard:admin_user_suspend", args=[platform_admin_user.pk]))
        assert response.status_code == 302
        platform_admin_user.refresh_from_db()
        assert platform_admin_user.is_active is True


@pytest.mark.django_db
class TestAdminProfessionalValidation:
    def _pending_profile(self, professional_user):
        profile = professional_user.professional_profile
        profile.validation_status = ProfessionalProfile.ValidationStatus.PENDING
        profile.save(update_fields=["validation_status"])
        return profile

    def test_approve_professional_via_admin_view(self, client, platform_admin_user, professional_user):
        profile = self._pending_profile(professional_user)
        client.force_login(platform_admin_user)
        client.post(reverse("dashboard:admin_professional_approve", args=[profile.pk]))
        profile.refresh_from_db()
        assert profile.validation_status == ProfessionalProfile.ValidationStatus.APPROVED

    def test_reject_professional_via_admin_view(self, client, platform_admin_user, professional_user):
        profile = self._pending_profile(professional_user)
        client.force_login(platform_admin_user)
        client.post(
            reverse("dashboard:admin_professional_reject", args=[profile.pk]),
            {"reason": "Numéro d'ordre invalide."},
        )
        profile.refresh_from_db()
        assert profile.validation_status == ProfessionalProfile.ValidationStatus.REJECTED
        assert profile.rejection_reason == "Numéro d'ordre invalide."


@pytest.mark.django_db
class TestAdminDashboardRedirect:
    def test_platform_admin_redirected_to_admin_overview(self, client, platform_admin_user):
        client.force_login(platform_admin_user)
        response = client.get(reverse("dashboard:redirect"))
        assert response.status_code == 302
        assert reverse("dashboard:admin_overview") in response.url
