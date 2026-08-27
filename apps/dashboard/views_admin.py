import calendar
from datetime import date, datetime, timedelta

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, FormView, ListView, TemplateView, UpdateView

from apps.accounts.forms import (
    AdminUserEditForm,
    ClinicRegistrationForm,
    PatientRegistrationForm,
    ProfessionalRegistrationForm,
)
from apps.accounts.models import LoginAttempt, User
from apps.analytics.services import (
    admin_alerts,
    admin_dashboard_stats,
    appointments_by_day,
    payment_methods_breakdown,
    recent_payments,
    recent_users,
    registrations_by_day,
    revenue_by_month,
    upcoming_appointments,
    users_by_role,
)
from apps.appointments.exceptions import InvalidStatusTransitionError
from apps.appointments.models import Appointment
from apps.appointments.services import cancel_appointment, transition_to
from apps.clinics.forms import AdminClinicCreateForm
from apps.clinics.models import Clinic
from apps.clinics.services import create_clinic
from apps.core.audit import log_action
from apps.core.models import AuditLog
from apps.core.permissions import RoleRequiredMixin
from apps.notifications.forms import ScheduledNotificationForm
from apps.notifications.models import Notification, ScheduledNotification
from apps.notifications.services import dispatch_scheduled_notification
from apps.professionals.models import ProfessionalProfile
from apps.professionals.services import approve_professional, reject_professional


class AdminRoleRequiredMixin(RoleRequiredMixin):
    allowed_roles = (User.Role.PLATFORM_ADMIN,)


# ---------------------------------------------------------------------------
# Vue d'ensemble
# ---------------------------------------------------------------------------
class AdminOverviewView(AdminRoleRequiredMixin, TemplateView):
    template_name = "pages/admin/overview.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["stats"] = admin_dashboard_stats()
        context["alerts"] = admin_alerts()
        context["revenue_by_month"] = revenue_by_month()
        context["registrations_by_day"] = registrations_by_day()
        context["appointments_by_day"] = appointments_by_day()
        context["users_by_role"] = users_by_role()
        context["payment_methods"] = payment_methods_breakdown()
        context["recent_users"] = recent_users()
        context["recent_payments"] = recent_payments()
        context["upcoming_appointments"] = upcoming_appointments()
        context["recent_activity"] = AuditLog.objects.select_related("actor").order_by("-created_at")[:8]
        context["pending_professionals"] = (
            ProfessionalProfile.objects.filter(validation_status=ProfessionalProfile.ValidationStatus.PENDING)
            .select_related("user")
            .order_by("-user__date_joined")[:5]
        )
        return context


# ---------------------------------------------------------------------------
# Utilisateurs
# ---------------------------------------------------------------------------
class AdminUserListView(AdminRoleRequiredMixin, ListView):
    template_name = "pages/admin/users_list.html"
    context_object_name = "users"
    paginate_by = 20

    def get_queryset(self):
        queryset = User.objects.all().order_by("-date_joined")
        query = self.request.GET.get("q", "").strip()
        role = self.request.GET.get("role", "")
        status = self.request.GET.get("status", "")

        if query:
            queryset = queryset.filter(
                Q(email__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query)
            )
        if role:
            queryset = queryset.filter(role=role)
        if status == "active":
            queryset = queryset.filter(is_active=True)
        elif status == "suspended":
            queryset = queryset.filter(is_active=False)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "")
        context["role"] = self.request.GET.get("role", "")
        context["status"] = self.request.GET.get("status", "")
        context["roles"] = User.Role.choices
        return context


class AdminUserCreateChooseView(AdminRoleRequiredMixin, TemplateView):
    template_name = "pages/admin/user_create_choose.html"


class _AdminUserCreateBaseView(AdminRoleRequiredMixin, FormView):
    template_name = "pages/admin/user_form.html"
    role = None
    role_label = None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["role_label"] = self.role_label
        return context

    def get_success_url(self):
        return reverse("dashboard:admin_user_detail", args=[self.created_user.pk])

    def _finalize(self, user):
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
        log_action(AuditLog.Action.CREATE, actor=self.request.user, target=user, metadata={"role": self.role})
        messages.success(self.request, f"Compte {self.role_label} créé pour {user.email}.")
        self.created_user = user


