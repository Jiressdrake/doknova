from datetime import datetime

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.appointments.exceptions import InvalidStatusTransitionError, SlotUnavailableError
from apps.appointments.models import Appointment
from apps.appointments.services import book_appointment, cancel_appointment, get_available_slots
from apps.clinics.models import Clinic
from apps.notifications.models import Notification
from apps.notifications.services import mark_read
from apps.professionals.models import ProfessionalProfile
from apps.professionals.services import search_professionals

from .serializers import (
    AppointmentSerializer,
    ClinicSerializer,
    NotificationSerializer,
    ProfessionalProfileSerializer,
    UserSerializer,
)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class ProfessionalViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ProfessionalProfileSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [filters.SearchFilter]
    search_fields = ["user__first_name", "user__last_name", "specialties__name"]
    lookup_field = "slug"

    def get_queryset(self):
        return search_professionals(
            query=self.request.query_params.get("q", ""),
            specialty_slug=self.request.query_params.get("specialite", ""),
            city=self.request.query_params.get("ville", ""),
        )


class ClinicViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Clinic.objects.filter(is_active=True)
    serializer_class = ClinicSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = "slug"


class AppointmentViewSet(viewsets.ModelViewSet):
    serializer_class = AppointmentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["status", "location_type"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        queryset = Appointment.objects.select_related("patient__user", "professional__user")
        if user.role == User.Role.PATIENT:
            return queryset.filter(patient=user.patient_profile)
        if user.role == User.Role.PROFESSIONAL:
            return queryset.filter(professional=user.professional_profile)
        return queryset.none()

    def create(self, request, *args, **kwargs):
        if request.user.role != User.Role.PATIENT:
            return Response({"detail": "Seuls les patients peuvent réserver un rendez-vous."}, status=403)

        professional = ProfessionalProfile.objects.get(pk=request.data["professional"])
        start_at = datetime.fromisoformat(request.data["start_at"])
        end_at = datetime.fromisoformat(request.data["end_at"])
        try:
            appointment = book_appointment(
                patient=request.user.patient_profile,
                professional=professional,
                start_at=start_at,
                end_at=end_at,
                location_type=request.data.get("location_type", Appointment.LocationType.IN_PERSON),
                reason_for_visit=request.data.get("reason_for_visit", ""),
                clinic=professional.clinic,
            )
        except SlotUnavailableError as exc:
            return Response({"detail": str(exc)}, status=409)

        return Response(self.get_serializer(appointment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        appointment = self.get_object()
        reason = request.data.get("cancellation_reason", "")
        try:
            cancel_appointment(appointment, actor=request.user, reason=reason)
        except InvalidStatusTransitionError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(self.get_serializer(appointment).data)


class AvailableSlotsView(APIView):
    def get(self, request, professional_id):
        professional = ProfessionalProfile.objects.get(
            pk=professional_id, validation_status=ProfessionalProfile.ValidationStatus.APPROVED
        )
        date_from = datetime.fromisoformat(request.query_params["date_from"]).date()
        date_to = datetime.fromisoformat(request.query_params["date_to"]).date()
        slots = get_available_slots(professional, date_from, date_to)
        return Response([{"start_at": s.isoformat(), "end_at": e.isoformat()} for s, e in slots])


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).order_by("-created_at")

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        mark_read(notification)
        return Response(self.get_serializer(notification).data)
