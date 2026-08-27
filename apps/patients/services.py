from .models import PatientProfile


def create_patient_profile(user, date_of_birth=None):
    if date_of_birth:
        user.date_of_birth = date_of_birth
        user.save(update_fields=["date_of_birth"])
    return PatientProfile.objects.create(user=user)
