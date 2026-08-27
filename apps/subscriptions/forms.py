from django import forms

from .constants import FEATURES
from .models import SubscriptionPayment, SubscriptionPlan


class SubscriptionChooseForm(forms.Form):
    plan = forms.ModelChoiceField(
        queryset=None,
        label="Offre choisie",
        empty_label=None,
    )
    billing_period = forms.ChoiceField(
        label="Période de facturation",
        choices=[("monthly", "Mensuel"), ("annual", "Annuel (-20%)")],
        initial="monthly",
    )

    def __init__(self, *args, target=None, **kwargs):
        from .models import SubscriptionPlan

        super().__init__(*args, **kwargs)
        if target:
            self.fields["plan"].queryset = SubscriptionPlan.objects.filter(target=target, is_active=True).order_by("sort_order")


class SubscriptionCheckoutForm(forms.Form):
    payment_method = forms.ChoiceField(
        label="Moyen de paiement",
        choices=[
            (SubscriptionPayment.Method.MOBILE_MONEY, "Mobile Money (Orange / MTN)"),
            (SubscriptionPayment.Method.CARD, "Carte bancaire"),
            (SubscriptionPayment.Method.PAYPAL, "PayPal"),
        ],
    )
    provider = forms.ChoiceField(
        label="Opérateur",
        choices=[
            ("stub", "Test (simulation)"),
            ("orange_money", "Orange Money"),
            ("mtn_momo", "MTN Mobile Money"),
            ("paypal", "PayPal"),
            ("stripe", "Carte bancaire (Stripe)"),
        ],
    )
    plan_slug = forms.CharField(widget=forms.HiddenInput)
    billing_period = forms.CharField(widget=forms.HiddenInput, initial="monthly")


class SubscriptionPlanForm(forms.ModelForm):
    """Édition d'une offre par un administrateur plateforme : tarifs et
    fonctionnalités incluses. Le slug et la cible (pro/établissement) ne sont
    volontairement pas modifiables ici pour ne pas casser les liens/logique
    existants (essai gratuit, FAQ tarifs) qui référencent ces valeurs."""

    features = forms.MultipleChoiceField(
        label="Fonctionnalités incluses",
        choices=list(FEATURES.items()),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = SubscriptionPlan
        fields = [
            "name",
            "description",
            "monthly_price",
            "annual_price",
            "currency",
            "is_active",
            "sort_order",
            "features",
        ]
        help_texts = {
            "annual_price": "Laisser vide pour un calcul automatique (-20% sur le mensuel × 12).",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["features"].initial = self.instance.features

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.features = self.cleaned_data["features"]
        if commit:
            instance.save()
        return instance


class SubscriptionPlanCreateForm(SubscriptionPlanForm):
    """Création d'une nouvelle offre : contrairement à l'édition, le slug et
    la cible (pro/établissement) sont ici obligatoires et fixés une fois pour
    toutes à la création."""

    class Meta(SubscriptionPlanForm.Meta):
        fields = ["slug", "target"] + SubscriptionPlanForm.Meta.fields
        help_texts = {
            **SubscriptionPlanForm.Meta.help_texts,
            "slug": "Identifiant unique utilisé dans les URLs (ex. « starter-pro »), non modifiable après création.",
        }
