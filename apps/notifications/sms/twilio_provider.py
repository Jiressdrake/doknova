from django.conf import settings

from .base import SMSProvider, SMSResult


class TwilioSMSProvider(SMSProvider):
    """Implémentation Twilio. Activée en réglant SMS_PROVIDER=twilio et en
    renseignant TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN / TWILIO_FROM_NUMBER."""

    def send(self, to: str, message: str) -> SMSResult:
        if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN:
            return SMSResult(success=False, error="Clés Twilio non configurées.")

        from twilio.rest import Client

        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        try:
            sms = client.messages.create(to=to, from_=settings.TWILIO_FROM_NUMBER, body=message)
        except Exception as exc:  # pragma: no cover - dépend d'un service externe
            return SMSResult(success=False, error=str(exc))

        return SMSResult(success=True, provider_message_id=sms.sid, raw_response={"status": sms.status})
