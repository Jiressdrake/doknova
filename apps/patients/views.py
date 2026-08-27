from django.db.models import Count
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

    ENTRY_TYPE_ICONS = {
        MedicalRecordEntry.EntryType.CONSULTATION_NOTE: "clipboard",
        MedicalRecordEntry.EntryType.PRESCRIPTION: "prescription",
        MedicalRecordEntry.EntryType.LAB_RESULT: "activity",
        MedicalRecordEntry.EntryType.DIAGNOSIS: "stethoscope",
        MedicalRecordEntry.EntryType.VACCINATION: "shield-check",
        MedicalRecordEntry.EntryType.DOCUMENT: "document",
    }

    def get_active_type(self):
        entry_type = self.request.GET.get("type", "")
        return entry_type if entry_type in MedicalRecordEntry.EntryType.values else ""

    def get_queryset(self):
        log_action(AuditLog.Action.VIEW_MEDICAL_RECORD, actor=self.request.user, request=self.request)
        queryset = (
            MedicalRecordEntry.objects.filter(patient=self.request.user.patient_profile)
            .select_related("author", "appointment")
            .order_by("-created_at")
        )
        active_type = self.get_active_type()
        if active_type:
            queryset = queryset.filter(entry_type=active_type)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        counts = dict(
            MedicalRecordEntry.objects.filter(patient=self.request.user.patient_profile)
            .values_list("entry_type")
            .annotate(total=Count("id"))
        )
        context["active_type"] = self.get_active_type()
        context["categories"] = [
            {
                "value": value,
                "label": label,
                "count": counts.get(value, 0),
                "icon": self.ENTRY_TYPE_ICONS.get(value, "document"),
            }
            for value, label in MedicalRecordEntry.EntryType.choices
        ]
        return context
