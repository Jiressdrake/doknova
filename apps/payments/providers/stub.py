import uuid

from .base import PaymentProvider, ProviderConfirmResult, ProviderIntentResult, ProviderRefundResult


class StubPaymentProvider(PaymentProvider):
    """Provider de développement : simule un paiement réussi immédiatement,
    sans appel réseau. Permet de tester tout le flux applicatif avant de
    brancher Stripe."""

    def create_payment_intent(self, amount, currency, metadata: dict) -> ProviderIntentResult:
        transaction_id = f"stub_{uuid.uuid4().hex[:16]}"
        return ProviderIntentResult(
            success=True,
            provider_transaction_id=transaction_id,
            raw_response={"amount": str(amount), "currency": currency, "metadata": metadata},
        )

    def confirm_payment(self, provider_transaction_id: str) -> ProviderConfirmResult:
        return ProviderConfirmResult(success=True, raw_response={"transaction_id": provider_transaction_id})

    def refund(self, payment) -> ProviderRefundResult:
        return ProviderRefundResult(success=True, raw_response={"refunded_payment_id": str(payment.id)})
