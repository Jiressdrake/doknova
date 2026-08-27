from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.views import View
from django.views.generic import ListView

from .models import Notification
from .services import mark_all_read, mark_read


class NotificationListView(LoginRequiredMixin, ListView):
    template_name = "pages/notifications/list.html"
    context_object_name = "notifications"
    paginate_by = 20

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).order_by("-created_at")

    def get_context_data(self, **kwargs):
        from apps.accounts.models import User

        context = super().get_context_data(**kwargs)
        layouts = {
            User.Role.PATIENT: "layouts/layout_patient.html",
            User.Role.PROFESSIONAL: "layouts/layout_professional.html",
            User.Role.CLINIC_ADMIN: "layouts/layout_clinic.html",
        }
        context["base_layout"] = layouts.get(self.request.user.role, "layouts/layout_public.html")
        return context


class NotificationDropdownView(LoginRequiredMixin, ListView):
    template_name = "pages/notifications/partials/_notification_dropdown.html"
    context_object_name = "notifications"

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).order_by("-created_at")[:8]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["unread_count"] = Notification.objects.filter(recipient=self.request.user, is_read=False).count()
        return context


class NotificationMarkReadView(LoginRequiredMixin, View):
    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
        mark_read(notification)
        return HttpResponse(status=204)


class NotificationMarkAllReadView(LoginRequiredMixin, View):
    def post(self, request):
        mark_all_read(request.user)
        return HttpResponse(status=204)
