import logging

from .base import SMSProvider, SMSResult

logger = logging.getLogger("doknova")


class StubSMSProvider(SMSProvider):
    """Provider de développement : journalise le SMS au lieu de l'envoyer
    réellement. Permet de tester tout le flux applicatif sans clé Twilio."""

    def send(self, to: str, message: str) -> SMSResult:
        logger.info("SMS [STUB] vers %s : %s", to, message)
        return SMSResult(success=True, provider_message_id="stub-message", raw_response={"to": to, "body": message})
