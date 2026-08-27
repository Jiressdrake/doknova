from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import DetailView, ListView

from apps.accounts.models import User
from apps.core.permissions import RoleRequiredMixin
from apps.patients.models import PatientProfile
from apps.professionals.models import ProfessionalProfile

from .models import Conversation
from .services import conversations_for_user, get_or_create_conversation, mark_conversation_read, unread_count

BASE_LAYOUT_BY_ROLE = {
    User.Role.PATIENT: "layouts/layout_patient.html",
    User.Role.PROFESSIONAL: "layouts/layout_professional.html",
}


class ConversationListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.PATIENT, User.Role.PROFESSIONAL)
    template_name = "pages/messaging/conversation_list.html"
    context_object_name = "conversations"

    def get_queryset(self):
        return conversations_for_user(self.request.user).prefetch_related("messages")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["base_layout"] = BASE_LAYOUT_BY_ROLE[self.request.user.role]
        context["unread_by_conversation"] = {
            c.pk: unread_count(c, self.request.user) for c in context["conversations"]
        }
        return context


class ConversationDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (User.Role.PATIENT, User.Role.PROFESSIONAL)
    model = Conversation
    template_name = "pages/messaging/conversation_detail.html"
    context_object_name = "conversation"

    def get_queryset(self):
        return Conversation.objects.select_related("patient__user", "professional__user")

    def get_object(self, queryset=None):
        conversation = super().get_object(queryset)
        if not conversation.is_participant(self.request.user):
            raise PermissionDenied("Vous n'avez pas accès à cette conversation.")
        return conversation

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        mark_conversation_read(self.object, self.request.user)
        context["base_layout"] = BASE_LAYOUT_BY_ROLE[self.request.user.role]
        history = self.object.messages.select_related("sender").order_by("created_at")
        context["messages_history_json"] = [
            {
                "content": message.content,
                "sender_id": str(message.sender_id),
                "sender_name": message.sender.get_full_name() or message.sender.email,
                "created_at": message.created_at.isoformat(),
            }
            for message in history
        ]
        context["other_user"] = self.object.other_participant(self.request.user)
        return context


class ConversationStartView(RoleRequiredMixin, View):
    allowed_roles = (User.Role.PATIENT, User.Role.PROFESSIONAL)

    def get(self, request):
        if request.user.is_patient:
            professional = get_object_or_404(ProfessionalProfile, slug=request.GET.get("professional"))
            patient = request.user.patient_profile
            fallback_url = "professional_detail"
            fallback_kwargs = {"slug": professional.slug}
        else:
            patient = get_object_or_404(PatientProfile, pk=request.GET.get("patient"))
            professional = request.user.professional_profile
            fallback_url = "professionals:professional_patient_detail"
            fallback_kwargs = {"pk": patient.pk}

        try:
            conversation = get_or_create_conversation(patient, professional)
        except PermissionDenied as exc:
            messages.error(request, str(exc))
            return redirect(fallback_url, **fallback_kwargs)

        return redirect("messaging:conversation_detail", pk=conversation.pk)
