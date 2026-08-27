from django.contrib import admin

from apps.core.admin_site import doknova_admin_site

from .models import Allergy, MedicalRecordEntry, PatientProfile


@admin.register(Allergy, site=doknova_admin_site)
class AllergyAdmin(admin.ModelAdmin):
    list_display = ("name", "severity")
    list_filter = ("severity",)
    search_fields = ("name",)


class MedicalRecordEntryInline(admin.TabularInline):
    model = MedicalRecordEntry
    extra = 0
    fields = ("entry_type", "title", "author", "is_confidential", "created_at")
    readonly_fields = ("created_at",)
    show_change_link = True


@admin.register(PatientProfile, site=doknova_admin_site)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "blood_type", "insurance_provider")
    list_filter = ("blood_type",)
    search_fields = ("user__email", "user__first_name", "user__last_name")
    autocomplete_fields = ("allergies",)
    inlines = [MedicalRecordEntryInline]

    def has_view_permission(self, request, obj=None):
        return request.user.is_authenticated and (
            request.user.is_superuser or request.user.role == "PLATFORM_ADMIN"
        )

    has_change_permission = has_view_permission
    has_module_permission = has_view_permission


@admin.register(MedicalRecordEntry, site=doknova_admin_site)
class MedicalRecordEntryAdmin(admin.ModelAdmin):
    list_display = ("patient", "entry_type", "title", "author", "created_at")
    list_filter = ("entry_type", "is_confidential")
    search_fields = ("title", "patient__user__email")
    date_hierarchy = "created_at"

    def has_view_permission(self, request, obj=None):
        return request.user.is_authenticated and (
            request.user.is_superuser or request.user.role == "PLATFORM_ADMIN"
        )

    has_change_permission = has_view_permission
    has_module_permission = has_view_permission
