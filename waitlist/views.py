from django.conf import settings
from django.shortcuts import redirect, render

from .forms import SignupForm


def home(request):
    form = SignupForm(request.POST or None)
    if form.is_valid():
        form.save()
        return redirect("thanks")
    return render(request, "waitlist/home.html", {"form": form})


def thanks(request):
    return render(request, "waitlist/thanks.html")


def privacy(request):
    return render(request, "waitlist/privacy.html", {"contact": settings.CONTACT_EMAIL})