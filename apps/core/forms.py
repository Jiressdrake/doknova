from django import forms


class ContactForm(forms.Form):
    full_name = forms.CharField(label="Nom complet", max_length=150)
    email = forms.EmailField(label="Adresse email")
    subject = forms.CharField(label="Sujet", max_length=200)
    message = forms.CharField(label="Message", widget=forms.Textarea(attrs={"rows": 5}))
