class SlotUnavailableError(Exception):
    """Le créneau visé vient d'être réservé ou n'est plus disponible."""


class InvalidStatusTransitionError(Exception):
    """La transition de statut demandée n'est pas autorisée."""
