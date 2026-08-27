from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import DetailView, FormView, TemplateView

from apps.accounts.models import User
from apps.core.permissions import RoleRequiredMixin

from .constants import FEATURES
from .forms import SubscriptionCheckoutForm, SubscriptionChooseForm
from .models import SubscriptionInvoice, SubscriptionPlan
from .services import (
    activate_subscription,
    cancel_subscription,
    process_subscription_payment,
)


class PricingPageView(TemplateView):
    template_name = "pages/public/tarifs.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["pro_plans"] = SubscriptionPlan.objects.filter(target=SubscriptionPlan.Target.PROFESSIONAL, is_active=True).order_by("sort_order")
        context["clinic_plans"] = SubscriptionPlan.objects.filter(target=SubscriptionPlan.Target.CLINIC, is_active=True).order_by("sort_order")
        context["features"] = FEATURES
        context["faq"] = [
            ("Les patients paient-ils un abonnement ?", "Non, l'accès est entièrement gratuit pour les patients. Ils peuvent chercher un praticien, prendre rendez-vous, participer à une téléconsultation et gérer leur dossier médical sans aucun frais."),
            ("Que se passe-t-il après la période d'essai de 14 jours ?", "À l'expiration de l'essai, les fonctionnalités avancées (téléconsultation, SMS, statistiques…) sont désactivées. Les fonctionnalités de base (agenda, prise de rendez-vous, email) restent accessibles. Il suffit de souscrire pour tout réactiver."),
            ("Puis-je changer de formule à tout moment ?", "Oui, vous pouvez passer à une offre supérieure à tout moment. Le changement prend effet immédiatement après paiement. La différence proratée n'est pas calculée : la nouvelle période de facturation commence à la date du changement."),
            ("Quels moyens de paiement sont acceptés ?", "Nous acceptons Orange Money, MTN Mobile Money, les cartes bancaires (Visa, Mastercard) et PayPal. D'autres moyens de paiement seront ajoutés prochainement."),
            ("Les données médicales sont-elles sécurisées ?", "Oui. Toutes les données sont chiffrées et hébergées en conformité avec les bonnes pratiques médicales. L'accès aux dossiers médicaux est strictement limité aux patients concernés et aux praticiens autorisés."),
            ("Comment annuler mon abonnement ?", "Rendez-vous dans votre espace Abonnement et cliquez sur « Annuler ». L'accès aux fonctionnalités avancées reste actif jusqu'à la fin de la période en cours, puis passe automatiquement en mode Starter."),
        ]
        return context


class _SubscriptionManagementBase(RoleRequiredMixin, TemplateView):
    def _get_subscription(self):
        raise NotImplementedError

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        subscription = self._get_subscription()
        context["subscription"] = subscription
        context["features"] = FEATURES
        if subscription:
            context["invoices"] = subscription.invoices.order_by("-created_at")[:10]
        return context


class SubscriptionManagementView(_SubscriptionManagementBase):
    allowed_roles = (User.Role.PROFESSIONAL,)
    template_name = "pages/professional/subscription.html"

    def _get_subscription(self):
        try:
            return self.request.user.professional_profile.subscription
        except Exception:
            return None


class ClinicSubscriptionManagementView(_SubscriptionManagementBase):
    allowed_roles = (User.Role.CLINIC_ADMIN,)
    template_name = "pages/clinic/subscription.html"

    def _get_subscription(self):
        clinic = self.request.user.owned_clinics.first()
        if clinic:
            try:
                return clinic.subscription
            except Exception:
                pass
        return None


class SubscriptionChooseView(RoleRequiredMixin, FormView):
    allowed_roles = (User.Role.PROFESSIONAL, User.Role.CLINIC_ADMIN)
    template_name = "pages/subscriptions/choose_plan.html"

    def get_form(self, form_class=None):
        target = (
            SubscriptionPlan.Target.PROFESSIONAL
            if self.request.user.role == User.Role.PROFESSIONAL
            else SubscriptionPlan.Target.CLINIC
        )
        return SubscriptionChooseForm(self.request.POST or None, target=target)

    def form_valid(self, form):
        plan = form.cleaned_data["plan"]
        billing = form.cleaned_data["billing_period"]
        return redirect(f"{self.request.path}payer/?plan={plan.slug}&billing={billing}")

    def get_context_data(self, **kwargs):
        from apps.accounts.models import User as _User

        context = super().get_context_data(**kwargs)
        context["features"] = FEATURES
        context["base_layout"] = (
            "layouts/layout_clinic.html"
            if self.request.user.role == _User.Role.CLINIC_ADMIN
            else "layouts/layout_professional.html"
        )
        return context


