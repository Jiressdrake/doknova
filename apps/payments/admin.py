from django.contrib import admin

from apps.core.admin_site import doknova_admin_site

from .models import Invoice, Payment
from .services import get_payment_provider


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ("provider", "provider_transaction_id", "amount", "status", "payment_method", "created_at")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Invoice, site=doknova_admin_site)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "patient", "amount", "currency", "status", "issued_at")
    list_filter = ("status", "currency")
    search_fields = ("invoice_number", "patient__user__email")
    readonly_fields = ("invoice_number",)
    inlines = [PaymentInline]


@admin.register(Payment, site=doknova_admin_site)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("invoice", "provider", "amount", "status", "payment_method", "created_at")
    list_filter = ("provider", "status", "payment_method")
    search_fields = ("invoice__invoice_number", "provider_transaction_id")
    readonly_fields = (
        "invoice",
        "provider",
        "provider_transaction_id",
        "amount",
        "payment_method",
        "raw_provider_payload",
    )
    actions = ["refund_selected"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.action(description="Rembourser les paiements sélectionnés")
    def refund_selected(self, request, queryset):
        provider = get_payment_provider()
        refunded = 0
        for payment in queryset.filter(status=Payment.Status.SUCCEEDED):
            result = provider.refund(payment)
            if result.success:
                payment.status = Payment.Status.REFUNDED
                payment.save(update_fields=["status"])
                refunded += 1
        self.message_user(request, f"{refunded} paiement(s) remboursé(s).")
