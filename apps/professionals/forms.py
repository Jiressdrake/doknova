from django import forms

from apps.core.choices import WEEKDAY_CHOICES

from .models import Availability, AvailabilityException, ProfessionalProfile, Specialty

MAX_EXCEPTION_RANGE_DAYS = 90


class ProfessionalProfileEditForm(forms.ModelForm):
    """Édition du profil métier par le professionnel lui-même, après
    inscription. Le numéro d'ordre et son justificatif restent non
    modifiables ici : tout changement nécessiterait une revalidation."""

    specialties = forms.CharField(
        label="Spécialités (séparées par des virgules)",
        help_text="Ex : Cardiologie, Médecine générale",
    )

    class Meta:
        model = ProfessionalProfile
        # "specialties" is deliberately NOT listed here: it's a real
        # ManyToManyField on the model, and Django's ModelForm would try to
        # auto-save it via _save_m2m() using our plain-string form field,
        # which breaks (.set() expects Specialty instances, not a string).
        # It's declared above as a free-standing field and saved manually below.
        fields = [
            "bio",
            "city",
            "quartier",
            "phone_number_2",
            "years_of_experience",
            "consultation_fee",
            "accepts_teleconsultation",
            "accepts_in_person",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["specialties"].initial = ", ".join(
                self.instance.specialties.values_list("name", flat=True)
            )

    def save(self, commit=True):
        instance = super().save(commit=commit)
        if commit:
            names = [n.strip() for n in self.cleaned_data["specialties"].split(",") if n.strip()]
            specialties = [Specialty.objects.get_or_create(name=name)[0] for name in names]
            instance.specialties.set(specialties)
        return instance


class AvailabilityForm(forms.ModelForm):
    """Créneau récurrent. "weekday" n'est volontairement pas dans Meta.fields :
    c'est un champ à choix multiple ici (un créneau identique peut s'appliquer
    à plusieurs jours en une seule soumission), pas le ChoiceField à un seul
    jour généré par défaut pour ce champ du modèle. La vue crée une
    Availability par jour coché à partir de cleaned_data."""

    weekdays = forms.MultipleChoiceField(
        label="Jours",
        choices=WEEKDAY_CHOICES,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Availability
        fields = [
            "start_time",
            "end_time",
            "slot_duration_minutes",
            "location_type",
            "clinic",
            "valid_from",
            "valid_until",
        ]
        widgets = {
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
            "valid_from": forms.DateInput(attrs={"type": "date"}),
            "valid_until": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        if start_time and end_time and end_time <= start_time:
            raise forms.ValidationError("L'heure de fin doit être postérieure à l'heure de début.")
        return cleaned_data


class AvailabilityExceptionForm(forms.ModelForm):
    """Exception ponctuelle (congé, jour férié, horaire modifié). "end_date"
    est un champ libre (non lié au modèle, qui ne stocke qu'une date par
    ligne) : quand il est renseigné, la vue crée une AvailabilityException
    par jour de la période plutôt qu'une seule."""

    end_date = forms.DateField(
        label="Jusqu'au (optionnel, pour une période)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    # "end_date" isn't a model field, so Django would otherwise append it
    # after every Meta.fields entry (including "reason") instead of right
    # next to "date" where it reads naturally.
    field_order = ["date", "end_date", "is_unavailable", "start_time", "end_time", "reason"]

    class Meta:
        model = AvailabilityException
        fields = ["date", "is_unavailable", "start_time", "end_time", "reason"]
        labels = {"date": "Du"}
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        date = cleaned_data.get("date")
        end_date = cleaned_data.get("end_date")
        if end_date and date:
            if end_date < date:
                raise forms.ValidationError("La date de fin doit être postérieure ou égale à la date de début.")
            if (end_date - date).days > MAX_EXCEPTION_RANGE_DAYS:
                raise forms.ValidationError(
                    f"La période ne peut pas dépasser {MAX_EXCEPTION_RANGE_DAYS} jours."
                )
        return cleaned_data
