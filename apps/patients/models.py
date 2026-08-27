from django.conf import settings
from django.db import models

from apps.core.models import BaseModel
from apps.core.validators import validate_document_extension, validate_document_size


def medical_record_upload_path(instance, filename):
    return f"medical_records/{instance.patient_id}/{filename}"


class Allergy(models.Model):
    class Severity(models.TextChoices):
        MILD = "MILD", "Légère"
        MODERATE = "MODERATE", "Modérée"
        SEVERE = "SEVERE", "Sévère"

    name = models.CharField("Nom", max_length=150, unique=True)
    severity = models.CharField("Sévérité", max_length=10, choices=Severity.choices, default=Severity.MILD)

    class Meta:
        verbose_name = "Allergie"
        verbose_name_plural = "Allergies"
        ordering = ["name"]

    def __str__(self):
        return self.name


class PatientProfile(models.Model):
    class BloodType(models.TextChoices):
        A_POS = "A+", "A+"
        A_NEG = "A-", "A-"
        B_POS = "B+", "B+"
        B_NEG = "B-", "B-"
        AB_POS = "AB+", "AB+"
        AB_NEG = "AB-", "AB-"
        O_POS = "O+", "O+"
        O_NEG = "O-", "O-"
        UNKNOWN = "UNKNOWN", "Inconnu"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="patient_profile",
    )
    blood_type = models.CharField(
        "Groupe sanguin", max_length=10, choices=BloodType.choices, default=BloodType.UNKNOWN
    )
    allergies = models.ManyToManyField(Allergy, blank=True, related_name="patients", verbose_name="Allergies")
    emergency_contact_name = models.CharField("Contact d'urgence", max_length=150, blank=True)
    emergency_contact_phone = models.CharField("Téléphone du contact d'urgence", max_length=32, blank=True)
    insurance_provider = models.CharField("Assurance", max_length=150, blank=True)
    insurance_number = models.CharField("Numéro d'assuré", max_length=64, blank=True)
    height_cm = models.DecimalField("Taille (cm)", max_digits=5, decimal_places=1, null=True, blank=True)
    weight_kg = models.DecimalField("Poids (kg)", max_digits=5, decimal_places=1, null=True, blank=True)

    class Meta:
        verbose_name = "Profil patient"
        verbose_name_plural = "Profils patients"

    def __str__(self):
        return str(self.user)


class MedicalRecordEntry(BaseModel):
    class EntryType(models.TextChoices):
        CONSULTATION_NOTE = "CONSULTATION_NOTE", "Note de consultation"
        PRESCRIPTION = "PRESCRIPTION", "Prescription"
        LAB_RESULT = "LAB_RESULT", "Résultat d'analyse"
        DIAGNOSIS = "DIAGNOSIS", "Diagnostic"
        VACCINATION = "VACCINATION", "Vaccination"
        DOCUMENT = "DOCUMENT", "Document"

    patient = models.ForeignKey(
        PatientProfile, on_delete=models.CASCADE, related_name="medical_records", verbose_name="Patient"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="authored_medical_records",
        verbose_name="Auteur",
    )
    appointment = models.ForeignKey(
        "appointments.Appointment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="medical_records",
    )
    entry_type = models.CharField("Type", max_length=24, choices=EntryType.choices, db_index=True)
    title = models.CharField("Titre", max_length=255)
    content = models.TextField("Contenu", blank=True)
    attachment = models.FileField(
        "Pièce jointe",
        upload_to=medical_record_upload_path,
        null=True,
        blank=True,
        validators=[validate_document_extension, validate_document_size],
    )
    is_confidential = models.BooleanField("Confidentiel", default=False)

    class Meta:
        verbose_name = "Entrée du dossier médical"
        verbose_name_plural = "Dossier médical"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["patient", "entry_type", "created_at"]),
            models.Index(fields=["patient", "created_at"]),
        ]

    def __str__(self):
        return f"{self.title} — {self.patient}"
