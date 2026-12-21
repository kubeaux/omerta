from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import LogEntry
from .stars import stars

RATING_CHOICES = [("", "Pas de note")] + [
    (f"{Decimal(i) / 2:.1f}", f"{stars(Decimal(i) / 2)} ({str(Decimal(i) / 2).replace('.', ',')})") for i in range(1, 11)
]
MAX_REVIEW_LENGTH = 5000


class LogEntryForm(forms.ModelForm):
    rating = forms.TypedChoiceField(
        label="Note", choices=RATING_CHOICES, coerce=Decimal, empty_value=None, required=False
    )
    review = forms.CharField(
        label="Avis", required=False, max_length=MAX_REVIEW_LENGTH, widget=forms.Textarea(attrs={"rows": 4})
    )

    class Meta:
        model = LogEntry
        fields = ("watched_on", "rating", "review", "rewatch", "liked")
        widgets = {"watched_on": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        help_texts = {"watched_on": "Facultative : laisse vide si tu ne sais plus quand."}

    def clean_watched_on(self):
        value = self.cleaned_data["watched_on"]
        if value is not None and value > timezone.localdate():
            raise forms.ValidationError("Cette date est dans le futur.")
        return value

    def clean_review(self):
        return self.cleaned_data["review"].strip()
