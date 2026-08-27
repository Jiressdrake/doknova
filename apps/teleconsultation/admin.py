from django.contrib import admin

from apps.core.admin_site import doknova_admin_site

from .models import TeleconsultationDocument, TeleconsultationMessage, TeleconsultationSession


class TeleconsultationMessageInline(admin.TabularInline):
    model = TeleconsultationMessage
    extra = 0
    readonly_fields = ("sender", "content", "created_at")
    can_delete = False


@admin.register(TeleconsultationSession, site=doknova_admin_site)
class TeleconsultationSessionAdmin(admin.ModelAdmin):
    list_display = ("appointment", "status", "started_at", "ended_at")
    list_filter = ("status",)
    search_fields = ("appointment__patient__user__email", "appointment__professional__user__email")
    readonly_fields = ("room_token",)
    inlines = [TeleconsultationMessageInline]


@admin.register(TeleconsultationDocument, site=doknova_admin_site)
class TeleconsultationDocumentAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "session", "uploaded_by", "created_at")
    search_fields = ("original_filename",)
