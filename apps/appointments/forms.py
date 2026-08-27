from django import forms

from .models import Appointment


class BookingConfirmForm(forms.Form):
    reason_for_visit = forms.CharField(
        label="Motif de la consultation",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Décrivez brièvement le motif de votre visite"}),
    )
    location_type = forms.ChoiceField(label="Type de consultation", choices=Appointment.LocationType.choices)
    patient_city = forms.CharField(label="Ville", max_length=100, required=False)
    patient_quartier = forms.CharField(label="Quartier", max_length=100, required=False)
    # Remplis par le bouton "Partager ma position" (géolocalisation navigateur),
    # jamais saisis directement par le patient.
    patient_latitude = forms.DecimalField(widget=forms.HiddenInput, required=False)
    patient_longitude = forms.DecimalField(widget=forms.HiddenInput, required=False)


class CancelAppointmentForm(forms.Form):
    cancellation_reason = forms.CharField(
        label="Motif d'annulation", required=False, widget=forms.Textarea(attrs={"rows": 2})
    )
