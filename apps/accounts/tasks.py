from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_verification_email(user_id, token, full_name, email):
    verification_url = f"{settings.SITE_URL}/comptes/verification-email/{token}/"
    html_body = render_to_string(
        "emails/welcome.html",
        {"full_name": full_name, "verification_url": verification_url},
    )
    send_mail(
        subject="Confirmez votre adresse email — DokNova",
        message=strip_tags(html_body),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        html_message=html_body,
        fail_silently=False,
    )


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_password_reset_email(email, reset_url, full_name):
    html_body = render_to_string(
        "emails/password_reset.html",
        {"full_name": full_name, "reset_url": reset_url},
    )
    send_mail(
        subject="Réinitialisation de votre mot de passe — DokNova",
        message=strip_tags(html_body),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        html_message=html_body,
        fail_silently=False,
    )
