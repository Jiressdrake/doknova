from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("webhooks/stub/", views.StubWebhookView.as_view(), name="webhook_stub"),
    path("webhooks/stripe/", views.StripeWebhookView.as_view(), name="webhook_stripe"),
]
