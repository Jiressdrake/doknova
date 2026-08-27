from django.urls import path

from . import views, views_admin

app_name = "dashboard"

urlpatterns = [
    path("", views.DashboardRedirectView.as_view(), name="redirect"),
    path("patient/", views.PatientDashboardView.as_view(), name="patient_dashboard"),
    path("professionnel/", views.ProfessionalDashboardView.as_view(), name="professional_dashboard"),
    path("etablissement/", views.ClinicDashboardView.as_view(), name="clinic_dashboard"),
    # --- Administration ---
    path("administration/", views_admin.AdminOverviewView.as_view(), name="admin_overview"),
    path("administration/utilisateurs/", views_admin.AdminUserListView.as_view(), name="admin_user_list"),
    path(
        "administration/utilisateurs/nouveau/",
        views_admin.AdminUserCreateChooseView.as_view(),
        name="admin_user_create_choose",
    ),
    path(
        "administration/utilisateurs/nouveau/patient/",
        views_admin.AdminUserCreatePatientView.as_view(),
        name="admin_user_create_patient",
    ),
    path(
        "administration/utilisateurs/nouveau/professionnel/",
        views_admin.AdminUserCreateProfessionalView.as_view(),
        name="admin_user_create_professional",
    ),
    path(
        "administration/utilisateurs/nouveau/etablissement/",
        views_admin.AdminUserCreateClinicAdminView.as_view(),
        name="admin_user_create_clinic",
    ),
    path("administration/utilisateurs/<uuid:pk>/", views_admin.AdminUserDetailView.as_view(), name="admin_user_detail"),
    path(
        "administration/utilisateurs/<uuid:pk>/suspendre/",
        views_admin.AdminUserSuspendView.as_view(),
        name="admin_user_suspend",
    ),
    path(
        "administration/utilisateurs/<uuid:pk>/activer/",
        views_admin.AdminUserActivateView.as_view(),
        name="admin_user_activate",
    ),
    path(
        "administration/utilisateurs/<uuid:pk>/supprimer/",
        views_admin.AdminUserDeleteView.as_view(),
        name="admin_user_delete",
    ),
    path(
        "administration/professionnels/",
        views_admin.AdminProfessionalListView.as_view(),
        name="admin_professional_list",
    ),
    path(
        "administration/professionnels/<uuid:pk>/valider/",
        views_admin.AdminProfessionalApproveView.as_view(),
        name="admin_professional_approve",
    ),
    path(
        "administration/professionnels/<uuid:pk>/rejeter/",
        views_admin.AdminProfessionalRejectView.as_view(),
        name="admin_professional_reject",
    ),
    path(
        "administration/rendez-vous/",
        views_admin.AdminAppointmentCalendarView.as_view(),
        name="admin_appointment_calendar",
    ),
    path(
        "administration/rendez-vous/<uuid:pk>/confirmer/",
        views_admin.AdminAppointmentConfirmView.as_view(),
        name="admin_appointment_confirm",
    ),
    path(
        "administration/rendez-vous/<uuid:pk>/annuler/",
        views_admin.AdminAppointmentCancelView.as_view(),
        name="admin_appointment_cancel",
    ),
    path("administration/etablissements/", views_admin.AdminClinicListView.as_view(), name="admin_clinic_list"),
    path(
        "administration/etablissements/nouveau/",
        views_admin.AdminClinicCreateView.as_view(),
        name="admin_clinic_create",
    ),
    path(
        "administration/notifications/",
        views_admin.AdminNotificationListView.as_view(),
        name="admin_notification_list",
    ),
    path(
        "administration/notifications/envoyer/",
        views_admin.AdminNotificationSendView.as_view(),
        name="admin_notification_send",
    ),
    path("administration/audit/", views_admin.AdminAuditLogView.as_view(), name="admin_audit_log"),
    path("administration/systeme/", views_admin.AdminSystemInfoView.as_view(), name="admin_system_info"),
    # --- Abonnements ---
    path("administration/abonnements/", views_admin.AdminSubscriptionOverviewView.as_view(), name="admin_subscription_overview"),
    path("administration/abonnements/liste/", views_admin.AdminSubscriptionListView.as_view(), name="admin_subscription_list"),
    path("administration/abonnements/<uuid:pk>/", views_admin.AdminSubscriptionDetailView.as_view(), name="admin_subscription_detail"),
    path(
        "administration/abonnements/plans/",
        views_admin.AdminSubscriptionPlanListView.as_view(),
        name="admin_subscription_plan_list",
    ),
    path(
        "administration/abonnements/plans/nouveau/",
        views_admin.AdminSubscriptionPlanCreateView.as_view(),
        name="admin_subscription_plan_create",
    ),
    path(
        "administration/abonnements/plans/<slug:slug>/",
        views_admin.AdminSubscriptionPlanEditView.as_view(),
        name="admin_subscription_plan_edit",
    ),
]
