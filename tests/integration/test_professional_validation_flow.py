import pytest
from django.core import mail

from apps.professionals.models import ProfessionalProfile
from apps.professionals.services import approve_professional, reject_professional


@pytest.mark.django_db
class TestProfessionalValidationFlow:
    def test_new_professional_starts_pending(self, professional_user):
        profile = professional_user.professional_profile
        profile.validation_status = ProfessionalProfile.ValidationStatus.PENDING
        profile.save(update_fields=["validation_status"])
        assert not profile.is_approved

    def test_approve_professional_notifies_and_sets_approved(self, professional_user, platform_admin_user):
        profile = professional_user.professional_profile
        profile.validation_status = ProfessionalProfile.ValidationStatus.PENDING
        profile.save(update_fields=["validation_status"])
        mail.outbox.clear()

        approve_professional(profile, validated_by=platform_admin_user)
        profile.refresh_from_db()

        assert profile.validation_status == ProfessionalProfile.ValidationStatus.APPROVED
        assert profile.validated_by == platform_admin_user
        assert len(mail.outbox) == 1
        assert professional_user.notifications.filter(notification_type="PROFESSIONAL_VALIDATED").exists()

    def test_reject_professional_records_reason(self, professional_user, platform_admin_user):
        profile = professional_user.professional_profile
        reject_professional(profile, validated_by=platform_admin_user, reason="Numéro d'ordre invalide")
        profile.refresh_from_db()

        assert profile.validation_status == ProfessionalProfile.ValidationStatus.REJECTED
        assert profile.rejection_reason == "Numéro d'ordre invalide"
