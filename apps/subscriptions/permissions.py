from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from apps.core.permissions import RoleRequiredMixin

from .constants import FEATURES
from .services import has_feature


class SubscriptionFeatureRequiredMixin(RoleRequiredMixin):
    """Mixin CBV : vérifie que le professionnel/clinique connecté a accès à
    la fonctionnalité ``required_feature`` selon son abonnement actuel.
    En complément de ``RoleRequiredMixin``, donc ``allowed_roles`` s'applique aussi."""

    required_feature: str = ""

    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        if not isinstance(response.status_code, int) or response.status_code >= 400:
            return response
        if not self.required_feature:
            return response
        return self._check_feature(request) or response

    def _check_feature(self, request):
        from apps.accounts.models import User

        professional = None
        clinic = None
        if request.user.role == User.Role.PROFESSIONAL:
            try:
                professional = request.user.professional_profile
            except Exception:
                pass
        elif request.user.role == User.Role.CLINIC_ADMIN:
            clinic = request.user.owned_clinics.first()

        if not has_feature(self.required_feature, professional=professional, clinic=clinic):
            feature_label = FEATURES.get(self.required_feature, self.required_feature)
            raise PermissionDenied(
                f"La fonctionnalité « {feature_label} » nécessite un abonnement supérieur. "
                "Rendez-vous sur votre espace Abonnement pour mettre à jour votre formule."
            )
        return None


def subscription_feature_required(feature_key):
    """Décorateur FBV : vérifie l'accès à une fonctionnalité d'abonnement."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped(request, *args, **kwargs):
            from apps.accounts.models import User

            professional = None
            clinic = None
            if request.user.role == User.Role.PROFESSIONAL:
                try:
                    professional = request.user.professional_profile
                except Exception:
                    pass
            elif request.user.role == User.Role.CLINIC_ADMIN:
                clinic = request.user.owned_clinics.first()

            if not has_feature(feature_key, professional=professional, clinic=clinic):
                feature_label = FEATURES.get(feature_key, feature_key)
                raise PermissionDenied(
                    f"La fonctionnalité « {feature_label} » nécessite un abonnement supérieur."
                )
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
