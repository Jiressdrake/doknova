from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("sw.js", views.service_worker, name="service_worker"),
    path("", views.HomeView.as_view(), name="home"),
    path("recherche/", views.SearchView.as_view(), name="search"),
    path(
        "specialites/<slug:slug>/",
        views.SpecialtyCategoryView.as_view(),
        name="specialty_category",
    ),
    path("a-propos/", views.AboutView.as_view(), name="about"),
    path("faq/", views.FAQView.as_view(), name="faq"),
    path("contact/", views.ContactView.as_view(), name="contact"),
    path(
        "mentions-legales/",
        views.LegalPageView.as_view(page_title="Mentions légales"),
        name="legal_notice",
    ),
    path(
        "confidentialite/",
        views.LegalPageView.as_view(page_title="Politique de confidentialité"),
        name="privacy_policy",
    ),
    path(
        "conditions-utilisation/",
        views.LegalPageView.as_view(page_title="Conditions d'utilisation"),
        name="terms_of_use",
    ),
]
