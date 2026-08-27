from django.urls import path

from . import views

app_name = "subscriptions"

urlpatterns = [
    path("tarifs/", views.PricingPageView.as_view(), name="pricing"),
    path("abonnement/", views.SubscriptionChooseView.as_view(), name="choose"),
    path("abonnement/payer/", views.SubscriptionCheckoutView.as_view(), name="checkout"),
    path("abonnement/annuler/", views.SubscriptionCancelView.as_view(), name="cancel"),
    path("abonnement/factures/<uuid:pk>/", views.SubscriptionInvoiceDetailView.as_view(), name="invoice_detail"),
]
