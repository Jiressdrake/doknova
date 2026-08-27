from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ProviderIntentResult:
    success: bool
    provider_transaction_id: str = ""
    raw_response: dict = field(default_factory=dict)
    error: str = ""


@dataclass
class ProviderConfirmResult:
    success: bool
    raw_response: dict = field(default_factory=dict)
    error: str = ""


@dataclass
class ProviderRefundResult:
    success: bool
    raw_response: dict = field(default_factory=dict)
    error: str = ""


class PaymentProvider(ABC):
    @abstractmethod
    def create_payment_intent(self, amount, currency, metadata: dict) -> ProviderIntentResult:
        """Initie un paiement chez le fournisseur et retourne l'identifiant de transaction."""

    @abstractmethod
    def confirm_payment(self, provider_transaction_id: str) -> ProviderConfirmResult:
        """Vérifie/confirme l'état d'un paiement déjà initié."""

    @abstractmethod
    def refund(self, payment) -> ProviderRefundResult:
        """Rembourse un paiement réussi."""
