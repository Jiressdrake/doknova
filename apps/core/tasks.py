from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_contact_email(full_name, email, subject, message):
    body = f"Message de {full_name} <{email}>\n\n{message}"
    send_mail(
        subject=f"[Contact DokNova] {subject}",
        message=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[settings.DEFAULT_FROM_EMAIL],
        fail_silently=False,
    )