class AdminUserCreatePatientView(_AdminUserCreateBaseView):
    form_class = PatientRegistrationForm
    role = User.Role.PATIENT
    role_label = "patient"

    def form_valid(self, form):
        from apps.patients.services import create_patient_profile

        with transaction.atomic():
            user = form.save(role=self.role)
            create_patient_profile(user, date_of_birth=form.cleaned_data.get("date_of_birth"))
        self._finalize(user)
        return super().form_valid(form)


class AdminUserCreateProfessionalView(_AdminUserCreateBaseView):
    form_class = ProfessionalRegistrationForm
    role = User.Role.PROFESSIONAL
    role_label = "professionnel"

    def form_valid(self, form):
        from apps.professionals.services import create_professional_profile

        with transaction.atomic():
            user = form.save(role=self.role)
            create_professional_profile(
                user,
                license_number=form.cleaned_data["license_number"],
                license_document=form.cleaned_data["license_document"],
                specialty_names=[s.strip() for s in form.cleaned_data["specialties"].split(",") if s.strip()],
                consultation_fee=form.cleaned_data["consultation_fee"],
            )
        self._finalize(user)
        return super().form_valid(form)


class AdminUserCreateClinicAdminView(_AdminUserCreateBaseView):
    form_class = ClinicRegistrationForm
    role = User.Role.CLINIC_ADMIN
    role_label = "établissement"

    def form_valid(self, form):
        with transaction.atomic():
            user = form.save(role=self.role)
            create_clinic(
                owner=user,
                name=form.cleaned_data["clinic_name"],
                phone=form.cleaned_data["clinic_phone"],
                city=form.cleaned_data["clinic_city"],
                street=form.cleaned_data["clinic_address"],
            )
        self._finalize(user)
        return super().form_valid(form)


class AdminUserDetailView(AdminRoleRequiredMixin, UpdateView):
    model = User
    form_class = AdminUserEditForm
    template_name = "pages/admin/user_detail.html"
    context_object_name = "user_obj"

    def get_success_url(self):
        return reverse("dashboard:admin_user_detail", args=[self.object.pk])

    def form_valid(self, form):
        messages.success(self.request, "Informations utilisateur mises à jour.")
        log_action(AuditLog.Action.UPDATE, actor=self.request.user, target=self.object)
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["history"] = AuditLog.objects.filter(actor=self.object).order_by("-created_at")[:20]
        return context


class AdminUserSuspendView(AdminRoleRequiredMixin, View):
    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        if target.pk == request.user.pk:
            messages.error(request, "Vous ne pouvez pas suspendre votre propre compte.")
            return redirect("dashboard:admin_user_detail", pk=pk)
        target.is_active = False
        target.save(update_fields=["is_active"])
        log_action(AuditLog.Action.UPDATE, actor=request.user, target=target, metadata={"action": "suspend"})
        messages.success(request, f"Le compte {target.email} a été suspendu.")
        return redirect("dashboard:admin_user_detail", pk=pk)


class AdminUserActivateView(AdminRoleRequiredMixin, View):
    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        target.is_active = True
        target.save(update_fields=["is_active"])
        log_action(AuditLog.Action.UPDATE, actor=request.user, target=target, metadata={"action": "activate"})
        messages.success(request, f"Le compte {target.email} a été réactivé.")
        return redirect("dashboard:admin_user_detail", pk=pk)


class AdminUserDeleteView(AdminRoleRequiredMixin, DetailView):
    model = User
    template_name = "pages/admin/user_confirm_delete.html"
    context_object_name = "user_obj"

    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        if target.pk == request.user.pk:
            messages.error(request, "Vous ne pouvez pas supprimer votre propre compte.")
            return redirect("dashboard:admin_user_detail", pk=pk)
        email = target.email
        log_action(AuditLog.Action.DELETE, actor=request.user, target=target, metadata={"email": email})
        target.delete()
        messages.success(request, f"Le compte {email} a été supprimé définitivement.")
        return redirect("dashboard:admin_user_list")


# ---------------------------------------------------------------------------
# Professionnels — validation
# ---------------------------------------------------------------------------
class AdminProfessionalListView(AdminRoleRequiredMixin, ListView):
    template_name = "pages/admin/professionals_list.html"
    context_object_name = "professionals"
    paginate_by = 20

    def get_queryset(self):
        queryset = ProfessionalProfile.objects.select_related("user").prefetch_related("specialties")
        status = self.request.GET.get("status", "PENDING")
        if status and status != "ALL":
            queryset = queryset.filter(validation_status=status)
        return queryset.order_by("-user__date_joined")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status"] = self.request.GET.get("status", "PENDING")
        context["statuses"] = ProfessionalProfile.ValidationStatus.choices
        return context


