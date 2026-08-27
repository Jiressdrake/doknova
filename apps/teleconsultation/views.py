from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import DetailView

from .models import TeleconsultationDocument, TeleconsultationSession


class TeleconsultationRoomView(LoginRequiredMixin, DetailView):
    model = TeleconsultationSession
    slug_field = "room_token"
    slug_url_kwarg = "room_token"
    template_name = "pages/teleconsultation/room.html"
    context_object_name = "session"

    def get_object(self, queryset=None):
        from apps.subscriptions.services import has_feature as sub_has_feature

        session = get_object_or_404(
            TeleconsultationSession.objects.select_related(
                "appointment__patient__user", "appointment__professional__user"
            ),
            room_token=self.kwargs["room_token"],
        )
        if not session.is_participant(self.request.user) and not self.request.user.is_platform_admin:
            raise PermissionDenied("Vous n'avez pas accès à cette téléconsultation.")

        professional = session.appointment.professional
        if not sub_has_feature("teleconsultation", professional=professional):
            raise PermissionDenied(
                "La téléconsultation n'est pas disponible avec l'abonnement actuel de ce praticien."
            )
        return session

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["documents"] = self.object.documents.select_related("uploaded_by").order_by("-created_at")
        context["messages_history"] = self.object.messages.select_related("sender").order_by("created_at")
        context["is_initiator"] = self.request.user.id == self.object.appointment.patient.user_id
        return context


class TeleconsultationDocumentUploadView(LoginRequiredMixin, View):
    def post(self, request, room_token):
        session = get_object_or_404(TeleconsultationSession, room_token=room_token)
        if not session.is_participant(request.user):
            raise PermissionDenied

        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return redirect("teleconsultation:room", room_token=room_token)

        TeleconsultationDocument.objects.create(
            session=session,
            uploaded_by=request.user,
            file=uploaded_file,
            original_filename=uploaded_file.name,
            content_type=uploaded_file.content_type or "",
            file_size=uploaded_file.size,
        )
        return redirect("teleconsultation:room", room_token=room_token)


class TeleconsultationDocumentDownloadView(LoginRequiredMixin, View):
    def get(self, request, room_token, pk):
        session = get_object_or_404(TeleconsultationSession, room_token=room_token)
        if not session.is_participant(request.user) and not request.user.is_platform_admin:
            raise PermissionDenied
        document = get_object_or_404(TeleconsultationDocument, pk=pk, session=session)
        if not document.file:
            raise Http404
        return FileResponse(document.file.open("rb"), as_attachment=True, filename=document.original_filename)
