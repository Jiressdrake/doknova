from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


class RoleRequiredMixin(LoginRequiredMixin):
    """Mixin CBV : restreint l'accès aux utilisateurs dont le rôle figure
    dans ``allowed_roles``. Laisser ``allowed_roles`` vide n'autorise que
    la connexion (comportement de LoginRequiredMixin)."""

    allowed_roles: tuple[str, ...] = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if self.allowed_roles and request.user.role not in self.allowed_roles:
            raise PermissionDenied("Vous n'avez pas accès à cet espace.")
        return super().dispatch(request, *args, **kwargs)


def role_required(*roles):
    """Décorateur FBV équivalent à RoleRequiredMixin."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped(request, *args, **kwargs):
            if roles and request.user.role not in roles:
                raise PermissionDenied("Vous n'avez pas accès à cette page.")
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