class SubscriptionCheckoutView(RoleRequiredMixin, FormView):
    allowed_roles = (User.Role.PROFESSIONAL, User.Role.CLINIC_ADMIN)
    template_name = "pages/subscriptions/checkout.html"
    success_url = reverse_lazy("subscriptions:management")

    def _get_plan(self):
        slug = self.request.GET.get("plan") or self.request.POST.get("plan_slug")
        return get_object_or_404(SubscriptionPlan, slug=slug, is_active=True)

    def _get_subscription(self):
        if self.request.user.role == User.Role.PROFESSIONAL:
            try:
                return self.request.user.professional_profile.subscription
            except Exception:
                return None
        clinic = self.request.user.owned_clinics.first()
        if clinic:
            try:
                return clinic.subscription
            except Exception:
                pass
        return None

    def get_form(self, form_class=None):
        plan = self._get_plan()
        billing = self.request.GET.get("billing", "monthly")
        initial = {"plan_slug": plan.slug if plan else "", "billing_period": billing}
        return SubscriptionCheckoutForm(self.request.POST or None, initial=initial)

    def get_context_data(self, **kwargs):
        from apps.accounts.models import User as _User

        context = super().get_context_data(**kwargs)
        context["plan"] = self._get_plan()
        context["billing"] = self.request.GET.get("billing", "monthly")
        context["base_layout"] = (
            "layouts/layout_clinic.html"
            if self.request.user.role == _User.Role.CLINIC_ADMIN
            else "layouts/layout_professional.html"
        )
        return context

    def form_valid(self, form):
        plan = get_object_or_404(SubscriptionPlan, slug=form.cleaned_data["plan_slug"], is_active=True)
        billing_period = form.cleaned_data.get("billing_period", "monthly")
        subscription = self._get_subscription()

        if not subscription:
            messages.error(self.request, "Aucun abonnement existant trouvé. Contactez le support.")
            return self.form_invalid(form)

        from datetime import timedelta

        from django.utils import timezone as tz

        from .services import generate_invoice

        amount = plan.annual_price if billing_period == "annual" else plan.monthly_price
        now = tz.now()
        period_days = 365 if billing_period == "annual" else 30
        invoice = generate_invoice(
            subscription=subscription,
            billing_period_start=now,
            billing_period_end=now + timedelta(days=period_days),
            amount=amount,
        )

        payment, success = process_subscription_payment(
            invoice=invoice,
            payment_method=form.cleaned_data["payment_method"],
            provider_name=form.cleaned_data["provider"],
        )

        if success:
            activate_subscription(subscription, plan=plan, actor=self.request.user, billing_period=billing_period)
            messages.success(self.request, f"Abonnement {plan.name} activé avec succès !")
        else:
            messages.error(self.request, "Le paiement a échoué. Veuillez réessayer.")

        if self.request.user.role == User.Role.PROFESSIONAL:
            return redirect("professionals:subscription_management")
        return redirect("clinics:clinic_subscription_management")


class SubscriptionCancelView(RoleRequiredMixin, View):
    allowed_roles = (User.Role.PROFESSIONAL, User.Role.CLINIC_ADMIN)

    def post(self, request):
        if request.user.role == User.Role.PROFESSIONAL:
            try:
                subscription = request.user.professional_profile.subscription
            except Exception:
                messages.error(request, "Aucun abonnement trouvé.")
                return redirect("professionals:subscription_management")
            success_url = "professionals:subscription_management"
        else:
            clinic = request.user.owned_clinics.first()
            if not clinic:
                messages.error(request, "Aucun établissement trouvé.")
                return redirect("dashboard:redirect")
            try:
                subscription = clinic.subscription
            except Exception:
                messages.error(request, "Aucun abonnement trouvé.")
                return redirect("clinics:clinic_subscription_management")
            success_url = "clinics:clinic_subscription_management"

        cancel_subscription(subscription, actor=request.user)
        messages.success(request, "Votre abonnement a été annulé. L'accès Starter reste disponible.")
        return redirect(success_url)


class SubscriptionInvoiceDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (User.Role.PROFESSIONAL, User.Role.CLINIC_ADMIN)
    model = SubscriptionInvoice
    template_name = "pages/subscriptions/invoice_detail.html"
    context_object_name = "invoice"

    def get_queryset(self):
        if self.request.user.role == User.Role.PROFESSIONAL:
            try:
                sub = self.request.user.professional_profile.subscription
                return SubscriptionInvoice.objects.filter(subscription=sub)
            except Exception:
                return SubscriptionInvoice.objects.none()
        clinic = self.request.user.owned_clinics.first()
        if clinic:
            try:
                sub = clinic.subscription
                return SubscriptionInvoice.objects.filter(subscription=sub)
            except Exception:
                pass
        return SubscriptionInvoice.objects.none()
