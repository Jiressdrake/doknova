from django.views.generic import ListView

from apps.accounts.models import User
from apps.core.audit import log_action
from apps.core.models import AuditLog
from apps.core.permissions import RoleRequiredMixin

from .models import MedicalRecordEntry


class MedicalRecordListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.PATIENT,)
    template_name = "pages/patient/medical_record.html"
    context_object_name = "entries"
    paginate_by = 20

    def get_queryset(self):
        log_action(AuditLog.Action.VIEW_MEDICAL_RECORD, actor=self.request.user, request=self.request)
        return (
            MedicalRecordEntry.objects.filter(patient=self.request.user.patient_profile)
            .select_related("author", "appointment")
            .order_by("-created_at")
        )
