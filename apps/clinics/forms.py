from django import forms

from .models import ClinicService


class InviteMemberForm(forms.Form):
    email = forms.EmailField(label="Email du membre à inviter")
    internal_role = forms.ChoiceField(label="Rôle dans l'établissement", choices=[])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from .models import ClinicMember

        self.fields["internal_role"].choices = ClinicMember.InternalRole.choices


class ClinicServiceForm(forms.ModelForm):
    class Meta:
        model = ClinicService
        fields = ["name", "description", "specialty", "is_active"]


class AdminClinicCreateForm(forms.Form):
    """Création d'un établissement par un administrateur. Le propriétaire
    doit être un compte existant déjà au rôle CLINIC_ADMIN (créé via
    l'inscription publique ou la création de compte admin dédiée) — on évite
    ainsi de changer le rôle d'un utilisateur en effet de bord."""

    owner_email = forms.EmailField(label="Email du propriétaire (compte établissement existant)")
    name = forms.CharField(label="Nom de l'établissement", max_length=255)
    phone = forms.CharField(label="Téléphone", max_length=32)
    city = forms.CharField(label="Ville", max_length=100)
    street = forms.CharField(label="Adresse", max_length=255)

    def clean_owner_email(self):
        from apps.accounts.models import User

        email = self.cleaned_data["owner_email"].lower().strip()
        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist as exc:
            raise forms.ValidationError("Aucun compte n'existe avec cette adresse email.") from exc
        if user.role != User.Role.CLINIC_ADMIN:
            raise forms.ValidationError("Ce compte n'a pas le rôle Établissement.")
        self.cleaned_data["owner"] = user
        return email
