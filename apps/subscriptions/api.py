from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User

from .models import Subscription, SubscriptionInvoice, SubscriptionPlan
from .services import cancel_subscription, get_active_subscription


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = [
            "slug", "target", "name", "description",
            "monthly_price", "annual_price", "currency",
            "features", "sort_order",
        ]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = SubscriptionPlanSerializer(read_only=True)
    days_remaining = serializers.IntegerField(read_only=True)
    is_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = Subscription
        fields = [
            "id", "plan", "status", "trial_end",
            "current_period_start", "current_period_end",
            "auto_renew", "days_remaining", "is_valid",
        ]
        read_only_fields = fields


class SubscriptionInvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionInvoice
        fields = [
            "id", "invoice_number", "amount", "currency", "status",
            "billing_period_start", "billing_period_end", "issued_at", "due_at",
        ]
        read_only_fields = fields


class SubscriptionPlanViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SubscriptionPlan.objects.filter(is_active=True).order_by("sort_order")
    serializer_class = SubscriptionPlanSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"


class SubscriptionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SubscriptionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == User.Role.PROFESSIONAL:
            try:
                return Subscription.objects.filter(professional=user.professional_profile)
            except Exception:
                return Subscription.objects.none()
        elif user.role == User.Role.CLINIC_ADMIN:
            clinic = user.owned_clinics.first()
            if clinic:
                return Subscription.objects.filter(clinic=clinic)
        return Subscription.objects.none()

    @action(detail=False, methods=["get"], url_path="current")
    def current(self, request):
        professional = None
        clinic = None
        if request.user.role == User.Role.PROFESSIONAL:
            try:
                professional = request.user.professional_profile
            except Exception:
                pass
        elif request.user.role == User.Role.CLINIC_ADMIN:
            clinic = request.user.owned_clinics.first()

        sub = get_active_subscription(professional=professional, clinic=clinic)
        if not sub:
            return Response({"detail": "Aucun abonnement actif."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(sub).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        sub = self.get_object()
        cancel_subscription(sub, actor=request.user)
        return Response({"status": "cancelled"})


class SubscriptionInvoiceViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SubscriptionInvoiceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == User.Role.PROFESSIONAL:
            try:
                return SubscriptionInvoice.objects.filter(subscription=user.professional_profile.subscription)
            except Exception:
                return SubscriptionInvoice.objects.none()
        elif user.role == User.Role.CLINIC_ADMIN:
            clinic = user.owned_clinics.first()
            if clinic:
                try:
                    return SubscriptionInvoice.objects.filter(subscription=clinic.subscription)
                except Exception:
                    pass
        return SubscriptionInvoice.objects.none()
