from rest_framework import serializers

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.clinics.models import Clinic
from apps.notifications.models import Notification
from apps.professionals.models import ProfessionalProfile, Specialty


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "role", "phone_number", "is_email_verified"]
        read_only_fields = ["id", "email", "role", "is_email_verified"]


class SpecialtySerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(slug_field="slug", read_only=True)

    class Meta:
        model = Specialty
        fields = ["id", "name", "slug", "icon", "category"]


class ProfessionalProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.get_full_name", read_only=True)
    specialties = SpecialtySerializer(many=True, read_only=True)

    class Meta:
        model = ProfessionalProfile
        fields = [
            "user", "slug", "full_name", "specialties", "bio", "consultation_fee",
            "accepts_teleconsultation", "accepts_in_person", "validation_status",
        ]
        read_only_fields = fields


class ClinicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Clinic
        fields = ["id", "name", "slug", "city", "phone", "email", "is_active"]
        read_only_fields = fields


class AppointmentSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.user.get_full_name", read_only=True)
    professional_name = serializers.CharField(source="professional.user.get_full_name", read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id", "patient", "patient_name", "professional", "professional_name", "clinic",
            "start_at", "end_at", "location_type", "status", "reason_for_visit",
            "consultation_fee", "created_at",
        ]
        read_only_fields = ["id", "status", "consultation_fee", "created_at", "patient_name", "professional_name"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "notification_type", "title", "body", "is_read", "created_at"]
        read_only_fields = fields
