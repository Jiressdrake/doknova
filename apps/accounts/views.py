from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth.views import LoginView as BaseLoginView
from django.db import transaction
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import FormView, UpdateView

from apps.core.audit import log_action
from apps.core.models import AuditLog

from .forms import (
    ClinicRegistrationForm,
    EmailAuthenticationForm,
    PatientRegistrationForm,
    ProfessionalRegistrationForm,
    ProfileEditForm,
)
from .models import EmailVerificationToken, LoginAttempt, User
from .tasks import send_verification_email


class LoginView(BaseLoginView):
    template_name = "pages/accounts/login.html"
    form_class = EmailAuthenticationForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        LoginAttempt.objects.create(
            email=form.cleaned_data["username"], ip_address=self._client_ip(), success=True
        )
        log_action(AuditLog.Action.LOGIN, actor=self.request.user, request=self.request)
        return response

    def form_invalid(self, form):
        LoginAttempt.objects.create(
            email=form.data.get("username", ""), ip_address=self._client_ip(), success=False
        )
        log_action(AuditLog.Action.LOGIN_FAILED, metadata={"email": form.data.get("username", "")}, request=self.request)
        return super().form_invalid(form)

    def _client_ip(self):
        forwarded_for = self.request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return self.request.META.get("REMOTE_ADDR")


def _send_verification_email(user):
    token = EmailVerificationToken.objects.create(
        user=user, expires_at=timezone.now() + timedelta(hours=48)
    )
    send_verification_email.delay(
        user_id=str(user.id), token=str(token.token), full_name=user.get_full_name() or user.email, email=user.email
    )


class RegisterPatientView(FormView):
    template_name = "pages/accounts/register_patient.html"
    form_class = PatientRegistrationForm
    success_url = reverse_lazy("dashboard:redirect")

    def form_invalid(self, form):
        messages.error(self.request, "Veuillez corriger les erreurs dans le formulaire.")
        return super().form_invalid(form)

    def form_valid(self, form):
        from apps.patients.services import create_patient_profile

        with transaction.atomic():
            user = form.save(role=User.Role.PATIENT)
            create_patient_profile(user, date_of_birth=form.cleaned_data.get("date_of_birth"))
        _send_verification_email(user)
        auth_login(self.request, user)
        messages.success(self.request, "Bienvenue sur DokNova. Vérifiez votre boîte mail pour confirmer votre adresse.")
        return super().form_valid(form)


class RegisterProfessionalView(FormView):
    template_name = "pages/accounts/register_professional.html"
    form_class = ProfessionalRegistrationForm
    success_url = reverse_lazy("dashboard:redirect")

    def form_invalid(self, form):
        messages.error(self.request, "Veuillez corriger les erreurs dans le formulaire.")
        return super().form_invalid(form)

    def form_valid(self, form):
        from apps.professionals.services import create_professional_profile
        from apps.subscriptions.services import create_trial_subscription

        with transaction.atomic():
            user = form.save(role=User.Role.PROFESSIONAL)
            profile = create_professional_profile(
                user,
                license_number=form.cleaned_data["license_number"],
                license_document=form.cleaned_data["license_document"],
                specialty_names=[s.strip() for s in form.cleaned_data["specialties"].split(",") if s.strip()],
                consultation_fee=form.cleaned_data["consultation_fee"],
                phone_number_2=form.cleaned_data.get("phone_number_2") or "",
                city=form.cleaned_data["city"],
                quartier=form.cleaned_data.get("quartier") or "",
            )
            create_trial_subscription(professional=profile)
        _send_verification_email(user)
        auth_login(self.request, user)
        messages.success(
            self.request,
            "Votre compte professionnel a été créé avec 14 jours d'essai gratuit (Professional). Il sera activé après vérification de votre numéro d'ordre.",
        )
        return super().form_valid(form)


class RegisterClinicView(FormView):
    template_name = "pages/accounts/register_clinic.html"
    form_class = ClinicRegistrationForm
    success_url = reverse_lazy("dashboard:redirect")

    def form_invalid(self, form):
        messages.error(self.request, "Veuillez corriger les erreurs dans le formulaire.")
        return super().form_invalid(form)

    def form_valid(self, form):
        from apps.clinics.services import create_clinic
        from apps.subscriptions.services import create_trial_subscription

        with transaction.atomic():
            user = form.save(role=User.Role.CLINIC_ADMIN)
            clinic = create_clinic(
                owner=user,
                name=form.cleaned_data["clinic_name"],
                phone=form.cleaned_data["clinic_phone"],
                city=form.cleaned_data["clinic_city"],
                street=form.cleaned_data["clinic_address"],
            )
            create_trial_subscription(clinic=clinic)
        _send_verification_email(user)
        auth_login(self.request, user)
        messages.success(self.request, "Votre établissement a été enregistré sur DokNova avec 14 jours d'essai gratuit.")
        return super().form_valid(form)


def verify_email(request, token):
    try:
        verification = EmailVerificationToken.objects.select_related("user").get(token=token)
    except EmailVerificationToken.DoesNotExist:
        raise Http404("Lien de vérification invalide.")

    if verification.is_valid():
        verification.user.is_email_verified = True
        verification.user.save(update_fields=["is_email_verified"])
        verification.is_used = True
        verification.save(update_fields=["is_used"])
        messages.success(request, "Votre adresse email a été vérifiée avec succès.")
    else:
        messages.error(request, "Ce lien de vérification a expiré ou a déjà été utilisé.")

    return render(request, "pages/accounts/email_verified.html")


class ProfileEditView(UpdateView):
    model = User
    form_class = ProfileEditForm
    template_name = "pages/accounts/profile_edit.html"
    success_url = reverse_lazy("accounts:profile_edit")

    def get_object(self, queryset=None):
        return self.request.user

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_professional:
            from apps.professionals.forms import ProfessionalProfileEditForm

            context["professional_form"] = ProfessionalProfileEditForm(
                instance=self.request.user.professional_profile
            )
        return context

    def form_valid(self, form):
        messages.success(self.request, "Votre profil a été mis à jour.")
        return super().form_valid(form)
