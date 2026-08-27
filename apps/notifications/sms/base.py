from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SMSResult:
    success: bool
    provider_message_id: str = ""
    raw_response: dict | None = None
    error: str = ""


class SMSProvider(ABC):
    @abstractmethod
    def send(self, to: str, message: str) -> SMSResult:
        """Envoie un SMS et retourne le résultat normalisé."""
