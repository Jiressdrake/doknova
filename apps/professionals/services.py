from django.db.models import Q
from django.utils import timezone

from apps.core.audit import log_action
from apps.core.models import AuditLog
from apps.core.utils import normalize_text

from .models import ProfessionalProfile, Specialty


def create_professional_profile(
    user,
    license_number,
    license_document,
    specialty_names,
    consultation_fee,
    phone_number_2="",
    city="",
    quartier="",
):
    profile = ProfessionalProfile.objects.create(
        user=user,
        license_number=license_number,
        license_document=license_document,
        consultation_fee=consultation_fee,
        phone_number_2=phone_number_2,
        city=city,
        quartier=quartier,
    )
    specialties = []
    for name in specialty_names:
        specialty, _ = Specialty.objects.get_or_create(name=name.strip())
        specialties.append(specialty)
    if specialties:
        profile.specialties.set(specialties)
    return profile


def search_professionals(query="", specialty_slug="", city="", date=None, teleconsultation=False):
    queryset = (
        ProfessionalProfile.objects.filter(validation_status=ProfessionalProfile.ValidationStatus.APPROVED)
        .select_related("user", "clinic")
        .prefetch_related("specialties")
    )
    if query:
        queryset = queryset.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(specialties__name__icontains=query)
        ).distinct()
    if specialty_slug:
        queryset = queryset.filter(specialties__slug=specialty_slug).distinct()
    if city:
        queryset = queryset.filter(
            Q(city_normalized__icontains=normalize_text(city)) | Q(clinic__city__icontains=city)
        )
    if teleconsultation:
        queryset = queryset.filter(accepts_teleconsultation=True)
    if date:
        from apps.appointments.services import get_available_slots

        available_ids = [
            professional.pk for professional in queryset if get_available_slots(professional, date, date)
        ]
        queryset = queryset.filter(pk__in=available_ids)
    return queryset


def approve_professional(profile, validated_by):
    profile.validation_status = ProfessionalProfile.ValidationStatus.APPROVED
    profile.validated_by = validated_by
    profile.validated_at = timezone.now()
    profile.rejection_reason = ""
    profile.save(update_fields=["validation_status", "validated_by", "validated_at", "rejection_reason"])
    log_action(AuditLog.Action.VALIDATE_PROFESSIONAL, actor=validated_by, target=profile)

    from apps.notifications.services import create_notification

    create_notification(
        recipient=profile.user,
        notification_type="PROFESSIONAL_VALIDATED",
        title="Votre compte professionnel a été validé",
        body="Votre numéro d'ordre a été vérifié. Vous pouvez désormais recevoir des rendez-vous sur DokNova.",
        target=profile,
    )
    return profile


def reject_professional(profile, validated_by, reason):
    profile.validation_status = ProfessionalProfile.ValidationStatus.REJECTED
    profile.validated_by = validated_by
    profile.validated_at = timezone.now()
    profile.rejection_reason = reason
    profile.save(update_fields=["validation_status", "validated_by", "validated_at", "rejection_reason"])
    log_action(AuditLog.Action.REJECT_PROFESSIONAL, actor=validated_by, target=profile, metadata={"reason": reason})

    from apps.notifications.services import create_notification

    create_notification(
        recipient=profile.user,
        notification_type="SYSTEM",
        title="Votre demande d'inscription a été rejetée",
        body=reason,
        target=profile,
    )
    return profile
