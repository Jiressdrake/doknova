from .middleware import get_current_request


def get_client_ip(request):
    if request is None:
        return None
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_action(action, actor=None, target=None, metadata=None, request=None):
    """Point d'entrée unique pour journaliser une action sensible.

    Appelé depuis les services/vues métier, jamais depuis les modèles
    (évite les imports circulaires entre apps).
    """
    from .models import AuditLog

    request = request or get_current_request()
    if actor is None and request is not None and getattr(request, "user", None) and request.user.is_authenticated:
        actor = request.user

    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target=target,
        metadata=metadata or {},
        ip_address=get_client_ip(request),
    )
