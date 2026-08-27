class SubscriptionFeatureRequiredError(Exception):
    """Une fonctionnalité de l'abonnement est requise pour cette action."""

    def __init__(self, feature_key, message=None):
        self.feature_key = feature_key
        super().__init__(message or f"Fonctionnalité « {feature_key} » requise — abonnement insuffisant.")


class SubscriptionNotFoundError(Exception):
    """Aucun abonnement actif trouvé pour ce professionnel ou établissement."""
