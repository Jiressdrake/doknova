from datetime import timedelta

from django.core.cache import cache
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone

from apps.accounts.models import EmailVerificationToken, LoginAttempt, PhoneOTP, User
from apps.appointments.models import Appointment
from apps.clinics.models import Clinic
from apps.core.middleware import ONLINE_PRESENCE_CACHE_PREFIX
from apps.notifications.models import Notification, NotificationDeliveryLog
from apps.patients.models import MedicalRecordEntry
from apps.payments.models import Invoice, Payment
from apps.professionals.models import ProfessionalProfile, Specialty
from apps.subscriptions.models import Subscription, SubscriptionPayment, SubscriptionPlan


def professional_report(professional, date_from=None, date_to=None):
    queryset = Appointment.objects.filter(professional=professional)
    if date_from:
        queryset = queryset.filter(start_at__date__gte=date_from)
    if date_to:
        queryset = queryset.filter(start_at__date__lte=date_to)

    totals = queryset.aggregate(
        total=Count("id"),
        confirmed=Count("id", filter=Q(status=Appointment.Status.CONFIRMED)),
        completed=Count("id", filter=Q(status=Appointment.Status.COMPLETED)),
        cancelled=Count("id", filter=Q(status=Appointment.Status.CANCELLED)),
        no_show=Count("id", filter=Q(status=Appointment.Status.NO_SHOW)),
    )
    total = totals["total"] or 1
    totals["cancellation_rate"] = round((totals["cancelled"] / total) * 100, 1)
    totals["no_show_rate"] = round((totals["no_show"] / total) * 100, 1)
    return totals


def platform_overview():
    appointments = Appointment.objects.aggregate(
        total=Count("id"),
        confirmed=Count("id", filter=Q(status=Appointment.Status.CONFIRMED)),
        cancelled=Count("id", filter=Q(status=Appointment.Status.CANCELLED)),
        completed=Count("id", filter=Q(status=Appointment.Status.COMPLETED)),
    )
    revenue = Payment.objects.filter(status=Payment.Status.SUCCEEDED).aggregate(total=Sum("amount"))["total"] or 0
    top_specialties = (
        Specialty.objects.annotate(professional_count=Count("professionals", distinct=True))
        .order_by("-professional_count")[:5]
    )
    return {
        "appointments": appointments,
        "revenue": revenue,
        "top_specialties": top_specialties,
    }


def admin_dashboard_overview():
    """Statistiques agrégées pour le tableau de bord administrateur (carte
    de synthèse). Réutilise les modèles existants, aucune nouvelle requête
    coûteuse hors agrégations indexées (status, role, is_active)."""
    today = timezone.localdate()

    users = User.objects.aggregate(
        total=Count("id"),
        patients=Count("id", filter=Q(role=User.Role.PATIENT, is_active=True)),
        professionals=Count("id", filter=Q(role=User.Role.PROFESSIONAL, is_active=True)),
        clinic_admins=Count("id", filter=Q(role=User.Role.CLINIC_ADMIN, is_active=True)),
    )

    appointments = Appointment.objects.aggregate(
        today=Count("id", filter=Q(start_at__date=today)),
        completed=Count("id", filter=Q(status=Appointment.Status.COMPLETED)),
        cancelled=Count("id", filter=Q(status=Appointment.Status.CANCELLED)),
        confirmed=Count("id", filter=Q(status=Appointment.Status.CONFIRMED)),
        pending=Count("id", filter=Q(status=Appointment.Status.PENDING)),
        teleconsultations=Count("id", filter=Q(location_type=Appointment.LocationType.TELECONSULTATION)),
    )

    revenue = Payment.objects.filter(status=Payment.Status.SUCCEEDED).aggregate(total=Sum("amount"))["total"] or 0

    return {
        "total_users": users["total"],
        "active_patients": users["patients"],
        "active_professionals": users["professionals"],
        "active_clinic_admins": users["clinic_admins"],
        "clinics_count": Clinic.objects.filter(is_active=True).count(),
        "pending_professionals": ProfessionalProfile.objects.filter(
            validation_status=ProfessionalProfile.ValidationStatus.PENDING
        ).count(),
        "appointments_today": appointments["today"],
        "appointments_completed": appointments["completed"],
        "appointments_cancelled": appointments["cancelled"],
        "appointments_confirmed": appointments["confirmed"],
        "appointments_pending": appointments["pending"],
        "teleconsultations_count": appointments["teleconsultations"],
        "revenue_total": revenue,
        "notifications_sent": Notification.objects.count(),
    }


