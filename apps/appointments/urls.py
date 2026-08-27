from django.urls import path

from . import views

app_name = "appointments"

urlpatterns = [
    path("", views.AppointmentListView.as_view(), name="appointment_list"),
    path("nouveau/", views.BookingWizardView.as_view(), name="booking_wizard"),
    path("<uuid:pk>/", views.AppointmentDetailView.as_view(), name="appointment_detail"),
    path("<uuid:pk>/annuler/", views.AppointmentCancelView.as_view(), name="appointment_cancel"),
]
