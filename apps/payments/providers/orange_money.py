import logging

from django.conf import settings

from .base import PaymentProvider, ProviderConfirmResult, ProviderIntentResult, ProviderRefundResult

logger = logging.getLogger("doknova")


class OrangeMoneyPaymentProvider(PaymentProvider):
    """Orange Money Cameroun / CEMAC.

    Activer en réglant PAYMENT_PROVIDER=orange_money et en renseignant
    ORANGE_MONEY_API_KEY / ORANGE_MONEY_MERCHANT_ID.
    En mode stub, log le paiement sans appel réseau."""

    def _is_configured(self):
        return bool(getattr(settings, "ORANGE_MONEY_API_KEY", ""))

    def create_payment_intent(self, amount, currency, metadata: dict) -> ProviderIntentResult:
        if not self._is_configured():
            import uuid
            txn_id = f"om_stub_{uuid.uuid4().hex[:16]}"
            logger.info("Orange Money [STUB] — %s %s — ref %s", amount, currency, txn_id)
            return ProviderIntentResult(success=True, provider_transaction_id=txn_id,
                                        raw_response={"amount": str(amount), "currency": currency, "stub": True})
        # TODO: intégrer l'API Orange Money Partner (OMAPI) quand les credentials sont disponibles.
        raise NotImplementedError("Orange Money réel non encore configuré. Renseignez ORANGE_MONEY_API_KEY.")

    def confirm_payment(self, provider_transaction_id: str) -> ProviderConfirmResult:
        if not self._is_configured():
            return ProviderConfirmResult(success=True, raw_response={"txn": provider_transaction_id, "stub": True})
        raise NotImplementedError

    def refund(self, payment) -> ProviderRefundResult:
        if not self._is_configured():
            return ProviderRefundResult(success=True, raw_response={"refunded": str(payment.id), "stub": True})
        raise NotImplementedError
