import datetime

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.clinics.models import Clinic
from apps.patients.models import PatientProfile
from apps.professionals.models import Availability, ProfessionalProfile, Specialty


@pytest.fixture
def patient_user(db):
    user = User.objects.create_user(
        email="patient@test.local", password="testpass123", role=User.Role.PATIENT,
        first_name="Aïcha", last_name="Tchoumi",
    )
    PatientProfile.objects.create(user=user)
    return user


@pytest.fixture
def another_patient_user(db):
    user = User.objects.create_user(
        email="patient2@test.local", password="testpass123", role=User.Role.PATIENT,
        first_name="Paul", last_name="Biya Junior",
    )
    PatientProfile.objects.create(user=user)
    return user


@pytest.fixture
def professional_user(db):
    user = User.objects.create_user(
        email="pro@test.local", password="testpass123", role=User.Role.PROFESSIONAL,
        first_name="Marie", last_name="Ngo",
    )
    profile = ProfessionalProfile.objects.create(
        user=user,
        license_number="ORD-TEST-001",
        license_document="licenses/test.pdf",
        consultation_fee=10000,
        validation_status=ProfessionalProfile.ValidationStatus.APPROVED,
        accepts_in_person=True,
        accepts_teleconsultation=True,
    )
    specialty = Specialty.objects.create(name="Médecine générale")
    profile.specialties.add(specialty)
    Availability.objects.create(
        professional=profile,
        weekday=(timezone.localdate() + datetime.timedelta(days=1)).weekday(),
        start_time=datetime.time(8, 0),
        end_time=datetime.time(17, 0),
        slot_duration_minutes=30,
        location_type=Availability.LocationType.IN_PERSON,
    )

    # Abonnement essai automatique (miroir du comportement de production à l'inscription).
    # On crée le plan si nécessaire pour les tests qui n'utilisent pas seed_subscription_plans.
    from apps.subscriptions.models import SubscriptionPlan
    from apps.subscriptions.services import create_trial_subscription

    SubscriptionPlan.objects.get_or_create(
        slug="professional-pro",
        defaults={
            "target": "PROFESSIONAL",
            "name": "Professional",
            "description": "Test",
            "monthly_price": 15000,
            "features": ["agenda", "appointments", "email_notifications", "availability_management",
                         "sms_reminders", "teleconsultation", "advanced_stats", "advanced_calendar"],
            "is_active": True,
            "sort_order": 2,
        },
    )
    create_trial_subscription(professional=profile)
    return user


@pytest.fixture
def clinic_admin_user(db):
    user = User.objects.create_user(
        email="clinic@test.local", password="testpass123", role=User.Role.CLINIC_ADMIN,
        first_name="Sophie", last_name="Atangana",
    )
    Clinic.objects.create(owner=user, name="Clinique Test", city="Douala", street="Rue Test")
    return user


@pytest.fixture
def platform_admin_user(db):
    return User.objects.create_superuser(email="admin@test.local", password="testpass123")


@pytest.fixture
def patient_client(client, patient_user):
    client.force_login(patient_user)
    return client


@pytest.fixture
def professional_client(client, professional_user):
    client.force_login(professional_user)
    return client
