from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView

from apps.accounts.models import User
from apps.core.permissions import RoleRequiredMixin

from .forms import ClinicServiceForm, InviteMemberForm
from .models import Clinic, ClinicMember, ClinicService


class ClinicDetailView(DetailView):
    model = Clinic
    slug_field = "slug"
    slug_url_kwarg = "slug"
    template_name = "pages/public/clinic_detail.html"
    context_object_name = "clinic"

    def get_queryset(self):
        return Clinic.objects.filter(is_active=True).prefetch_related("professionals", "services", "schedules")


class ClinicScopedMixin(RoleRequiredMixin):
    allowed_roles = (User.Role.CLINIC_ADMIN,)

    def get_clinic(self):
        return self.request.user.owned_clinics.first()


class ClinicTeamView(ClinicScopedMixin, ListView):
    template_name = "pages/clinic/team.html"
    context_object_name = "members"

    def get_queryset(self):
        return ClinicMember.objects.filter(clinic=self.get_clinic()).select_related("user")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["clinic"] = self.get_clinic()
        context["invite_form"] = InviteMemberForm()
        return context


class ClinicInviteMemberView(ClinicScopedMixin, FormView):
    form_class = InviteMemberForm
    success_url = reverse_lazy("clinics:clinic_team")

    def form_valid(self, form):
        clinic = self.get_clinic()
        try:
            member_user = User.objects.get(email__iexact=form.cleaned_data["email"])
        except User.DoesNotExist:
            messages.error(self.request, "Aucun compte DokNova n'existe avec cette adresse email.")
            return redirect(self.success_url)

        ClinicMember.objects.update_or_create(
            clinic=clinic,
            user=member_user,
            defaults={"internal_role": form.cleaned_data["internal_role"], "is_active": True},
        )
        if member_user.is_professional and hasattr(member_user, "professional_profile"):
            member_user.professional_profile.clinic = clinic
            member_user.professional_profile.save(update_fields=["clinic"])
        messages.success(self.request, f"{member_user.email} a été ajouté à l'équipe.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Adresse email invalide.")
        return redirect(self.success_url)


class ClinicServicesView(ClinicScopedMixin, ListView):
    template_name = "pages/clinic/services.html"
    context_object_name = "services"

    def get_queryset(self):
        return ClinicService.objects.filter(clinic=self.get_clinic()).select_related("specialty")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = ClinicServiceForm()
        return context


class ClinicServiceCreateView(ClinicScopedMixin, CreateView):
    model = ClinicService
    form_class = ClinicServiceForm
    success_url = reverse_lazy("clinics:clinic_services")

    def form_valid(self, form):
        form.instance.clinic = self.get_clinic()
        messages.success(self.request, "Service ajouté.")
        return super().form_valid(form)


class ClinicServiceDeleteView(ClinicScopedMixin, DeleteView):
    model = ClinicService
    success_url = reverse_lazy("clinics:clinic_services")

    def get_queryset(self):
        return ClinicService.objects.filter(clinic=self.get_clinic())


class ClinicPlanningView(ClinicScopedMixin, ListView):
    template_name = "pages/clinic/planning.html"
    context_object_name = "professionals"

    def get_queryset(self):
        clinic = self.get_clinic()
        return clinic.professionals.select_related("user").prefetch_related("availabilities") if clinic else []

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["clinic"] = self.get_clinic()
        return context
