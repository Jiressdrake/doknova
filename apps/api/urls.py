from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView

from . import views
from apps.subscriptions.api import (
    SubscriptionInvoiceViewSet,
    SubscriptionPlanViewSet,
    SubscriptionViewSet,
)

app_name = "api"

router = DefaultRouter()
router.register("professionals", views.ProfessionalViewSet, basename="professional")
router.register("clinics", views.ClinicViewSet, basename="clinic")
router.register("appointments", views.AppointmentViewSet, basename="appointment")
router.register("notifications", views.NotificationViewSet, basename="notification")
router.register("subscription-plans", SubscriptionPlanViewSet, basename="subscription-plan")
router.register("subscriptions", SubscriptionViewSet, basename="subscription")
router.register("subscription-invoices", SubscriptionInvoiceViewSet, basename="subscription-invoice")

urlpatterns = [
    path("auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/token/verify/", TokenVerifyView.as_view(), name="token_verify"),
    path("accounts/me/", views.MeView.as_view(), name="me"),
    path(
        "availabilities/<uuid:professional_id>/slots/",
        views.AvailableSlotsView.as_view(),
        name="available_slots",
    ),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="api:schema"), name="docs"),
    path("", include(router.urls)),
]
