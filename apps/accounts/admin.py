from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.core.admin_site import doknova_admin_site

from .models import EmailVerificationToken, LoginAttempt, PhoneOTP, User


@admin.register(User, site=doknova_admin_site)
class UserAdmin(BaseUserAdmin):
    ordering = ("-date_joined",)
    list_display = ("email", "get_full_name", "role", "is_active", "is_email_verified", "date_joined")
    list_filter = ("role", "is_active", "is_email_verified", "is_staff")
    search_fields = ("email", "first_name", "last_name")
    readonly_fields = ("date_joined", "last_login", "last_login_ip")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Informations personnelles", {
            "fields": ("first_name", "last_name", "phone_number", "date_of_birth", "avatar", "preferred_language")
        }),
        ("Rôle et statut", {
            "fields": ("role", "is_active", "is_staff", "is_superuser", "is_email_verified", "is_phone_verified")
        }),
        ("Permissions", {"fields": ("groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "last_login_ip", "date_joined")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "role", "password1", "password2"),
        }),
    )

    @admin.display(description="Nom complet")
    def get_full_name(self, obj):
        return obj.get_full_name() or "—"


@admin.register(LoginAttempt, site=doknova_admin_site)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ("email", "ip_address", "success", "created_at")
    list_filter = ("success", "created_at")
    search_fields = ("email", "ip_address")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(EmailVerificationToken, site=doknova_admin_site)
class EmailVerificationTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "expires_at", "is_used", "created_at")
    list_filter = ("is_used",)
    search_fields = ("user__email",)
    readonly_fields = ("token", "created_at")


@admin.register(PhoneOTP, site=doknova_admin_site)
class PhoneOTPAdmin(admin.ModelAdmin):
    list_display = ("user", "expires_at", "is_used", "created_at")
    list_filter = ("is_used",)
    search_fields = ("user__email",)
    readonly_fields = ("code", "created_at")
