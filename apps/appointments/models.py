from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class Appointment(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        CONFIRMED = "CONFIRMED", "Confirmé"
        CANCELLED = "CANCELLED", "Annulé"
        COMPLETED = "COMPLETED", "Terminé"
        NO_SHOW = "NO_SHOW", "Absence"

    class LocationType(models.TextChoices):
        IN_PERSON = "IN_PERSON", "Présentiel"
        TELECONSULTATION = "TELECONSULTATION", "Téléconsultation"

    patient = models.ForeignKey(
        "patients.PatientProfile", on_delete=models.CASCADE, related_name="appointments", verbose_name="Patient"
    )
    professional = models.ForeignKey(
        "professionals.ProfessionalProfile",
        on_delete=models.CASCADE,
        related_name="appointments",
        verbose_name="Professionnel",
    )
    clinic = models.ForeignKey(
        "clinics.Clinic", on_delete=models.SET_NULL, null=True, blank=True, related_name="appointments"
    )
    start_at = models.DateTimeField("Début")
    end_at = models.DateTimeField("Fin")
    location_type = models.CharField("Type", max_length=20, choices=LocationType.choices)
    status = models.CharField("Statut", max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cancelled_appointments",
    )
    cancellation_reason = models.TextField("Motif d'annulation", blank=True)
    reason_for_visit = models.TextField("Motif de la consultation", blank=True)
    patient_city = models.CharField("Ville du patient", max_length=100, blank=True)
    patient_quartier = models.CharField("Quartier du patient", max_length=100, blank=True)
    patient_latitude = models.DecimalField("Latitude", max_digits=9, decimal_places=6, null=True, blank=True)
    patient_longitude = models.DecimalField("Longitude", max_digits=9, decimal_places=6, null=True, blank=True)
    consultation_fee = models.DecimalField("Tarif", max_digits=10, decimal_places=2)
    reminder_24h_sent = models.BooleanField(default=False)
    reminder_1h_sent = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Rendez-vous"
        verbose_name_plural = "Rendez-vous"
        ordering = ["-start_at"]
        indexes = [
            models.Index(fields=["patient", "status", "start_at"]),
            models.Index(fields=["professional", "status", "start_at"]),
            models.Index(fields=["status", "start_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["professional", "start_at"],
                condition=models.Q(status__in=["PENDING", "CONFIRMED"]),
                name="unique_active_appointment_per_professional_slot",
            ),
            models.CheckConstraint(check=models.Q(end_at__gt=models.F("start_at")), name="appointment_end_after_start"),
        ]

    def __str__(self):
        return f"{self.patient} avec {self.professional} le {self.start_at:%d/%m/%Y %H:%M}"


class AppointmentStatusHistory(models.Model):
    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name="status_history")
    from_status = models.CharField(max_length=12, choices=Appointment.Status.choices, blank=True)
    to_status = models.CharField(max_length=12, choices=Appointment.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    changed_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Historique de statut"
        verbose_name_plural = "Historiques de statut"
        ordering = ["-changed_at"]

    def __str__(self):
        return f"{self.appointment_id} : {self.from_status} → {self.to_status}"
