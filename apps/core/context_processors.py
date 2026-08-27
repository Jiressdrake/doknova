from django.conf import settings


def platform_context(request):
    context = {
        "SITE_NAME": settings.SITE_NAME,
        "SITE_URL": settings.SITE_URL,
        "CONTACT_EMAIL": settings.CONTACT_EMAIL,
        "CONTACT_PHONE": settings.CONTACT_PHONE,
        "CONTACT_ADDRESS": settings.CONTACT_ADDRESS,
    }
    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        from apps.notifications.models import Notification

        context["unread_notifications_count"] = Notification.objects.filter(
            recipient=user, is_read=False
        ).count()
    if user and user.is_authenticated and (user.is_patient or user.is_professional):
        from apps.messaging.services import total_unread_count

        context["unread_messages_count"] = total_unread_count(user)
    return context
