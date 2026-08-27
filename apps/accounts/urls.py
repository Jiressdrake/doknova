from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("connexion/", views.LoginView.as_view(), name="login"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="logout"),
    path("inscription/patient/", views.RegisterPatientView.as_view(), name="register_patient"),
    path("inscription/professionnel/", views.RegisterProfessionalView.as_view(), name="register_professional"),
    path("inscription/etablissement/", views.RegisterClinicView.as_view(), name="register_clinic"),
    path("verification-email/<uuid:token>/", views.verify_email, name="verify_email"),
    path("profil/", views.ProfileEditView.as_view(), name="profile_edit"),
    path("mot-de-passe/modifier/", views.PasswordChangeView.as_view(), name="password_change"),
    path("certification/", views.AccountVerificationView.as_view(), name="verification"),
    path("certification/renvoyer-email/", views.resend_verification_email, name="resend_verification"),
    path("langue/", views.set_language_preference, name="set_language"),
    path(
        "mot-de-passe/oublie/",
        auth_views.PasswordResetView.as_view(
            template_name="pages/accounts/password_reset.html",
            email_template_name="emails/password_reset_django.txt",
            html_email_template_name="emails/password_reset.html",
            subject_template_name="emails/password_reset_subject.txt",
            success_url="/comptes/mot-de-passe/envoye/",
        ),
        name="password_reset",
    ),
    path(
        "mot-de-passe/envoye/",
        auth_views.PasswordResetDoneView.as_view(template_name="pages/accounts/password_reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "mot-de-passe/reinitialiser/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="pages/accounts/password_reset_confirm.html",
            success_url="/comptes/mot-de-passe/termine/",
        ),
        name="password_reset_confirm",
    ),
    path(
        "mot-de-passe/termine/",
        auth_views.PasswordResetCompleteView.as_view(template_name="pages/accounts/password_reset_complete.html"),
        name="password_reset_complete",
    ),
]
