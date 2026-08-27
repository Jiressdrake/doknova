from django.conf import settings

from .base import SMSProvider
from .stub import StubSMSProvider


def get_sms_provider() -> SMSProvider:
    if settings.SMS_PROVIDER == "twilio":
        from .twilio_provider import TwilioSMSProvider

        return TwilioSMSProvider()
    return StubSMSProvider()
