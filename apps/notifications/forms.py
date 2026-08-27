from django import forms

from .models import ScheduledNotification


class ScheduledNotificationForm(forms.ModelForm):
    target_user_email = forms.EmailField(
        label="Email du destinataire", required=False, help_text="Requis uniquement si l'audience est « Utilisateur spécifique »"
    )
    scheduled_at = forms.DateTimeField(
        label="Date d'envoi", required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        help_text="Laisser vide pour un envoi immédiat",
    )

    class Meta:
        model = ScheduledNotification
        fields = ["title", "body", "audience"]
        widgets = {"body": forms.Textarea(attrs={"rows": 4})}

    def clean(self):
        cleaned_data = super().clean()
        audience = cleaned_data.get("audience")
        target_email = cleaned_data.get("target_user_email")

        if audience == ScheduledNotification.Audience.SINGLE_USER:
            if not target_email:
                self.add_error("target_user_email", "Indiquez l'email du destinataire.")
            else:
                from apps.accounts.models import User

                try:
                    cleaned_data["target_user"] = User.objects.get(email__iexact=target_email)
                except User.DoesNotExist:
                    self.add_error("target_user_email", "Aucun compte n'existe avec cette adresse email.")
        return cleaned_data
