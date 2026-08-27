from django.conf import settings
from django.db import models
from django.utils.text import slugify

from apps.core.choices import WEEKDAY_CHOICES
from apps.core.models import AddressMixin, TimeStampedModel


class Clinic(AddressMixin, TimeStampedModel):
    name = models.CharField("Nom", max_length=255)
    slug = models.SlugField("Slug", max_length=280, unique=True, blank=True)
    description = models.TextField("Description", blank=True)
    phone = models.CharField("Téléphone", max_length=32, blank=True)
    email = models.EmailField("Email", blank=True)
    website = models.URLField("Site web", blank=True)
    logo = models.ImageField("Logo", upload_to="clinics/logos/", null=True, blank=True)
    cover_image = models.ImageField("Image de couverture", upload_to="clinics/covers/", null=True, blank=True)
    is_active = models.BooleanField("Actif", default=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_clinics", verbose_name="Propriétaire"
    )

    class Meta:
        verbose_name = "Établissement"
        verbose_name_plural = "Établissements"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "etablissement"
            slug = base_slug
            counter = 1
            while Clinic.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                counter += 1
                slug = f"{base_slug}-{counter}"
            self.slug = slug
        super().save(*args, **kwargs)


class ClinicMember(TimeStampedModel):
    class InternalRole(models.TextChoices):
        ADMIN = "ADMIN", "Administrateur"
        STAFF = "STAFF", "Personnel"
        PRACTITIONER = "PRACTITIONER", "Praticien"

    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="clinic_memberships")
    internal_role = models.CharField("Rôle interne", max_length=20, choices=InternalRole.choices)
    is_active = models.BooleanField("Actif", default=True)

    class Meta:
        verbose_name = "Membre de l'établissement"
        verbose_name_plural = "Membres de l'établissement"
        constraints = [models.UniqueConstraint(fields=["clinic", "user"], name="unique_clinic_member")]

    def __str__(self):
        return f"{self.user} — {self.clinic}"


class ClinicService(models.Model):
    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name="services")
    name = models.CharField("Nom", max_length=200)
    description = models.TextField("Description", blank=True)
    specialty = models.ForeignKey(
        "professionals.Specialty", on_delete=models.SET_NULL, null=True, blank=True, related_name="clinic_services"
    )
    is_active = models.BooleanField("Actif", default=True)

    class Meta:
        verbose_name = "Service de l'établissement"
        verbose_name_plural = "Services de l'établissement"

    def __str__(self):
        return f"{self.name} — {self.clinic}"


class ClinicSchedule(models.Model):
    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name="schedules")
    weekday = models.SmallIntegerField("Jour de la semaine", choices=WEEKDAY_CHOICES)
    opens_at = models.TimeField("Ouverture", null=True, blank=True)
    closes_at = models.TimeField("Fermeture", null=True, blank=True)
    is_closed = models.BooleanField("Fermé", default=False)

    class Meta:
        verbose_name = "Horaire d'établissement"
        verbose_name_plural = "Horaires d'établissement"
        ordering = ["weekday"]
        constraints = [models.UniqueConstraint(fields=["clinic", "weekday"], name="unique_clinic_schedule_weekday")]

    def __str__(self):
        return f"{self.clinic} — {self.get_weekday_display()}"
