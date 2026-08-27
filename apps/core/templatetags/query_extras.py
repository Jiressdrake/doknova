from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def query_replace(context, **kwargs):
    """Renvoie la querystring courante avec les paramètres fournis remplacés.

    Permet de paginer sans perdre les filtres actifs (onglet, type, recherche).
    Usage : <a href="?{% query_replace page=2 %}">
    Une valeur vide ou None retire le paramètre.
    """
    request = context.get("request")
    if request is None:
        return ""
    params = request.GET.copy()
    for key, value in kwargs.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = value
    return params.urlencode()
