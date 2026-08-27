from django.urls import path

from . import views
from apps.subscriptions.views import ClinicSubscriptionManagementView

app_name = "clinics"

urlpatterns = [
    path("abonnement/", ClinicSubscriptionManagementView.as_view(), name="clinic_subscription_management"),
    path("equipe/", views.ClinicTeamView.as_view(), name="clinic_team"),
    path("equipe/inviter/", views.ClinicInviteMemberView.as_view(), name="clinic_invite_member"),
    path("planning/", views.ClinicPlanningView.as_view(), name="clinic_planning"),
    path("services/", views.ClinicServicesView.as_view(), name="clinic_services"),
    path("services/nouveau/", views.ClinicServiceCreateView.as_view(), name="clinic_service_create"),
    path("services/<int:pk>/supprimer/", views.ClinicServiceDeleteView.as_view(), name="clinic_service_delete"),
]
