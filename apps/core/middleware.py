import threading

from django.core.cache import cache

_thread_locals = threading.local()

ONLINE_PRESENCE_TTL_SECONDS = 300
ONLINE_PRESENCE_CACHE_PREFIX = "presence:user:"


def get_current_request():
    return getattr(_thread_locals, "request", None)


class AuditContextMiddleware:
    """Rend la requête courante disponible à apps.core.audit.log_action sans
    avoir à la faire transiter explicitement dans chaque service métier."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _thread_locals.request = request
        try:
            response = self.get_response(request)
        finally:
            _thread_locals.request = None
        return response


class OnlinePresenceMiddleware:
    """Marque l'utilisateur authentifié courant comme « en ligne » (clé cache à
    expiration glissante), pour permettre au tableau de bord admin de compter les
    visiteurs actuellement connectés sans infrastructure supplémentaire."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            cache.set(f"{ONLINE_PRESENCE_CACHE_PREFIX}{user.id}", 1, ONLINE_PRESENCE_TTL_SECONDS)
        return self.get_response(request)