def revenue_by_month(months=6):
    """Revenu des consultations (Payment réussis) sur les `months` derniers mois,
    mois manquants inclus à zéro pour un graphique continu."""
    first_of_this_month = timezone.localdate().replace(day=1)
    month_starts = []
    cursor = first_of_this_month
    for _ in range(months):
        month_starts.append(cursor)
        cursor = (cursor - timedelta(days=1)).replace(day=1)
    month_starts.reverse()

    raw = (
        Payment.objects.filter(status=Payment.Status.SUCCEEDED, created_at__date__gte=month_starts[0])
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(total=Sum("amount"))
    )
    totals_by_month = {row["month"].date(): row["total"] for row in raw}
    return [{"month": m, "total": totals_by_month.get(m, 0)} for m in month_starts]


def count_online_users():
    """Nombre d'utilisateurs authentifiés ayant fait une requête dans les
    dernières minutes (voir apps.core.middleware.OnlinePresenceMiddleware)."""
    try:
        return len(cache.keys(f"{ONLINE_PRESENCE_CACHE_PREFIX}*"))
    except AttributeError:
        # Backend de cache sans support du filtrage par motif (ex. LocMemCache en
        # dev sans Redis) : indicateur indisponible plutôt qu'une erreur.
        return 0


def admin_dashboard_stats():
    """Statistiques complètes du tableau de bord administrateur, regroupées par
    section. Toutes les valeurs proviennent de requêtes ORM réelles (aucune
    donnée simulée)."""
    now = timezone.now()
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    year_start = today.replace(month=1, day=1)

    users = User.objects.aggregate(
        total=Count("id"),
        new_today=Count("id", filter=Q(date_joined__date=today)),
        new_month=Count("id", filter=Q(date_joined__date__gte=month_start)),
        verified=Count("id", filter=Q(is_email_verified=True)),
        unverified=Count("id", filter=Q(is_email_verified=False)),
        blocked=Count("id", filter=Q(is_active=False)),
        active_today=Count("id", filter=Q(last_login__date=today)),
        patients=Count("id", filter=Q(role=User.Role.PATIENT)),
        professionals=Count("id", filter=Q(role=User.Role.PROFESSIONAL)),
        clinic_admins=Count("id", filter=Q(role=User.Role.CLINIC_ADMIN)),
        admins=Count("id", filter=Q(role=User.Role.PLATFORM_ADMIN)),
    )

    subscriptions = Subscription.objects.aggregate(
        active=Count("id", filter=Q(status=Subscription.Status.ACTIVE)),
        expired=Count("id", filter=Q(status=Subscription.Status.EXPIRED)),
        trial=Count("id", filter=Q(status=Subscription.Status.TRIAL)),
        cancelled=Count("id", filter=Q(status=Subscription.Status.CANCELLED)),
    )
    subscriptions["plans_active"] = SubscriptionPlan.objects.filter(is_active=True).count()

    invoices = Invoice.objects.aggregate(
        paid=Count("id", filter=Q(status=Invoice.Status.PAID)),
        unpaid=Count("id", filter=Q(status__in=[Invoice.Status.ISSUED, Invoice.Status.DRAFT])),
    )

    payments = Payment.objects.filter(status=Payment.Status.SUCCEEDED).aggregate(
        today_count=Count("id", filter=Q(created_at__date=today)),
        month_count=Count("id", filter=Q(created_at__date__gte=month_start)),
        revenue_today=Sum("amount", filter=Q(created_at__date=today)),
        revenue_week=Sum("amount", filter=Q(created_at__date__gte=week_start)),
        revenue_month=Sum("amount", filter=Q(created_at__date__gte=month_start)),
        revenue_year=Sum("amount", filter=Q(created_at__date__gte=year_start)),
        revenue_total=Sum("amount"),
    )
    for key in ("revenue_today", "revenue_week", "revenue_month", "revenue_year", "revenue_total"):
        payments[key] = payments[key] or 0

    subscription_revenue_total = (
        SubscriptionPayment.objects.filter(status=SubscriptionPayment.Status.SUCCEEDED).aggregate(
            total=Sum("amount")
        )["total"]
        or 0
    )

    appointments = Appointment.objects.aggregate(
        today=Count("id", filter=Q(start_at__date=today)),
        tomorrow=Count("id", filter=Q(start_at__date=tomorrow)),
        pending=Count("id", filter=Q(status=Appointment.Status.PENDING)),
        confirmed=Count("id", filter=Q(status=Appointment.Status.CONFIRMED)),
        completed=Count("id", filter=Q(status=Appointment.Status.COMPLETED)),
        cancelled=Count("id", filter=Q(status=Appointment.Status.CANCELLED)),
        no_show=Count("id", filter=Q(status=Appointment.Status.NO_SHOW)),
        teleconsultations=Count("id", filter=Q(location_type=Appointment.LocationType.TELECONSULTATION)),
    )

    communications = {
        "notifications_sent": Notification.objects.count(),
        "emails_sent": NotificationDeliveryLog.objects.filter(
            channel=NotificationDeliveryLog.Channel.EMAIL,
            status__in=[NotificationDeliveryLog.Status.SENT, NotificationDeliveryLog.Status.DELIVERED],
        ).count(),
        "sms_sent": NotificationDeliveryLog.objects.filter(
            channel=NotificationDeliveryLog.Channel.SMS,
            status__in=[NotificationDeliveryLog.Status.SENT, NotificationDeliveryLog.Status.DELIVERED],
        ).count(),
    }

    security = LoginAttempt.objects.aggregate(
        total=Count("id"),
        successful=Count("id", filter=Q(success=True)),
        failed=Count("id", filter=Q(success=False)),
    )
    security["email_codes_used"] = EmailVerificationToken.objects.filter(is_used=True).count()
    security["sms_codes_used"] = PhoneOTP.objects.filter(is_used=True).count()

    documents = MedicalRecordEntry.objects.aggregate(
        total=Count("id"),
        prescriptions=Count("id", filter=Q(entry_type=MedicalRecordEntry.EntryType.PRESCRIPTION)),
        lab_results=Count("id", filter=Q(entry_type=MedicalRecordEntry.EntryType.LAB_RESULT)),
    )

    return {
        "users": users,
        "clinics_active": Clinic.objects.filter(is_active=True).count(),
        "pending_professionals": ProfessionalProfile.objects.filter(
            validation_status=ProfessionalProfile.ValidationStatus.PENDING
        ).count(),
        "subscriptions": subscriptions,
        "invoices": invoices,
        "payments": payments,
        "subscription_revenue_total": subscription_revenue_total,
        "revenue_total_platform": payments["revenue_total"] + subscription_revenue_total,
        "appointments": appointments,
        "communications": communications,
        "security": security,
        "documents": documents,
        "online_now": count_online_users(),
        "generated_at": now,
    }


