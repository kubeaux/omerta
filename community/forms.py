from django import forms
from django.db.models import Q

from accounts.models import User
from social.models import Report

from .models import Call, Event, Group, Work, WorkCredit
from .utils import validate_image_size

CAMPUS_CHOICES = [("", "Tous / Non précisé")] + list(User.Campus.choices)


class CallForm(forms.ModelForm):
    campus = forms.ChoiceField(label="Campus", choices=CAMPUS_CHOICES, required=False)
    event_date = forms.DateTimeField(
        label="Date concernée (optionnel)",
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    class Meta:
        model = Call
        fields = ("category", "title", "body", "campus", "group", "event_date")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["group"].queryset = Group.objects.filter(
                Q(is_private=False) | Q(memberships__user=user)
            ).distinct()
        self.fields["group"].required = False


class EventForm(forms.ModelForm):
    starts_at = forms.DateTimeField(
        label="Date et heure",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    class Meta:
        model = Event
        fields = ("title", "starts_at", "venue", "work", "group", "ticket_url", "description")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["group"].queryset = Group.objects.filter(
                Q(is_private=False) | Q(memberships__user=user)
            ).distinct()
        self.fields["group"].required = False
        self.fields["work"].required = False


class GroupForm(forms.ModelForm):
    campus = forms.ChoiceField(label="Campus", choices=CAMPUS_CHOICES, required=False)

    class Meta:
        model = Group
        fields = ("name", "kind", "campus", "description", "is_private")


class WorkForm(forms.ModelForm):
    class Meta:
        model = Work
        fields = ("kind", "title", "author_or_director", "year", "venue", "synopsis", "poster")

    def clean_poster(self):
        return validate_image_size(self.cleaned_data.get("poster"))


class WorkCreditForm(forms.ModelForm):
    user = forms.ModelChoiceField(
        label="Membre", queryset=User.objects.filter(is_active=True).order_by("username")
    )

    class Meta:
        model = WorkCredit
        fields = ("user", "role", "character_name")


class ActorProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "avatar",
            "bio",
            "promo",
            "campus",
            "track",
            "year_level",
            "showreel_url",
            "available_for_scenes",
            "available_for_shoots",
        )

    def clean_avatar(self):
        return validate_image_size(self.cleaned_data.get("avatar"))


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ("reason", "details")
        widgets = {"details": forms.Textarea(attrs={"rows": 3})}
