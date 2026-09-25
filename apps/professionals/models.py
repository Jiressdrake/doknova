from django.conf import settings
from django.db import models
from django.utils.text import slugify
from phonenumber_field.modelfields import PhoneNumberField

from apps.core.choices import WEEKDAY_CHOICES
from apps.core.utils import normalize_text
from apps.core.validators import validate_document_extension, validate_document_size


class SpecialtyCategory(models.Model):
    """Regroupement de premier niveau affiche sur l'accueil (medecin generaliste
    vs medecin specialiste). Une categorie qui ne contient qu'une seule
    specialite renvoie directement vers la recherche, sans etape de choix."""

    name = models.CharField("Nom", max_length=120, unique=True)
    slug = models.SlugField("Slug", max_length=140, unique=True, blank=True)
    icon = models.CharField(
        "Icône",
        max_length=64,
        blank=True,
        help_text="Nom d'icône géré par templates/components/icon.html (ex. : stethoscope).",
    )
    description = models.TextField("Description", blank=True)
    sort_order = models.PositiveSmallIntegerField(
        "Ordre d'affichage",
        default=100,
        help_text="Ordre des cartes sur la page d'accueil (le plus petit en premier).",
    )

    class Meta:
        verbose_name = "Catégorie de spécialité"
        verbose_name_plural = "Catégories de spécialité"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    @property
    def single_specialty(self):
        """La seule specialite de la categorie, ou None s'il y en a plusieurs.
        Permet a une categorie mono-specialite (medecin generaliste) de pointer
        directement vers la recherche, sans etape de choix intermediaire.
        S'appuie sur le prefetch de la vue : aucune requete supplementaire."""
        specialties = list(self.specialties.all())
        return specialties[0] if len(specialties) == 1 else None

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Specialty(models.Model):
    name = models.CharField("Nom", max_length=150, unique=True)
    category = models.ForeignKey(
        SpecialtyCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="specialties",
        verbose_name="Catégorie",
    )
    slug = models.SlugField("Slug", max_length=170, unique=True, blank=True)
    icon = models.CharField(
        "Icône",
        max_length=64,
        blank=True,
        help_text="Nom d'icône géré par templates/components/icon.html (ex. : heart-pulse).",
    )
    description = models.TextField("Description", blank=True)
    sort_order = models.PositiveSmallIntegerField(
        "Ordre d'affichage",
        default=100,
        help_text="Ordre des cartes sur la page d'accueil (le plus petit en premier).",
    )

    class Meta:
        verbose_name = "Spécialité"
        verbose_name_plural = "Spécialités"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class ProfessionalProfile(models.Model):
    class ValidationStatus(models.TextChoices):
        PENDING = "PENDING", "En attente de validation"
        APPROVED = "APPROVED", "Validé"
        REJECTED = "REJECTED", "Rejeté"
        SUSPENDED = "SUSPENDED", "Suspendu"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="professional_profile",
    )
    slug = models.SlugField("Slug", max_length=180, unique=True, blank=True)
    specialties = models.ManyToManyField(Specialty, related_name="professionals", verbose_name="Spécialités")
    license_number = models.CharField("Numéro d'ordre", max_length=64, unique=True)
    license_document = models.FileField(
        "Justificatif d'inscription",
        upload_to="professional_licenses/",
        validators=[validate_document_extension, validate_document_size],
    )
    bio = models.TextField("Biographie", blank=True)
    phone_number_2 = PhoneNumberField("Deuxième téléphone", blank=True)
    city = models.CharField("Ville", max_length=100, blank=True, db_index=True)
    city_normalized = models.CharField(max_length=100, blank=True, editable=False, db_index=True)
    quartier = models.CharField("Quartier", max_length=100, blank=True)
    years_of_experience = models.PositiveSmallIntegerField("Années d'expérience", null=True, blank=True)
    consultation_fee = models.DecimalField("Tarif de consultation", max_digits=10, decimal_places=2)
    accepts_teleconsultation = models.BooleanField("Accepte la téléconsultation", default=True)
    accepts_in_person = models.BooleanField("Accepte le présentiel", default=True)
    validation_status = models.CharField(
        "Statut de validation",
        max_length=12,
        choices=ValidationStatus.choices,
        default=ValidationStatus.PENDING,
        db_index=True,
    )
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="validated_professionals",
    )
    validated_at = models.DateTimeField("Validé le", null=True, blank=True)
    rejection_reason = models.TextField("Motif de rejet", blank=True)
    clinic = models.ForeignKey(
        "clinics.Clinic",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="professionals",
        verbose_name="Établissement",
    )

    class Meta:
        verbose_name = "Profil professionnel"
        verbose_name_plural = "Profils professionnels"
        indexes = [
            models.Index(fields=["validation_status"]),
            models.Index(fields=["accepts_teleconsultation", "validation_status"]),
        ]

    def __str__(self):
        return str(self.user)

    @property
    def is_approved(self):
        return self.validation_status == self.ValidationStatus.APPROVED

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(f"{self.user.first_name}-{self.user.last_name}") or "praticien"
            slug = base_slug
            counter = 1
            while ProfessionalProfile.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                counter += 1
                slug = f"{base_slug}-{counter}"
            self.slug = slug
        self.city_normalized = normalize_text(self.city)
        super().save(*args, **kwargs)


class Availability(models.Model):
    class LocationType(models.TextChoices):
        IN_PERSON = "IN_PERSON", "Présentiel"
        TELECONSULTATION = "TELECONSULTATION", "Téléconsultation"

    professional = models.ForeignKey(
        ProfessionalProfile, on_delete=models.CASCADE, related_name="availabilities"
    )
    weekday = models.SmallIntegerField("Jour de la semaine", choices=WEEKDAY_CHOICES)
    start_time = models.TimeField("Heure de début")
    end_time = models.TimeField("Heure de fin")
    slot_duration_minutes = models.PositiveSmallIntegerField("Durée du créneau (min)", default=30)
    location_type = models.CharField("Type", max_length=20, choices=LocationType.choices)
    clinic = models.ForeignKey(
        "clinics.Clinic", on_delete=models.SET_NULL, null=True, blank=True, related_name="availabilities"
    )
    is_active = models.BooleanField("Actif", default=True)
    valid_from = models.DateField("Valide à partir du", null=True, blank=True)
    valid_until = models.DateField("Valide jusqu'au", null=True, blank=True)

    class Meta:
        verbose_name = "Disponibilité"
        verbose_name_plural = "Disponibilités"
        ordering = ["weekday", "start_time"]
        indexes = [models.Index(fields=["professional", "weekday", "is_active"])]
        constraints = [
            models.CheckConstraint(
                check=models.Q(end_time__gt=models.F("start_time")),
                name="availability_end_after_start",
            )
        ]

    def __str__(self):
        return f"{self.professional} — {self.get_weekday_display()} {self.start_time}-{self.end_time}"


class AvailabilityException(models.Model):
    professional = models.ForeignKey(
        ProfessionalProfile, on_delete=models.CASCADE, related_name="availability_exceptions"
    )
    date = models.DateField("Date")
    is_unavailable = models.BooleanField("Journée indisponible", default=True)
    start_time = models.TimeField("Heure de début", null=True, blank=True)
    end_time = models.TimeField("Heure de fin", null=True, blank=True)
    reason = models.CharField("Motif", max_length=255, blank=True)

    class Meta:
        verbose_name = "Exception de disponibilité"
        verbose_name_plural = "Exceptions de disponibilité"
        ordering = ["date"]
        indexes = [models.Index(fields=["professional", "date"])]

    def __str__(self):
        return f"{self.professional} — {self.date}"
