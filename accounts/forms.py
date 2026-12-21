from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm

from .models import InviteCode, User


class SignupForm(UserCreationForm):
    email = forms.EmailField(label="E-mail")
    invite_code = forms.CharField(label="Code d'invitation", max_length=40)
    age_ok = forms.BooleanField(label="J'ai l'âge minimum requis")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["age_ok"].label = f"J'ai {settings.MIN_AGE} ans ou plus"

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Cette adresse est déjà utilisée.")
        return email

    def clean_invite_code(self):
        code = self.cleaned_data["invite_code"].strip()
        invite = InviteCode.objects.filter(code=code).first()
        if invite is None or not invite.is_usable():
            raise forms.ValidationError("Ce code d'invitation n'est pas valide.")
        return code


class DeleteAccountForm(forms.Form):
    password = forms.CharField(label="Ton mot de passe", widget=forms.PasswordInput)
    confirm = forms.BooleanField(label="Je comprends que la suppression est définitive")

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_password(self):
        if not self.user.check_password(self.cleaned_data["password"]):
            raise forms.ValidationError("Mot de passe incorrect.")
        return self.cleaned_data["password"]

    def clean(self):
        cleaned = super().clean()
        if self.user.is_superuser and not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError(
                "Tu es le seul administrateur : crée ou promeus un autre administrateur avant de supprimer ce compte."
            )
        return cleaned


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("bio", "promo")
        widgets = {"bio": forms.Textarea(attrs={"rows": 3})}
