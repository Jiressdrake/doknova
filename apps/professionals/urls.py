from django.urls import path

from . import views
from apps.subscriptions.views import SubscriptionManagementView

app_name = "professionals"

urlpatterns = [
    path("mon-profil/", views.ProfessionalProfileEditView.as_view(), name="profile_edit"),
    path("abonnement/", SubscriptionManagementView.as_view(), name="subscription_management"),
    path("agenda/", views.ProfessionalCalendarView.as_view(), name="professional_calendar"),
    path("disponibilites/", views.AvailabilityListView.as_view(), name="availability_manage"),
    path("disponibilites/nouvelle/", views.AvailabilityCreateView.as_view(), name="availability_create"),
    path("disponibilites/<int:pk>/supprimer/", views.AvailabilityDeleteView.as_view(), name="availability_delete"),
    path(
        "disponibilites/exceptions/nouvelle/",
        views.AvailabilityExceptionCreateView.as_view(),
        name="availability_exception_create",
    ),
    path(
        "disponibilites/exceptions/<int:pk>/supprimer/",
        views.AvailabilityExceptionDeleteView.as_view(),
        name="availability_exception_delete",
    ),
    path("patients/", views.ProfessionalPatientsListView.as_view(), name="professional_patients"),
    path("patients/<uuid:pk>/", views.ProfessionalPatientDetailView.as_view(), name="professional_patient_detail"),
    path("rapports/", views.ProfessionalReportsView.as_view(), name="professional_reports"),
]
