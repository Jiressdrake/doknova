from django.contrib import admin

from apps.core.admin_site import doknova_admin_site

from .models import Appointment, AppointmentStatusHistory


class AppointmentStatusHistoryInline(admin.TabularInline):
    model = AppointmentStatusHistory
    extra = 0
    readonly_fields = ("from_status", "to_status", "changed_by", "changed_at", "note")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Appointment, site=doknova_admin_site)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("patient", "professional", "start_at", "status", "location_type")
    list_filter = ("status", "location_type")
    search_fields = ("patient__user__email", "professional__user__email")
    date_hierarchy = "start_at"
    readonly_fields = ("created_at", "updated_at", "reminder_24h_sent", "reminder_1h_sent")
    inlines = [AppointmentStatusHistoryInline]