class AdminProfessionalApproveView(AdminRoleRequiredMixin, View):
    def post(self, request, pk):
        profile = get_object_or_404(ProfessionalProfile, pk=pk)
        approve_professional(profile, validated_by=request.user)
        messages.success(request, f"{profile.user.get_full_name()} a été validé(e).")
        return redirect("dashboard:admin_professional_list")


class AdminProfessionalRejectView(AdminRoleRequiredMixin, View):
    def post(self, request, pk):
        profile = get_object_or_404(ProfessionalProfile, pk=pk)
        reason = request.POST.get("reason", "Dossier non conforme.")
        reject_professional(profile, validated_by=request.user, reason=reason)
        messages.success(request, f"{profile.user.get_full_name()} a été rejeté(e).")
        return redirect("dashboard:admin_professional_list")


# ---------------------------------------------------------------------------
# Rendez-vous
# ---------------------------------------------------------------------------
class AdminAppointmentCalendarView(AdminRoleRequiredMixin, TemplateView):
    template_name = "pages/admin/appointments_calendar.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        month_param = self.request.GET.get("month")
        if month_param:
            year, month = (int(part) for part in month_param.split("-"))
        else:
            year, month = today.year, today.month

        first_day = date(year, month, 1)
        last_day = date(year, month, calendar.monthrange(year, month)[1])

        counts = (
            Appointment.objects.filter(start_at__date__range=(first_day, last_day))
            .annotate(day=TruncDate("start_at"))
            .values("day")
            .annotate(total=Count("id"))
        )
        counts_by_day = {c["day"]: c["total"] for c in counts}

        date_param = self.request.GET.get("date")
        selected_date = datetime.strptime(date_param, "%Y-%m-%d").date() if date_param else today

        next_month = (first_day.replace(day=28) + timedelta(days=4)).replace(day=1)
        prev_month = (first_day - timedelta(days=1)).replace(day=1)

        context.update(
            {
                "year": year,
                "month": month,
                "month_days": calendar.Calendar(firstweekday=0).itermonthdates(year, month),
                "counts_by_day": counts_by_day,
                "selected_date": selected_date,
                "day_appointments": Appointment.objects.filter(start_at__date=selected_date)
                .select_related("patient__user", "professional__user")
                .order_by("start_at"),
                "next_month": f"{next_month.year}-{next_month.month:02d}",
                "prev_month": f"{prev_month.year}-{prev_month.month:02d}",
                "today": today,
            }
        )
        return context


class AdminAppointmentConfirmView(AdminRoleRequiredMixin, View):
    def post(self, request, pk):
        appointment = get_object_or_404(Appointment, pk=pk)
        try:
            transition_to(appointment, Appointment.Status.CONFIRMED, actor=request.user, note="Confirmation manuelle (admin)")
            messages.success(request, "Le rendez-vous a été confirmé.")
        except InvalidStatusTransitionError as exc:
            messages.error(request, str(exc))
        return redirect("appointments:appointment_detail", pk=pk)


class AdminAppointmentCancelView(AdminRoleRequiredMixin, View):
    def post(self, request, pk):
        appointment = get_object_or_404(Appointment, pk=pk)
        try:
            cancel_appointment(appointment, actor=request.user, reason=request.POST.get("reason", "Annulation administrative."))
            messages.success(request, "Le rendez-vous a été annulé.")
        except InvalidStatusTransitionError as exc:
            messages.error(request, str(exc))
        return redirect("appointments:appointment_detail", pk=pk)


# ---------------------------------------------------------------------------
# Établissements
# ---------------------------------------------------------------------------
class AdminClinicListView(AdminRoleRequiredMixin, ListView):
    template_name = "pages/admin/clinics_list.html"
    context_object_name = "clinics"
    paginate_by = 20

    def get_queryset(self):
        return Clinic.objects.select_related("owner").order_by("name")


