from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.core.permissions import RoleRequiredMixin
from apps.notifications.models import Notification
from apps.professionals.models import ProfessionalProfile


class DashboardRedirectView(LoginRequiredMixin, View):
    def get(self, request):
        role_routes = {
            User.Role.PATIENT: "dashboard:patient_dashboard",
            User.Role.PROFESSIONAL: "dashboard:professional_dashboard",
            User.Role.CLINIC_ADMIN: "dashboard:clinic_dashboard",
            User.Role.PLATFORM_ADMIN: "dashboard:admin_overview",
        }
        return redirect(role_routes.get(request.user.role, "core:home"))


class PatientDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = (User.Role.PATIENT,)
    template_name = "pages/patient/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        patient = self.request.user.patient_profile
        now = timezone.now()
        context["upcoming_appointments"] = (
            Appointment.objects.filter(
                patient=patient, status=Appointment.Status.CONFIRMED, start_at__gte=now
            )
            .select_related("professional__user")
            .order_by("start_at")[:5]
        )
        context["unread_notifications"] = Notification.objects.filter(
            recipient=self.request.user, is_read=False
        ).count()
        context["featured_professionals"] = (
            ProfessionalProfile.objects.filter(
                validation_status=ProfessionalProfile.ValidationStatus.APPROVED
            )
            .select_related("user", "clinic")
            .prefetch_related("specialties")
            .annotate(appointment_count=Count("appointments"))
            .order_by("-appointment_count", "user__last_name")[:8]
        )
        return context


class ProfessionalDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    template_name = "pages/professional/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        professional = self.request.user.professional_profile
        now = timezone.now()
        context["professional"] = professional
        context["today_appointments"] = (
            Appointment.objects.filter(
                professional=professional,
                status=Appointment.Status.CONFIRMED,
                start_at__date=timezone.localdate(),
            )
            .select_related("patient__user")
            .order_by("start_at")
        )
        context["upcoming_count"] = Appointment.objects.filter(
            professional=professional, status=Appointment.Status.CONFIRMED, start_at__gte=now
        ).count()
        return context


class ClinicDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = (User.Role.CLINIC_ADMIN,)
    template_name = "pages/clinic/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        clinic = self.request.user.owned_clinics.first()
        context["clinic"] = clinic
        if clinic:
            context["professional_count"] = ProfessionalProfile.objects.filter(clinic=clinic).count()
            context["member_count"] = clinic.members.filter(is_active=True).count()
            context["upcoming_appointments"] = (
                Appointment.objects.filter(clinic=clinic, status=Appointment.Status.CONFIRMED, start_at__gte=timezone.now())
                .select_related("patient__user", "professional__user")
                .order_by("start_at")[:10]
            )
        return context
