from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from phonenumber_field.formfields import PhoneNumberField

from .models import User


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label="Adresse email", widget=forms.EmailInput(attrs={"autofocus": True}))

    error_messages = {
        "invalid_login": "Adresse email ou mot de passe incorrect.",
        "inactive": "Ce compte est désactivé.",
    }


class BaseRegistrationForm(forms.ModelForm):
    """Champs communs à toute création de compte. Le rôle est fixé par la
    vue appelante (non saisi par l'utilisateur)."""

    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput, strip=False)
    password2 = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput, strip=False)

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "phone_number"]
        widgets = {
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Un compte existe déjà avec cette adresse email.")
        return email

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Les deux mots de passe ne correspondent pas.")
        if password2:
            password_validation.validate_password(password2)
        return password2

    def save(self, role, commit=True):
        user = super().save(commit=False)
        user.role = role
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class PatientRegistrationForm(BaseRegistrationForm):
    date_of_birth = forms.DateField(
        label="Date de naissance", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )


class ProfessionalRegistrationForm(BaseRegistrationForm):
    class Meta(BaseRegistrationForm.Meta):
        fields = BaseRegistrationForm.Meta.fields + ["avatar"]

    avatar = forms.ImageField(label="Photo de profil", required=False)
    phone_number_2 = PhoneNumberField(label="Deuxième téléphone (optionnel)", required=False)
    city = forms.CharField(label="Ville", max_length=100)
    quartier = forms.CharField(label="Quartier", max_length=100, required=False)
    license_number = forms.CharField(label="Numéro d'ordre professionnel", max_length=64)
    license_document = forms.FileField(label="Justificatif d'inscription à l'ordre")
    specialties = forms.CharField(
        label="Spécialités (séparées par des virgules)",
        help_text="Ex : Cardiologie, Médecine générale",
    )
    consultation_fee = forms.DecimalField(label="Tarif de consultation (XAF)", max_digits=10, decimal_places=2)


class ClinicRegistrationForm(BaseRegistrationForm):
    clinic_name = forms.CharField(label="Nom de l'établissement", max_length=255)
    clinic_phone = forms.CharField(label="Téléphone de l'établissement", max_length=32)
    clinic_city = forms.CharField(label="Ville", max_length=100)
    clinic_address = forms.CharField(label="Adresse", max_length=255)


class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone_number", "date_of_birth", "avatar", "preferred_language"]
        widgets = {"date_of_birth": forms.DateInput(attrs={"type": "date"})}


class AdminUserEditForm(forms.ModelForm):
    """Édition d'un compte par un administrateur. Le rôle n'est volontairement
    pas modifiable ici : changer de rôle implique de créer/retirer un profil
    métier (patient/professionnel/établissement), ce qui se fait via les
    parcours de création dédiés plutôt qu'une simple bascule de champ."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone_number", "is_staff"]
