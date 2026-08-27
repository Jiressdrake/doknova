from django.conf import settings

from .base import PaymentProvider, ProviderConfirmResult, ProviderIntentResult, ProviderRefundResult


class StripePaymentProvider(PaymentProvider):
    """Implémentation Stripe. Activée en réglant PAYMENT_PROVIDER=stripe et
    en renseignant STRIPE_SECRET_KEY / STRIPE_WEBHOOK_SECRET."""

    def _client(self):
        if not settings.STRIPE_SECRET_KEY:
            raise RuntimeError("STRIPE_SECRET_KEY n'est pas configurée.")
        import stripe

        stripe.api_key = settings.STRIPE_SECRET_KEY
        return stripe

    def create_payment_intent(self, amount, currency, metadata: dict) -> ProviderIntentResult:
        stripe = self._client()
        try:
            intent = stripe.PaymentIntent.create(
                amount=int(amount * 100), currency=currency.lower(), metadata=metadata
            )
        except Exception as exc:  # pragma: no cover - dépend d'un service externe
            return ProviderIntentResult(success=False, error=str(exc))
        return ProviderIntentResult(success=True, provider_transaction_id=intent.id, raw_response=intent)

    def confirm_payment(self, provider_transaction_id: str) -> ProviderConfirmResult:
        stripe = self._client()
        try:
            intent = stripe.PaymentIntent.retrieve(provider_transaction_id)
        except Exception as exc:  # pragma: no cover
            return ProviderConfirmResult(success=False, error=str(exc))
        return ProviderConfirmResult(success=intent.status == "succeeded", raw_response=intent)

    def refund(self, payment) -> ProviderRefundResult:
        stripe = self._client()
        try:
            refund = stripe.Refund.create(payment_intent=payment.provider_transaction_id)
        except Exception as exc:  # pragma: no cover
            return ProviderRefundResult(success=False, error=str(exc))
        return ProviderRefundResult(success=True, raw_response=refund)
