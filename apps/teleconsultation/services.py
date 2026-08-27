from .models import TeleconsultationSession


def create_teleconsultation_session(appointment):
    session, _ = TeleconsultationSession.objects.get_or_create(appointment=appointment)
    return session
