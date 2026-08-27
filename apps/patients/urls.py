from django.urls import path

from . import views

app_name = "patients"

urlpatterns = [
    path("dossier-medical/", views.MedicalRecordListView.as_view(), name="medical_record"),
]
