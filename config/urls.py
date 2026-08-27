from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from apps.core.admin_site import doknova_admin_site
from apps.professionals.views import ProfessionalDetailView
from apps.clinics.views import ClinicDetailView

urlpatterns = [
    path("admin/", doknova_admin_site.urls),
    path("", include("apps.core.urls", namespace="core")),
    path("", include("apps.subscriptions.urls", namespace="subscriptions")),
    path("comptes/", include("apps.accounts.urls", namespace="accounts")),
    path("medecins/<slug:slug>/", ProfessionalDetailView.as_view(), name="professional_detail"),
    path("cliniques/<slug:slug>/", ClinicDetailView.as_view(), name="clinic_detail"),
    path("patient/", include("apps.patients.urls", namespace="patients")),
    path("professionnel/", include("apps.professionals.urls", namespace="professionals")),
    path("etablissement/", include("apps.clinics.urls", namespace="clinics")),
    path("rendez-vous/", include("apps.appointments.urls", namespace="appointments")),
    path("teleconsultation/", include("apps.teleconsultation.urls", namespace="teleconsultation")),
    path("messagerie/", include("apps.messaging.urls", namespace="messaging")),
    path("notifications/", include("apps.notifications.urls", namespace="notifications")),
    path("paiements/", include("apps.payments.urls", namespace="payments")),
    path("tableau-de-bord/", include("apps.dashboard.urls", namespace="dashboard")),
    path("api/v1/", include("apps.api.urls", namespace="api")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    try:
        import debug_toolbar

        urlpatterns += [path("__debug__/", include(debug_toolbar.urls))]
    except ImportError:
        pass
