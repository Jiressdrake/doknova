from django.contrib import admin

from apps.core.admin_site import doknova_admin_site

from .models import Clinic, ClinicMember, ClinicSchedule, ClinicService


class ClinicMemberInline(admin.TabularInline):
    model = ClinicMember
    extra = 0


class ClinicScheduleInline(admin.TabularInline):
    model = ClinicSchedule
    extra = 0


class ClinicServiceInline(admin.TabularInline):
    model = ClinicService
    extra = 0


@admin.register(Clinic, site=doknova_admin_site)
class ClinicAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "owner", "is_active", "created_at")
    list_filter = ("is_active", "city")
    search_fields = ("name", "owner__email")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ClinicMemberInline, ClinicScheduleInline, ClinicServiceInline]


@admin.register(ClinicMember, site=doknova_admin_site)
class ClinicMemberAdmin(admin.ModelAdmin):
    list_display = ("user", "clinic", "internal_role", "is_active")
    list_filter = ("internal_role", "is_active")
    search_fields = ("user__email", "clinic__name")
