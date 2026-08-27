class HtmxTemplateMixin:
    """Retourne ``partial_template_name`` si la requête provient de HTMX
    (django-htmx), sinon le ``template_name`` complet avec layout."""

    partial_template_name = None

    def get_template_names(self):
        if getattr(self.request, "htmx", False) and self.partial_template_name:
            return [self.partial_template_name]
        return super().get_template_names()
