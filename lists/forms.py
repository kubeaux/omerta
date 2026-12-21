from django import forms

from catalog.models import Film
from community.models import Work

from .models import CuratedList, CuratedListItem


class CuratedListForm(forms.ModelForm):
    class Meta:
        model = CuratedList
        fields = ("title", "description", "is_ranked", "is_public", "is_collaborative")


class CuratedListItemForm(forms.ModelForm):
    film = forms.ModelChoiceField(
        label="Film (du catalogue)", queryset=Film.objects.order_by("title"), required=False
    )
    work = forms.ModelChoiceField(
        label="OU Œuvre scénique / court", queryset=Work.objects.order_by("title"), required=False
    )

    class Meta:
        model = CuratedListItem
        fields = ("film", "work", "note")

    def clean(self):
        cleaned = super().clean()
        if bool(cleaned.get("film")) == bool(cleaned.get("work")):
            raise forms.ValidationError(
                "Choisis exactement un élément : soit un film, soit une œuvre scénique."
            )
        return cleaned
