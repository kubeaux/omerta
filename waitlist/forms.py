from django import forms

from .models import Signup


class SignupForm(forms.Form):
    email = forms.EmailField(label="Ton e-mail")
    status = forms.ChoiceField(label="Ton statut", choices=Signup.Status.choices)
    promo = forms.CharField(label="Ta promo ou ta classe (facultatif)", max_length=80, required=False)
    age_ok = forms.BooleanField(label="J'ai 15 ans ou plus")
    consent = forms.BooleanField(label="J'accepte d'être contacté au sujet du lancement")

    def save(self):
        data = self.cleaned_data
        Signup.objects.get_or_create(
            email=data["email"].lower(),
            defaults={"status": data["status"], "promo": data["promo"]},
        )
