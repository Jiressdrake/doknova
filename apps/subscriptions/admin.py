from django.contrib import admin

from apps.core.admin_site import doknova_admin_site

from .models import Subscription, SubscriptionHistory, SubscriptionInvoice, SubscriptionPayment, SubscriptionPlan


class SubscriptionHistoryInline(admin.TabularInline):
    model = SubscriptionHistory
    extra = 0
    readonly_fields = ("changed_at", "from_status", "to_status", "changed_by", "note")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class SubscriptionInvoiceInline(admin.TabularInline):
    model = SubscriptionInvoice
    extra = 0
    readonly_fields = ("invoice_number", "amount", "currency", "status", "issued_at", "due_at")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(SubscriptionPlan, site=doknova_admin_site)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "target", "monthly_price", "annual_price", "currency", "is_active", "sort_order")
    list_filter = ("target", "is_active")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Subscription, site=doknova_admin_site)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("__str__", "plan", "status", "current_period_end", "days_remaining")
    list_filter = ("status", "plan__target")
    search_fields = ("professional__user__email", "clinic__name")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [SubscriptionHistoryInline, SubscriptionInvoiceInline]

    @admin.display(description="Jours restants")
    def days_remaining(self, obj):
        return obj.days_remaining


@admin.register(SubscriptionInvoice, site=doknova_admin_site)
class SubscriptionInvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "subscription", "amount", "currency", "status", "issued_at")
    list_filter = ("status", "currency")
    search_fields = ("invoice_number",)
    readonly_fields = ("invoice_number",)


@admin.register(SubscriptionPayment, site=doknova_admin_site)
class SubscriptionPaymentAdmin(admin.ModelAdmin):
    list_display = ("invoice", "provider", "amount", "status", "payment_method", "created_at")
    list_filter = ("provider", "status")
    readonly_fields = ("id", "raw_provider_payload")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