def _zero_filled_daily_counts(queryset, date_field, days):
    """Série temporelle jour par jour sur `days` jours, avec les jours sans
    donnée explicitement à zéro (nécessaire pour un graphique en ligne propre)."""
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    raw = (
        queryset.filter(**{f"{date_field}__date__gte": start})
        .annotate(day=TruncDate(date_field))
        .values("day")
        .annotate(total=Count("id"))
    )
    counts_by_day = {row["day"]: row["total"] for row in raw}
    return [
        {"day": start + timedelta(days=offset), "total": counts_by_day.get(start + timedelta(days=offset), 0)}
        for offset in range(days)
    ]


def registrations_by_day(days=30):
    return _zero_filled_daily_counts(User.objects.all(), "date_joined", days)


def appointments_by_day(days=30):
    return _zero_filled_daily_counts(Appointment.objects.all(), "start_at", days)


def users_by_role():
    counts = {row["role"]: row["total"] for row in User.objects.values("role").annotate(total=Count("id"))}
    return {
        "patients": counts.get(User.Role.PATIENT, 0),
        "professionals": counts.get(User.Role.PROFESSIONAL, 0),
        "clinic_admins": counts.get(User.Role.CLINIC_ADMIN, 0),
        "admins": counts.get(User.Role.PLATFORM_ADMIN, 0),
    }


def payment_methods_breakdown():
    labels = dict(Payment.Method.choices)
    rows = (
        Payment.objects.filter(status=Payment.Status.SUCCEEDED)
        .values("payment_method")
        .annotate(total=Count("id"))
        .order_by("-total")
    )
    return [{"label": labels.get(row["payment_method"], row["payment_method"]), "total": row["total"]} for row in rows]


def admin_alerts():
    """Points d'attention à afficher en tête de tableau de bord : abonnements
    qui expirent bientôt, paiements échoués récents, comptes bloqués."""
    now = timezone.now()
    soon = now + timedelta(days=7)
    return {
        "expiring_subscriptions": (
            Subscription.objects.filter(
                status=Subscription.Status.ACTIVE, current_period_end__gte=now, current_period_end__lte=soon
            )
            .select_related("professional__user", "clinic", "plan")
            .order_by("current_period_end")[:5]
        ),
        "failed_payments": (
            Payment.objects.filter(status=Payment.Status.FAILED)
            .select_related("invoice__patient__user")
            .order_by("-created_at")[:5]
        ),
        "blocked_accounts_count": User.objects.filter(is_active=False).count(),
    }


def recent_users(limit=8):
    return User.objects.order_by("-date_joined")[:limit]


def recent_payments(limit=8):
    return Payment.objects.select_related("invoice__patient__user").order_by("-created_at")[:limit]


def upcoming_appointments(limit=8):
    return (
        Appointment.objects.filter(
            start_at__gte=timezone.now(),
            status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
        )
        .select_related("patient__user", "professional__user")
        .order_by("start_at")[:limit]
    )
