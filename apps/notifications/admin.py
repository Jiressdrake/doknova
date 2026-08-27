from django.contrib import admin

from apps.core.admin_site import doknova_admin_site

from .models import Notification, NotificationDeliveryLog, NotificationPreference, ScheduledNotification


@admin.register(Notification, site=doknova_admin_site)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "recipient", "notification_type", "is_read", "created_at")
    list_filter = ("notification_type", "is_read")
    search_fields = ("recipient__email", "title")
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False


@admin.register(NotificationDeliveryLog, site=doknova_admin_site)
class NotificationDeliveryLogAdmin(admin.ModelAdmin):
    list_display = ("channel", "status", "recipient_address", "sent_at", "created_at")
    list_filter = ("channel", "status")
    search_fields = ("recipient_address",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ScheduledNotification, site=doknova_admin_site)
class ScheduledNotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "audience", "scheduled_at", "sent_at", "recipient_count", "created_by")
    list_filter = ("audience",)
    search_fields = ("title", "body")
    readonly_fields = ("sent_at", "recipient_count")


@admin.register(NotificationPreference, site=doknova_admin_site)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "email_appointment_reminders", "sms_appointment_reminders")
    search_fields = ("user__email",)
