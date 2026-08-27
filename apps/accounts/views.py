from datetime import timedelta

from django.conf import settings
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils import translation
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth.views import LoginView as BaseLoginView
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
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


class PasswordChangeView(LoginRequiredMixin, auth_views.PasswordChangeView):
    """Changement de mot de passe pour un utilisateur deja connecte.

    Complete le parcours existant de reinitialisation par email, qui ne
    couvrait que le cas du mot de passe oublie.
    """

    template_name = "pages/accounts/password_change.html"
    success_url = reverse_lazy("accounts:profile_edit")

    def form_valid(self, form):
        messages.success(self.request, "Votre mot de passe a été mis à jour.")
        return super().form_valid(form)


class AccountVerificationView(LoginRequiredMixin, TemplateView):
    """Etat de certification du compte : email, telephone, et pour les
    praticiens, la validation du numero d'ordre."""

    template_name = "pages/accounts/verification.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["professional_profile"] = (
            user.professional_profile if user.is_professional and hasattr(user, "professional_profile") else None
        )
        return context


@require_POST
@login_required
def resend_verification_email(request):
    """Renvoie l'email de verification a l'utilisateur courant."""
    if request.user.is_email_verified:
        messages.info(request, "Votre adresse email est déjà vérifiée.")
    else:
        _send_verification_email(request.user)
        messages.success(
            request,
            f"Un nouveau lien de vérification a été envoyé à {request.user.email}.",
        )
    return redirect("accounts:verification")


@require_POST
def set_language_preference(request):
    """Enregistre la langue choisie.

    Le cookie suffit pour un visiteur anonyme ; pour un compte connecte on
    memorise aussi la preference afin de la retrouver sur un autre appareil.
    """
    language = request.POST.get("language", "")
    valid = dict(settings.LANGUAGES)
    if language not in valid:
        return redirect(request.META.get("HTTP_REFERER") or "core:home")

    if request.user.is_authenticated:
        request.user.preferred_language = language
        request.user.save(update_fields=["preferred_language"])
    translation.activate(language)

    response = redirect(request.META.get("HTTP_REFERER") or "core:home")
    response.set_cookie(
        settings.LANGUAGE_COOKIE_NAME,
        language,
        max_age=60 * 60 * 24 * 365,
        samesite="Lax",
    )
    return response
