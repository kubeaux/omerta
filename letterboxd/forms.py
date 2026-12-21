from django import forms

from .models import ImportJob
from .parser import MAX_BYTES


class ImportForm(forms.Form):
    kind = forms.ChoiceField(label="Contenu du fichier", choices=ImportJob.Kind.choices)
    file = forms.FileField(label="Fichier CSV", help_text="UTF-8, 2 Mo maximum, 5 000 lignes maximum.")

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if uploaded.size > MAX_BYTES:
            raise forms.ValidationError("Fichier trop gros (2 Mo maximum). Découpe-le en plusieurs fichiers.")
        return uploaded
