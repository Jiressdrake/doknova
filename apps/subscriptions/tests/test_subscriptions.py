import pytest
from django.utils import timezone

from apps.subscriptions.constants import FALLBACK_FEATURES, TRIAL_DURATION_DAYS
from apps.subscriptions.models import Subscription, SubscriptionPlan
from apps.subscriptions.services import (
    cancel_subscription,
    create_trial_subscription,
    expire_subscription,
    get_active_subscription,
    has_feature,
)


@pytest.fixture
def professional_plan(db):
    plan, _ = SubscriptionPlan.objects.get_or_create(
        slug="professional-pro",
        defaults={
            "target": "PROFESSIONAL",
            "name": "Professional",
            "description": "Test plan",
            "monthly_price": 15000,
            "features": ["agenda", "appointments", "email_notifications", "availability_management", "sms_reminders", "teleconsultation", "advanced_stats"],
            "is_active": True,
            "sort_order": 2,
        },
    )
    return plan


@pytest.mark.django_db
class TestCreateTrialSubscription:
    def test_creates_trial_subscription_for_professional(self, professional_user, professional_plan):
        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        sub = create_trial_subscription(professional=profile)
        assert sub is not None
        assert sub.status == Subscription.Status.TRIAL
        assert sub.professional == profile

    def test_trial_lasts_14_days(self, professional_user, professional_plan):
        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        sub = create_trial_subscription(professional=profile)
        days = (sub.trial_end - timezone.now()).days
        assert days >= TRIAL_DURATION_DAYS - 1


@pytest.mark.django_db
class TestHasFeature:
    def test_active_trial_has_teleconsultation(self, professional_user, professional_plan):
        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        create_trial_subscription(professional=profile)
        assert has_feature("teleconsultation", professional=profile) is True

    def test_expired_subscription_loses_teleconsultation(self, professional_user, professional_plan):
        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        sub = create_trial_subscription(professional=profile)
        expire_subscription(sub)
        assert has_feature("teleconsultation", professional=profile) is False

    def test_fallback_features_always_available(self, professional_user, professional_plan):
        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        sub = create_trial_subscription(professional=profile)
        expire_subscription(sub)
        for feature in FALLBACK_FEATURES:
            assert has_feature(feature, professional=profile) is True

    def test_no_subscription_returns_only_fallback(self, professional_user):
        from apps.professionals.models import ProfessionalProfile

        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        profile = ProfessionalProfile.objects.get(pk=profile.pk)
        assert has_feature("teleconsultation", professional=profile) is False
        assert has_feature("agenda", professional=profile) is True

    def test_patient_not_affected_by_subscription(self, patient_user):
        assert has_feature("teleconsultation", professional=None, clinic=None) is False
        assert has_feature("agenda", professional=None, clinic=None) is True


@pytest.mark.django_db
class TestSubscriptionLifecycle:
    def test_cancel_marks_cancelled(self, professional_user, professional_plan):
        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        sub = create_trial_subscription(professional=profile)
        cancel_subscription(sub, actor=professional_user)
        sub.refresh_from_db()
        assert sub.status == Subscription.Status.CANCELLED

    def test_get_active_subscription_returns_trial(self, professional_user, professional_plan):
        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        sub = create_trial_subscription(professional=profile)
        active = get_active_subscription(professional=profile)
        assert active is not None
        assert active.pk == sub.pk

    def test_get_active_subscription_returns_none_when_expired(self, professional_user, professional_plan):
        profile = professional_user.professional_profile
        try:
            profile.subscription.delete()
        except Exception:
            pass
        sub = create_trial_subscription(professional=profile)
        expire_subscription(sub)
        active = get_active_subscription(professional=profile)
        assert active is None
