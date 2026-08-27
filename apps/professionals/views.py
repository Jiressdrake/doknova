from datetime import date, timedelta

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.core.permissions import RoleRequiredMixin
from apps.patients.models import PatientProfile

from .forms import AvailabilityExceptionForm, AvailabilityForm, ProfessionalProfileEditForm
from .models import Availability, AvailabilityException, ProfessionalProfile


class ProfessionalDetailView(DetailView):
    model = ProfessionalProfile
    slug_field = "slug"
    slug_url_kwarg = "slug"
    template_name = "pages/public/professional_detail.html"
    context_object_name = "professional"

    def get_queryset(self):
        return ProfessionalProfile.objects.filter(
            validation_status=ProfessionalProfile.ValidationStatus.APPROVED
        ).select_related("user", "clinic").prefetch_related("specialties", "availabilities")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_message"] = False
        if self.request.user.is_authenticated and self.request.user.is_patient:
            from apps.messaging.services import can_message

            context["can_message"] = can_message(self.request.user.patient_profile, self.object)

        from apps.appointments.services import get_available_slots

        today = timezone.localdate()
        slots = get_available_slots(self.object, today, today + timedelta(days=13))

        slots_by_day = {}
        for slot_start, _slot_end in slots:
            slots_by_day.setdefault(timezone.localtime(slot_start).date(), []).append(
                timezone.localtime(slot_start)
            )

        selected_date = None
        requested = self.request.GET.get("date")
        if requested:
            try:
                selected_date = date.fromisoformat(requested)
            except ValueError:
                selected_date = None
        if selected_date not in slots_by_day:
            selected_date = min(slots_by_day) if slots_by_day else None

        context["day_options"] = [
            {
                "date": day,
                "has_slots": day in slots_by_day,
                "is_selected": day == selected_date,
            }
            for day in (today + timedelta(days=offset) for offset in range(14))
        ]
        context["selected_date"] = selected_date
        context["day_slots"] = slots_by_day.get(selected_date, [])[:12]
        return context


