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
    context = {"contact": settings.CONTACT_EMAIL, "controller": settings.CONTROLLER_NAME}
    return render(request, "waitlist/privacy.html", context)


def legal(request):
    return render(request, "waitlist/legal.html", {"contact": settings.CONTACT_EMAIL})