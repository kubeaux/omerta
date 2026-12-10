from django import forms

from .models import Signup


class SignupForm(forms.Form):
    email = forms.EmailField(label="Ton e-mail")
    card = forms.ChoiceField(label="Ta carte ciné", choices=Signup.Card.choices)
    city = forms.CharField(label="Ta ville (facultatif)", max_length=80, required=False)
    consent = forms.BooleanField(label="J'accepte d'être contacté au sujet du lancement")

    def save(self):
        data = self.cleaned_data
        Signup.objects.get_or_create(
            email=data["email"].lower(),
            defaults={"card": data["card"], "city": data["city"]},
        )