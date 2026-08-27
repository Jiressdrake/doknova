import calendar
from datetime import date, datetime, timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, ListView

from apps.accounts.models import User
from apps.core.permissions import RoleRequiredMixin
from apps.professionals.models import ProfessionalProfile
from apps.professionals.services import search_professionals

from .exceptions import SlotUnavailableError
from .forms import BookingConfirmForm, CancelAppointmentForm
from .models import Appointment
from .services import book_appointment, cancel_appointment, get_available_slots

SLOT_DATETIME_FORMAT = "%Y%m%dT%H%M"


BASE_LAYOUT_BY_ROLE = {
    User.Role.PATIENT: "layouts/layout_patient.html",
    User.Role.PROFESSIONAL: "layouts/layout_professional.html",
    User.Role.CLINIC_ADMIN: "layouts/layout_clinic.html",
    User.Role.PLATFORM_ADMIN: "layouts/layout_admin.html",
}


class AppointmentListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.PATIENT, User.Role.PROFESSIONAL, User.Role.PLATFORM_ADMIN)
    template_name = "pages/patient/appointments_list.html"
    context_object_name = "appointments"
    paginate_by = 15

    def get_queryset(self):
        user = self.request.user
        queryset = Appointment.objects.select_related(
            "patient__user", "professional__user", "clinic"
        ).prefetch_related("professional__specialties")
        if user.role == User.Role.PATIENT:
            queryset = queryset.filter(patient=user.patient_profile)
        elif user.role == User.Role.PROFESSIONAL:
            queryset = queryset.filter(professional=user.professional_profile)

        if self.get_tab() == "past":
            return queryset.filter(start_at__lt=timezone.now()).order_by("-start_at")
        return queryset.filter(start_at__gte=timezone.now()).order_by("start_at")

    def get_tab(self):
        return "past" if self.request.GET.get("tab") == "past" else "upcoming"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["base_layout"] = BASE_LAYOUT_BY_ROLE[self.request.user.role]
        context["tab"] = self.get_tab()
        return context


class AppointmentDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (User.Role.PATIENT, User.Role.PROFESSIONAL, User.Role.PLATFORM_ADMIN)
    model = Appointment
    template_name = "pages/patient/appointment_detail.html"
    context_object_name = "appointment"

    def get_queryset(self):
        user = self.request.user
        queryset = Appointment.objects.select_related("patient__user", "professional__user", "clinic")
        if user.role == User.Role.PATIENT:
            return queryset.filter(patient=user.patient_profile)
        if user.role == User.Role.PROFESSIONAL:
            return queryset.filter(professional=user.professional_profile)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["base_layout"] = BASE_LAYOUT_BY_ROLE[self.request.user.role]
        return context


class AppointmentCancelView(RoleRequiredMixin, View):
    allowed_roles = (User.Role.PATIENT, User.Role.PROFESSIONAL)

    def get_queryset(self):
        user = self.request.user
        queryset = Appointment.objects.all()
        if user.role == User.Role.PATIENT:
            return queryset.filter(patient=user.patient_profile)
        return queryset.filter(professional=user.professional_profile)

    def post(self, request, pk):
        appointment = get_object_or_404(self.get_queryset(), pk=pk)
        form = CancelAppointmentForm(request.POST)
        reason = form.data.get("cancellation_reason", "") if form.is_valid() else ""
        try:
            cancel_appointment(appointment, actor=request.user, reason=reason)
            messages.success(request, "Le rendez-vous a été annulé.")
        except Exception:
            messages.error(request, "Ce rendez-vous ne peut plus être annulé.")
        return redirect("appointments:appointment_detail", pk=pk)


