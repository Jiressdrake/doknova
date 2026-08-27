import logging
import uuid

from django.conf import settings

from .base import PaymentProvider, ProviderConfirmResult, ProviderIntentResult, ProviderRefundResult

logger = logging.getLogger("doknova")


class MTNMoMoPaymentProvider(PaymentProvider):
    """MTN Mobile Money — Cameroun / CEMAC.

    Activer en réglant PAYMENT_PROVIDER=mtn_momo et en renseignant
    MTN_MOMO_API_KEY / MTN_MOMO_SUBSCRIPTION_KEY.
    En mode stub, log le paiement sans appel réseau."""

    def _is_configured(self):
        return bool(getattr(settings, "MTN_MOMO_API_KEY", ""))

    def create_payment_intent(self, amount, currency, metadata: dict) -> ProviderIntentResult:
        if not self._is_configured():
            txn_id = f"momo_stub_{uuid.uuid4().hex[:16]}"
            logger.info("MTN MoMo [STUB] — %s %s — ref %s", amount, currency, txn_id)
            return ProviderIntentResult(success=True, provider_transaction_id=txn_id,
                                        raw_response={"amount": str(amount), "currency": currency, "stub": True})
        raise NotImplementedError("MTN MoMo réel non encore configuré. Renseignez MTN_MOMO_API_KEY.")

    def confirm_payment(self, provider_transaction_id: str) -> ProviderConfirmResult:
        if not self._is_configured():
            return ProviderConfirmResult(success=True, raw_response={"txn": provider_transaction_id, "stub": True})
        raise NotImplementedError

    def refund(self, payment) -> ProviderRefundResult:
        if not self._is_configured():
            return ProviderRefundResult(success=True, raw_response={"refunded": str(payment.id), "stub": True})
        raise NotImplementedError
