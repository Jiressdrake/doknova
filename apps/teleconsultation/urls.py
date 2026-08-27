from django.urls import path

from . import views

app_name = "teleconsultation"

urlpatterns = [
    path("salle/<uuid:room_token>/", views.TeleconsultationRoomView.as_view(), name="room"),
    path(
        "salle/<uuid:room_token>/documents/",
        views.TeleconsultationDocumentUploadView.as_view(),
        name="document_upload",
    ),
    path(
        "salle/<uuid:room_token>/documents/<int:pk>/",
        views.TeleconsultationDocumentDownloadView.as_view(),
        name="document_download",
    ),
]
