from django.contrib import admin

from .admin_site import doknova_admin_site
from .models import AuditLog


@admin.register(AuditLog, site=doknova_admin_site)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "target_content_type", "ip_address")
    list_filter = ("action", "created_at")
    search_fields = ("actor__email", "ip_address", "target_object_id")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
