from django.contrib import messages
from django.contrib.staticfiles import finders
from django.db.models import Count, Prefetch, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import FormView, TemplateView

from .forms import ContactForm
from .tasks import send_contact_email


def service_worker(request):
    """Serves static/js/sw.js from the root path so its default scope covers
    the whole site instead of being limited to /static/."""
    path = finders.find("js/sw.js")
    if not path:
        raise Http404
    with open(path, "rb") as f:
        response = HttpResponse(f.read(), content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    return response


class HomeView(TemplateView):
    template_name = "pages/public/home.html"

    def get_context_data(self, **kwargs):
        from apps.professionals.models import (
            ProfessionalProfile,
            Specialty,
            SpecialtyCategory,
        )

        context = super().get_context_data(**kwargs)
        approved = ProfessionalProfile.ValidationStatus.APPROVED
        # `order_by` explicite : Django ecarte le Meta.ordering des que la
        # requete agrege, le catalogue sortirait sinon dans l'ordre de creation.
        specialties = Specialty.objects.annotate(
            professional_count=Count(
                "professionals",
                filter=Q(professionals__validation_status=approved),
                distinct=True,
            )
        ).order_by("sort_order", "name")

        # L'accueil affiche les categories de premier niveau (medecin generaliste
        # / medecin specialiste) ; le prefetch evite une requete par categorie
        # lors du rendu des panneaux deplies.
        context["categories"] = SpecialtyCategory.objects.prefetch_related(
            Prefetch("specialties", queryset=specialties)
        ).annotate(
            specialty_count=Count("specialties", distinct=True),
            professional_count=Count(
                "specialties__professionals",
                filter=Q(specialties__professionals__validation_status=approved),
                distinct=True,
            ),
        ).order_by("sort_order", "name")
        # Filet de securite : une specialite creee a la main sans categorie
        # reste accessible depuis l'accueil au lieu de disparaitre.
        context["uncategorized_specialties"] = specialties.filter(category__isnull=True)
        context["professional_total"] = ProfessionalProfile.objects.filter(
            validation_status=approved
        ).count()
        return context


class SpecialtyCategoryView(TemplateView):
    """Catalogue d'une categorie (ex. « Medecin specialiste »), ouvert depuis
    une carte de l'accueil. Le boost htmx de base.html remplace #page-content :
    la navigation est SPA, sans rechargement complet de la page."""

    template_name = "pages/public/specialty_category.html"

    def get_context_data(self, **kwargs):
        from apps.professionals.models import (
            ProfessionalProfile,
            Specialty,
            SpecialtyCategory,
        )

        context = super().get_context_data(**kwargs)
        approved = ProfessionalProfile.ValidationStatus.APPROVED
        category = get_object_or_404(SpecialtyCategory, slug=self.kwargs["slug"])
        # `order_by` explicite : Django ecarte le Meta.ordering des que la
        # requete agrege (cf. HomeView).
        specialties = (
            Specialty.objects.filter(category=category)
            .annotate(
                professional_count=Count(
                    "professionals",
                    filter=Q(professionals__validation_status=approved),
                    distinct=True,
                )
            )
            .order_by("sort_order", "name")
        )
        context["category"] = category
        context["specialties"] = specialties
        context["specialty_count"] = len(specialties)
        return context


class LegalPageView(TemplateView):
    template_name = "pages/public/legal.html"
    page_title = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.page_title
        return context


class AboutView(TemplateView):
    template_name = "pages/public/about.html"


class FAQView(TemplateView):
    template_name = "pages/public/faq.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["faq_items"] = [
            (
                "Comment prendre rendez-vous sur DokNova ?",
                "Recherchez un praticien par spécialité ou par ville, choisissez un créneau disponible "
                "et confirmez votre rendez-vous en quelques clics, 24h/24.",
            ),
            (
                "La téléconsultation est-elle disponible ?",
                "Oui, certains praticiens proposent la téléconsultation. Vous pouvez filtrer votre recherche "
                "pour n'afficher que les professionnels qui l'acceptent.",
            ),
            (
                "Comment annuler ou modifier un rendez-vous ?",
                "Depuis votre espace patient, ouvrez le rendez-vous concerné et utilisez le bouton d'annulation. "
                "Vous recevrez une confirmation immédiate.",
            ),
            (
                "Mes données médicales sont-elles sécurisées ?",
                "Oui, l'accès à votre dossier médical est strictement limité à vous-même et aux professionnels "
                "que vous consultez.",
            ),
            (
                "Comment devenir professionnel partenaire ?",
                "Créez un compte professionnel, renseignez votre numéro d'ordre et votre justificatif : "
                "votre dossier sera vérifié avant activation.",
            ),
        ]
        return context


class ContactView(FormView):
    template_name = "pages/public/contact.html"
    form_class = ContactForm
    success_url = reverse_lazy("core:contact")

    def form_valid(self, form):
        send_contact_email.delay(**form.cleaned_data)
        messages.success(self.request, "Votre message a été envoyé. Notre équipe vous répondra rapidement.")
        return super().form_valid(form)


class SearchView(TemplateView):
    template_name = "pages/public/search.html"

    def get_template_names(self):
        # `boosted` distingue une navigation SPA (qui attend la page entiere)
        # d'un vrai appel htmx depuis le formulaire (qui n'attend que la liste).
        if self.request.htmx and not self.request.htmx.boosted:
            return ["pages/public/_search_results.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from apps.professionals.services import search_professionals

        import datetime

        context["query"] = self.request.GET.get("q", "")
        context["specialty"] = self.request.GET.get("specialite", "")
        context["city"] = self.request.GET.get("ville", "")
        context["date"] = self.request.GET.get("date", "")
        search_date = None
        if context["date"]:
            try:
                search_date = datetime.date.fromisoformat(context["date"])
            except ValueError:
                context["date"] = ""
        context["teleconsultation"] = self.request.GET.get("teleconsultation") == "1"
        context["today_iso"] = timezone.localdate().isoformat()
        context["is_today"] = context["date"] == context["today_iso"]
        context["results"] = search_professionals(
            query=context["query"],
            specialty_slug=context["specialty"],
            city=context["city"],
            date=search_date,
            teleconsultation=context["teleconsultation"],
        )
        return context