class ProfessionalProfileEditView(RoleRequiredMixin, UpdateView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    form_class = ProfessionalProfileEditForm
    template_name = "pages/professional/profile_edit.html"
    success_url = reverse_lazy("accounts:profile_edit")

    def get_object(self, queryset=None):
        return self.request.user.professional_profile

    def form_valid(self, form):
        messages.success(self.request, "Votre profil professionnel a été mis à jour.")
        return super().form_valid(form)


class AvailabilityListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    template_name = "pages/professional/availability_form.html"
    context_object_name = "availabilities"

    def get_queryset(self):
        return Availability.objects.filter(
            professional=self.request.user.professional_profile
        ).order_by("weekday", "start_time")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = AvailabilityForm()
        context["exception_form"] = AvailabilityExceptionForm()
        context["exceptions"] = AvailabilityException.objects.filter(
            professional=self.request.user.professional_profile
        ).order_by("date")
        return context


class AvailabilityCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    model = Availability
    form_class = AvailabilityForm
    success_url = reverse_lazy("professionals:availability_manage")

    def form_valid(self, form):
        professional = self.request.user.professional_profile
        data = form.cleaned_data
        created = [
            Availability(
                professional=professional,
                weekday=weekday,
                start_time=data["start_time"],
                end_time=data["end_time"],
                slot_duration_minutes=data["slot_duration_minutes"],
                location_type=data["location_type"],
                clinic=data.get("clinic"),
                valid_from=data.get("valid_from"),
                valid_until=data.get("valid_until"),
            )
            for weekday in data["weekdays"]
        ]
        Availability.objects.bulk_create(created)
        count = len(created)
        messages.success(
            self.request,
            f"{count} créneau{'x' if count > 1 else ''} ajouté{'s' if count > 1 else ''}." if count > 1 else "Créneau ajouté.",
        )
        return redirect(self.success_url)

    def form_invalid(self, form):
        messages.error(self.request, "Veuillez corriger les erreurs du formulaire.")
        return redirect("professionals:availability_manage")


class AvailabilityDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    model = Availability
    success_url = reverse_lazy("professionals:availability_manage")

    def get_queryset(self):
        return Availability.objects.filter(professional=self.request.user.professional_profile)

    def form_valid(self, form):
        messages.success(self.request, "Disponibilité supprimée.")
        return super().form_valid(form)


class AvailabilityExceptionCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    model = AvailabilityException
    form_class = AvailabilityExceptionForm
    success_url = reverse_lazy("professionals:availability_manage")

    def form_valid(self, form):
        professional = self.request.user.professional_profile
        data = form.cleaned_data
        start = data["date"]
        end = data.get("end_date") or start
        num_days = (end - start).days
        created = [
            AvailabilityException(
                professional=professional,
                date=start + timedelta(days=offset),
                is_unavailable=data["is_unavailable"],
                start_time=data.get("start_time"),
                end_time=data.get("end_time"),
                reason=data.get("reason", ""),
            )
            for offset in range(num_days + 1)
        ]
        AvailabilityException.objects.bulk_create(created)
        count = len(created)
        messages.success(
            self.request,
            f"{count} exceptions ajoutées à votre agenda." if count > 1 else "Exception ajoutée à votre agenda.",
        )
        return redirect(self.success_url)

    def form_invalid(self, form):
        messages.error(self.request, "Veuillez corriger les erreurs du formulaire.")
        return redirect("professionals:availability_manage")


class AvailabilityExceptionDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    model = AvailabilityException
    success_url = reverse_lazy("professionals:availability_manage")

    def get_queryset(self):
        return AvailabilityException.objects.filter(professional=self.request.user.professional_profile)


class ProfessionalCalendarView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    template_name = "pages/professional/calendar.html"
    context_object_name = "appointments"

    def get_queryset(self):
        return (
            Appointment.objects.filter(
                professional=self.request.user.professional_profile,
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
                start_at__gte=timezone.now(),
            )
            .select_related("patient__user")
            .order_by("start_at")
        )


class ProfessionalPatientsListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    template_name = "pages/professional/patients_list.html"
    context_object_name = "patients"

    def get_queryset(self):
        patient_ids = Appointment.objects.filter(
            professional=self.request.user.professional_profile
        ).values_list("patient_id", flat=True).distinct()
        return PatientProfile.objects.filter(user_id__in=patient_ids).select_related("user")


class ProfessionalPatientDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    model = PatientProfile
    pk_url_kwarg = "pk"
    template_name = "pages/professional/patient_detail.html"
    context_object_name = "patient"

    def get_queryset(self):
        patient_ids = Appointment.objects.filter(
            professional=self.request.user.professional_profile
        ).values_list("patient_id", flat=True).distinct()
        return PatientProfile.objects.filter(user_id__in=patient_ids)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["appointments"] = Appointment.objects.filter(
            professional=self.request.user.professional_profile, patient=self.object
        ).order_by("-start_at")
        return context


class ProfessionalReportsView(RoleRequiredMixin, TemplateView):
    allowed_roles = (User.Role.PROFESSIONAL,)
    template_name = "pages/professional/reports.html"

    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        if hasattr(request, "user") and request.user.is_authenticated and request.user.role == User.Role.PROFESSIONAL:
            from apps.subscriptions.services import has_feature as sub_has_feature

            if not sub_has_feature("advanced_stats", professional=request.user.professional_profile):
                from django.core.exceptions import PermissionDenied

                raise PermissionDenied(
                    "Les statistiques avancées sont disponibles à partir de l'abonnement Professional."
                )
        return response

    def get_context_data(self, **kwargs):
        from apps.analytics.services import professional_report

        context = super().get_context_data(**kwargs)
        context["report"] = professional_report(self.request.user.professional_profile)
        return context
