import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone
from phonenumber_field.modelfields import PhoneNumberField

from apps.core.models import TimeStampedModel

from .managers import UserManager


def avatar_upload_path(instance, filename):
    return f"avatars/{instance.id}/{filename}"


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = "PATIENT", "Patient"
        PROFESSIONAL = "PROFESSIONAL", "Professionnel de santé"
        CLINIC_ADMIN = "CLINIC_ADMIN", "Établissement"
        PLATFORM_ADMIN = "PLATFORM_ADMIN", "Administrateur plateforme"

    class Language(models.TextChoices):
        FR = "fr", "Français"
        EN = "en", "English"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField("Adresse email", unique=True, db_index=True)
    role = models.CharField("Rôle", max_length=20, choices=Role.choices, db_index=True)
    phone_number = PhoneNumberField("Téléphone", blank=True)
    is_phone_verified = models.BooleanField("Téléphone vérifié", default=False)
    is_email_verified = models.BooleanField("Email vérifié", default=False)
    date_of_birth = models.DateField("Date de naissance", null=True, blank=True)
    avatar = models.ImageField("Photo de profil", upload_to=avatar_upload_path, null=True, blank=True)
    preferred_language = models.CharField(
        "Langue préférée", max_length=5, choices=Language.choices, default=Language.FR
    )
    last_login_ip = models.GenericIPAddressField("Dernière IP de connexion", null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"
        indexes = [models.Index(fields=["role", "is_active"])]

    def __str__(self):
        full_name = self.get_full_name()
        return f"{full_name} ({self.email})" if full_name else self.email

    @property
    def is_patient(self):
        return self.role == self.Role.PATIENT

    @property
    def is_professional(self):
        return self.role == self.Role.PROFESSIONAL

    @property
    def is_clinic_admin(self):
        return self.role == self.Role.CLINIC_ADMIN

    @property
    def is_platform_admin(self):
        return self.role == self.Role.PLATFORM_ADMIN


class EmailVerificationToken(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="email_verification_tokens")
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Jeton de vérification email"
        verbose_name_plural = "Jetons de vérification email"

    def is_valid(self):
        return not self.is_used and self.expires_at > timezone.now()


class PhoneOTP(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="phone_otps")
    code = models.CharField(max_length=6)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Code de vérification SMS"
        verbose_name_plural = "Codes de vérification SMS"

    def is_valid(self):
        return not self.is_used and self.expires_at > timezone.now()


class LoginAttempt(models.Model):
    email = models.CharField(max_length=254, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    success = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Tentative de connexion"
        verbose_name_plural = "Tentatives de connexion"
        indexes = [models.Index(fields=["email", "created_at"])]