class BookingWizardView(RoleRequiredMixin, View):
    """Vue unique orchestrant le wizard de réservation en HTMX, piloté par
    le paramètre de requête ``step`` (specialty -> calendar -> slots -> confirm)."""

    allowed_roles = (User.Role.PATIENT,)

    def get(self, request):
        step = request.GET.get("step", "specialty")
        handler = {
            "specialty": self._step_specialty,
            "calendar": self._step_calendar,
            "slots": self._step_slots,
            "confirm": self._step_confirm,
        }.get(step, self._step_specialty)
        return handler(request)

    def post(self, request):
        return self._submit(request)

    def _render(self, request, partial_template, full_template, context):
        # Une navigation SPA (hx-boost) attend la page complete ; seuls les
        # echanges internes au tunnel recoivent le fragment d'etape.
        if request.htmx and not request.htmx.boosted:
            return render(request, partial_template, context)
        return render(request, full_template, context)

    def _step_specialty(self, request):
        context = {
            "query": request.GET.get("q", ""),
            "specialty": request.GET.get("specialite", ""),
            "city": request.GET.get("ville", ""),
        }
        context["results"] = search_professionals(
            query=context["query"], specialty_slug=context["specialty"], city=context["city"]
        )
        return self._render(
            request,
            "pages/patient/partials/_booking_step_specialty.html",
            "pages/patient/booking_wizard.html",
            {**context, "step": "specialty"},
        )

    def _step_calendar(self, request):
        professional = get_object_or_404(
            ProfessionalProfile, pk=request.GET.get("professional"),
            validation_status=ProfessionalProfile.ValidationStatus.APPROVED,
        )
        today = timezone.localdate()
        month_param = request.GET.get("month")
        if month_param:
            year, month = (int(part) for part in month_param.split("-"))
        else:
            year, month = today.year, today.month

        first_day = date(year, month, 1)
        last_day = date(year, month, calendar.monthrange(year, month)[1])
        slots = get_available_slots(professional, max(first_day, today), last_day)
        available_dates = sorted({slot[0].date() for slot in slots})

        next_month = (first_day.replace(day=28) + timedelta(days=4)).replace(day=1)
        prev_month = (first_day - timedelta(days=1)).replace(day=1)

        context = {
            "step": "calendar",
            "professional": professional,
            "year": year,
            "month": month,
            "month_label": date(year, month, 1),
            "month_days": calendar.Calendar(firstweekday=0).itermonthdates(year, month),
            "available_dates": available_dates,
            "today": today,
            "next_month": f"{next_month.year}-{next_month.month:02d}",
            "prev_month": f"{prev_month.year}-{prev_month.month:02d}",
        }
        return self._render(
            request,
            "pages/patient/partials/_booking_step_calendar.html",
            "pages/patient/booking_wizard.html",
            context,
        )

    def _step_slots(self, request):
        professional = get_object_or_404(ProfessionalProfile, pk=request.GET.get("professional"))
        selected_date = datetime.strptime(request.GET["date"], "%Y-%m-%d").date()
        slots = get_available_slots(professional, selected_date, selected_date)
        context = {
            "step": "slots",
            "professional": professional,
            "selected_date": selected_date,
            "slots": [
                {"start": s, "end": e, "token": s.strftime(SLOT_DATETIME_FORMAT)} for s, e in slots
            ],
        }
        return self._render(
            request, "pages/patient/partials/_booking_step_slots.html", "pages/patient/booking_wizard.html", context
        )

    def _resolve_slot(self, professional, slot_token):
        start_at = timezone.make_aware(datetime.strptime(slot_token, SLOT_DATETIME_FORMAT))
        for slot_start, slot_end in get_available_slots(professional, start_at.date(), start_at.date()):
            if slot_start == start_at:
                return slot_start, slot_end
        raise SlotUnavailableError("Ce créneau n'est plus disponible. Veuillez en choisir un autre.")

    def _step_confirm(self, request):
        professional = get_object_or_404(ProfessionalProfile, pk=request.GET.get("professional"))
        try:
            start_at, end_at = self._resolve_slot(professional, request.GET["slot"])
        except SlotUnavailableError:
            messages.error(request, "Ce créneau n'est plus disponible. Veuillez en choisir un autre.")
            return redirect(f"{reverse('appointments:booking_wizard')}?step=calendar&professional={professional.pk}")
        context = {
            "step": "confirm",
            "professional": professional,
            "start_at": start_at,
            "end_at": end_at,
            "slot_token": request.GET["slot"],
            "form": BookingConfirmForm(initial={"location_type": Appointment.LocationType.IN_PERSON}),
        }
        return self._render(
            request, "pages/patient/partials/_booking_step_confirm.html", "pages/patient/booking_wizard.html", context
        )

    def _submit(self, request):
        professional = get_object_or_404(ProfessionalProfile, pk=request.POST.get("professional"))
        try:
            start_at, end_at = self._resolve_slot(professional, request.POST["slot"])
        except SlotUnavailableError as exc:
            messages.error(request, str(exc))
            return redirect(f"{reverse('appointments:booking_wizard')}?step=calendar&professional={professional.pk}")
        form = BookingConfirmForm(request.POST)

        if not form.is_valid():
            return render(
                request,
                "pages/patient/partials/_booking_step_confirm.html",
                {
                    "step": "confirm",
                    "professional": professional,
                    "start_at": start_at,
                    "end_at": end_at,
                    "slot_token": request.POST["slot"],
                    "form": form,
                },
            )

        try:
            appointment = book_appointment(
                patient=request.user.patient_profile,
                professional=professional,
                start_at=start_at,
                end_at=end_at,
                location_type=form.cleaned_data["location_type"],
                reason_for_visit=form.cleaned_data["reason_for_visit"],
                clinic=professional.clinic,
                patient_city=form.cleaned_data.get("patient_city", ""),
                patient_quartier=form.cleaned_data.get("patient_quartier", ""),
                patient_latitude=form.cleaned_data.get("patient_latitude"),
                patient_longitude=form.cleaned_data.get("patient_longitude"),
            )
        except SlotUnavailableError as exc:
            form.add_error(None, str(exc))
            return render(
                request,
                "pages/patient/partials/_booking_step_confirm.html",
                {
                    "step": "confirm",
                    "professional": professional,
                    "start_at": start_at,
                    "end_at": end_at,
                    "slot_token": request.POST["slot"],
                    "form": form,
                },
            )

        redirect_url = reverse("appointments:appointment_detail", args=[appointment.pk])
        if request.htmx and not request.htmx.boosted:
            response = render(
                request, "pages/patient/partials/_booking_confirmation.html", {"appointment": appointment}
            )
            response["HX-Redirect"] = redirect_url
            return response
        return redirect(redirect_url)
