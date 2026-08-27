from .models import Clinic, ClinicMember


def create_clinic(owner, name, phone, city, street):
    clinic = Clinic.objects.create(owner=owner, name=name, phone=phone, city=city, street=street)
    ClinicMember.objects.create(clinic=clinic, user=owner, internal_role=ClinicMember.InternalRole.ADMIN)
    return clinic
