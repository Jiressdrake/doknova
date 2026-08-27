from django.conf import settings

from .providers.base import PaymentProvider
from .providers.stub import StubPaymentProvider


def get_payment_provider(override=None) -> PaymentProvider:
    """Retourne le provider de paiement actif.

    ``override`` permet de forcer un provider spécifique (ex : 'orange_money'
    pour un paiement d'abonnement via Mobile Money) sans modifier le setting
    global, utile quand plusieurs providers coexistent (consultation = Stripe,
    abonnement = Orange Money).
    """
    provider_key = (override or settings.PAYMENT_PROVIDER).lower()
    if provider_key == "stripe":
        from .providers.stripe_provider import StripePaymentProvider
        return StripePaymentProvider()
    if provider_key == "orange_money":
        from .providers.orange_money import OrangeMoneyPaymentProvider
        return OrangeMoneyPaymentProvider()
    if provider_key == "mtn_momo":
        from .providers.mtn_momo import MTNMoMoPaymentProvider
        return MTNMoMoPaymentProvider()
    if provider_key == "paypal":
        from .providers.paypal import PayPalPaymentProvider
        return PayPalPaymentProvider()
    return StubPaymentProvider()
