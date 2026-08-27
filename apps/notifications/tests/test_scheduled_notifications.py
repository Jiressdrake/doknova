import pytest
from django.utils import timezone

from apps.notifications.models import Notification, ScheduledNotification
from apps.notifications.services import dispatch_scheduled_notification, resolve_audience_users


@pytest.mark.django_db
class TestScheduledNotificationDispatch:
    def test_dispatch_to_single_user_creates_one_notification(self, patient_user, platform_admin_user):
        scheduled = ScheduledNotification.objects.create(
            title="Test message",
            body="Corps du message.",
            audience=ScheduledNotification.Audience.SINGLE_USER,
            target_user=patient_user,
            scheduled_at=timezone.now(),
            created_by=platform_admin_user,
        )
        dispatch_scheduled_notification(scheduled)
        scheduled.refresh_from_db()
        assert scheduled.is_sent
        assert scheduled.recipient_count == 1
        assert Notification.objects.filter(recipient=patient_user, title="Test message").exists()

    def test_dispatch_to_all_patients_creates_notifications_for_each(
        self, patient_user, another_patient_user, platform_admin_user
    ):
        scheduled = ScheduledNotification.objects.create(
            title="Diffusion patients",
            body="Message pour tous les patients.",
            audience=ScheduledNotification.Audience.ALL_PATIENTS,
            scheduled_at=timezone.now(),
            created_by=platform_admin_user,
        )
        dispatch_scheduled_notification(scheduled)
        scheduled.refresh_from_db()
        assert scheduled.is_sent
        assert scheduled.recipient_count >= 2

    def test_dispatch_is_idempotent(self, patient_user, platform_admin_user):
        scheduled = ScheduledNotification.objects.create(
            title="Idempotence",
            body="Ne doit être envoyé qu'une fois.",
            audience=ScheduledNotification.Audience.SINGLE_USER,
            target_user=patient_user,
            scheduled_at=timezone.now(),
            created_by=platform_admin_user,
        )
        dispatch_scheduled_notification(scheduled)
        dispatch_scheduled_notification(scheduled)
        assert Notification.objects.filter(recipient=patient_user, title="Idempotence").count() == 1

    def test_resolve_audience_users_all_users(self, patient_user, professional_user, platform_admin_user):
        scheduled = ScheduledNotification(
            audience=ScheduledNotification.Audience.ALL_USERS,
        )
        users = resolve_audience_users(scheduled)
        emails = {u.email for u in users}
        assert patient_user.email in emails