class AdminClinicCreateView(AdminRoleRequiredMixin, FormView):
    template_name = "pages/admin/clinic_form.html"
    form_class = AdminClinicCreateForm
    success_url = reverse_lazy("dashboard:admin_clinic_list")

    def form_valid(self, form):
        clinic = create_clinic(
            owner=form.cleaned_data["owner"],
            name=form.cleaned_data["name"],
            phone=form.cleaned_data["phone"],
            city=form.cleaned_data["city"],
            street=form.cleaned_data["street"],
        )
        log_action(AuditLog.Action.CREATE, actor=self.request.user, target=clinic)
        messages.success(self.request, f"Établissement « {clinic.name} » créé.")
        return super().form_valid(form)


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
class AdminNotificationListView(AdminRoleRequiredMixin, ListView):
    template_name = "pages/admin/notifications_list.html"
    context_object_name = "scheduled_notifications"
    paginate_by = 20

    def get_queryset(self):
        return ScheduledNotification.objects.select_related("target_user", "created_by").order_by("-scheduled_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["recent_notifications"] = Notification.objects.select_related("recipient").order_by("-created_at")[:10]
        return context


class AdminNotificationSendView(AdminRoleRequiredMixin, FormView):
    template_name = "pages/admin/notification_form.html"
    form_class = ScheduledNotificationForm
    success_url = reverse_lazy("dashboard:admin_notification_list")

    def form_valid(self, form):
        scheduled_notification = form.save(commit=False)
        scheduled_notification.created_by = self.request.user
        scheduled_notification.target_user = form.cleaned_data.get("target_user")
        scheduled_notification.scheduled_at = form.cleaned_data.get("scheduled_at") or timezone.now()
        scheduled_notification.save()

        if scheduled_notification.scheduled_at <= timezone.now():
            dispatch_scheduled_notification(scheduled_notification)
            messages.success(self.request, "Notification envoyée immédiatement.")
        else:
            messages.success(self.request, "Notification programmée avec succès.")
        return super().form_valid(form)


# ---------------------------------------------------------------------------
# Audit & système
# ---------------------------------------------------------------------------
class AdminAuditLogView(AdminRoleRequiredMixin, ListView):
    template_name = "pages/admin/audit_log.html"
    context_object_name = "logs"
    paginate_by = 30

    def get_queryset(self):
        queryset = AuditLog.objects.select_related("actor").order_by("-created_at")
        action = self.request.GET.get("action", "")
        if action:
            queryset = queryset.filter(action=action)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["action"] = self.request.GET.get("action", "")
        context["actions"] = AuditLog.Action.choices
        return context


# ---------------------------------------------------------------------------
# Abonnements
# ---------------------------------------------------------------------------
class AdminSubscriptionOverviewView(AdminRoleRequiredMixin, TemplateView):
    template_name = "pages/admin/subscription_overview.html"

    def get_context_data(self, **kwargs):
        from django.db.models import Sum

        from apps.subscriptions.models import Subscription, SubscriptionPayment

        context = super().get_context_data(**kwargs)
        now = timezone.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        context["stats"] = {
            "total": Subscription.objects.count(),
            "trials": Subscription.objects.filter(status=Subscription.Status.TRIAL).count(),
            "active": Subscription.objects.filter(status=Subscription.Status.ACTIVE).count(),
            "expired": Subscription.objects.filter(status=Subscription.Status.EXPIRED).count(),
            "cancelled": Subscription.objects.filter(status=Subscription.Status.CANCELLED).count(),
            "monthly_revenue": SubscriptionPayment.objects.filter(
                status=SubscriptionPayment.Status.SUCCEEDED, created_at__gte=month_start
            ).aggregate(total=Sum("amount"))["total"] or 0,
            "total_revenue": SubscriptionPayment.objects.filter(
                status=SubscriptionPayment.Status.SUCCEEDED
            ).aggregate(total=Sum("amount"))["total"] or 0,
        }

        context["by_plan"] = (
            Subscription.objects.filter(status__in=[Subscription.Status.TRIAL, Subscription.Status.ACTIVE])
            .values("plan__name")
            .annotate(count=Count("id"))
            .order_by("-count")
        )
        context["recent_subscriptions"] = Subscription.objects.select_related(
            "professional__user", "clinic", "plan"
        ).order_by("-created_at")[:10]
        return context


class AdminSubscriptionListView(AdminRoleRequiredMixin, ListView):
    template_name = "pages/admin/subscriptions_list.html"
    context_object_name = "subscriptions"
    paginate_by = 25

    def get_queryset(self):
        from apps.subscriptions.models import Subscription

        queryset = Subscription.objects.select_related(
            "professional__user", "clinic", "plan"
        ).order_by("-created_at")
        status_filter = self.request.GET.get("status", "")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset

    def get_context_data(self, **kwargs):
        from apps.subscriptions.models import Subscription

        context = super().get_context_data(**kwargs)
        context["status_filter"] = self.request.GET.get("status", "")
        context["status_choices"] = Subscription.Status.choices
        return context


class AdminSubscriptionDetailView(AdminRoleRequiredMixin, DetailView):
    template_name = "pages/admin/subscription_detail.html"
    context_object_name = "subscription"

    def get_queryset(self):
        from apps.subscriptions.models import Subscription

        return Subscription.objects.select_related("professional__user", "clinic", "plan")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["invoices"] = self.object.invoices.order_by("-created_at")[:10]
        context["history"] = self.object.history.order_by("-changed_at")[:20]
        return context

    def post(self, request, pk):
        from apps.subscriptions.services import (
            expire_subscription,
            extend_subscription,
            reactivate_subscription,
            suspend_subscription,
        )

        subscription = self.get_object()
        action = request.POST.get("action")

        if action == "suspend":
            suspend_subscription(subscription, actor=request.user, note="Suspension administrative.")
            messages.success(request, "Abonnement suspendu.")
        elif action == "reactivate":
            reactivate_subscription(subscription, actor=request.user)
            messages.success(request, "Abonnement réactivé.")
        elif action == "extend":
            days = int(request.POST.get("days", 30))
            extend_subscription(subscription, days=days, actor=request.user, note=f"Extension administrative de {days} jours.")
            messages.success(request, f"Abonnement prolongé de {days} jours.")
        elif action == "expire":
            expire_subscription(subscription)
            messages.success(request, "Abonnement expiré manuellement.")

        return redirect("dashboard:admin_subscription_detail", pk=pk)


class AdminSubscriptionPlanCreateView(AdminRoleRequiredMixin, CreateView):
    template_name = "pages/admin/subscription_plan_form.html"
    context_object_name = "plan"

    def get_form_class(self):
        from apps.subscriptions.forms import SubscriptionPlanCreateForm

        return SubscriptionPlanCreateForm

    def get_success_url(self):
        return reverse("dashboard:admin_subscription_plan_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Offre « {self.object.name} » créée.")
        log_action(AuditLog.Action.CREATE, actor=self.request.user, target=self.object)
        return response


class AdminSubscriptionPlanListView(AdminRoleRequiredMixin, ListView):
    template_name = "pages/admin/subscription_plans_list.html"
    context_object_name = "plans"

    def get_queryset(self):
        from apps.subscriptions.models import SubscriptionPlan

        return SubscriptionPlan.objects.all().order_by("target", "sort_order")


class AdminSubscriptionPlanEditView(AdminRoleRequiredMixin, UpdateView):
    template_name = "pages/admin/subscription_plan_form.html"
    context_object_name = "plan"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        from apps.subscriptions.models import SubscriptionPlan

        return SubscriptionPlan.objects.all()

    def get_form_class(self):
        from apps.subscriptions.forms import SubscriptionPlanForm

        return SubscriptionPlanForm

    def get_success_url(self):
        return reverse("dashboard:admin_subscription_plan_list")

    def form_valid(self, form):
        messages.success(self.request, f"Offre « {self.object.name} » mise à jour.")
        response = super().form_valid(form)
        log_action(AuditLog.Action.UPDATE, actor=self.request.user, target=self.object)
        return response


class AdminSystemInfoView(AdminRoleRequiredMixin, TemplateView):
    template_name = "pages/admin/system_info.html"

    def get_context_data(self, **kwargs):
        from django.conf import settings

        context = super().get_context_data(**kwargs)
        context["settings_info"] = {
            "debug": settings.DEBUG,
            "time_zone": settings.TIME_ZONE,
            "payment_provider": settings.PAYMENT_PROVIDER,
            "sms_provider": settings.SMS_PROVIDER,
            "email_backend": settings.EMAIL_BACKEND,
            "cache_backend": settings.CACHES["default"]["BACKEND"],
            "celery_eager": settings.CELERY_TASK_ALWAYS_EAGER,
            "database_engine": settings.DATABASES["default"]["ENGINE"],
        }
        context["recent_logins"] = LoginAttempt.objects.order_by("-created_at")[:15]
        context["recent_failed_logins"] = LoginAttempt.objects.filter(success=False).order_by("-created_at")[:10]
        return context
