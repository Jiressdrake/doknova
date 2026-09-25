from django.contrib import admin
from django.db.models import Count

from apps.core.admin_site import doknova_admin_site

from .models import (
    Availability,
    AvailabilityException,
    ProfessionalProfile,
    Specialty,
    SpecialtyCategory,
)
from .services import approve_professional, reject_professional


class SpecialtyInline(admin.TabularInline):
    model = Specialty
    extra = 0
    fields = ("name", "icon", "sort_order")
    show_change_link = True


@admin.register(SpecialtyCategory, site=doknova_admin_site)
class SpecialtyCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "sort_order", "specialty_count")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)
    ordering = ("sort_order", "name")
    inlines = [SpecialtyInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_specialty_count=Count("specialties"))

    @admin.display(description="Spécialités", ordering="_specialty_count")
    def specialty_count(self, obj):
        return obj._specialty_count


@admin.register(Specialty, site=doknova_admin_site)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "slug", "sort_order")
    list_filter = ("category",)
    list_select_related = ("category",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)
    autocomplete_fields = ("category",)


class AvailabilityInline(admin.TabularInline):
    model = Availability
    extra = 0


@admin.register(ProfessionalProfile, site=doknova_admin_site)
class ProfessionalProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "license_number", "validation_status", "consultation_fee", "clinic")
    list_filter = ("validation_status", "specialties", "accepts_teleconsultation")
    search_fields = ("user__email", "user__first_name", "user__last_name", "license_number")
    autocomplete_fields = ("specialties", "clinic")
    readonly_fields = ("validated_by", "validated_at", "slug")
    inlines = [AvailabilityInline]
    actions = ["approve_selected", "reject_selected"]

    @admin.action(description="Valider les professionnels sélectionnés")
    def approve_selected(self, request, queryset):
        for profile in queryset:
            approve_professional(profile, validated_by=request.user)
        self.message_user(request, f"{queryset.count()} professionnel(s) validé(s).")

    @admin.action(description="Rejeter les professionnels sélectionnés")
    def reject_selected(self, request, queryset):
        for profile in queryset:
            reject_professional(profile, validated_by=request.user, reason="Dossier non conforme.")
        self.message_user(request, f"{queryset.count()} professionnel(s) rejeté(s).")


@admin.register(Availability, site=doknova_admin_site)
class AvailabilityAdmin(admin.ModelAdmin):
    list_display = ("professional", "weekday", "start_time", "end_time", "location_type", "is_active")
    list_filter = ("weekday", "location_type", "is_active")
    search_fields = ("professional__user__email",)


@admin.register(AvailabilityException, site=doknova_admin_site)
class AvailabilityExceptionAdmin(admin.ModelAdmin):
    list_display = ("professional", "date", "is_unavailable")
    list_filter = ("is_unavailable",)
    search_fields = ("professional__user__email",)
