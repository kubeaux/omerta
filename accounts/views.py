import json

from django.contrib import messages
from django.contrib.auth import login, logout
from django.db import transaction
from django.db.models import Avg, Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from journal.models import ENTRY_ORDERING
from social.models import Follow

from .exports import build_user_export
from .forms import DeleteAccountForm, ProfileForm, SignupForm
from .models import InviteCode, User


def signup(request):
    if request.user.is_authenticated:
        return redirect("feed")
    form = SignupForm(request.POST or None)
    if form.is_valid():
        with transaction.atomic():
            if InviteCode.consume(form.cleaned_data["invite_code"]):
                user = form.save()
            else:  # le code a été épuisé entre la validation et maintenant
                user = None
                form.add_error("invite_code", "Ce code d'invitation n'est plus valide.")
        if user is not None:
            login(request, user)
            messages.success(request, "Bienvenue ! Ton compte est créé.")
            return redirect("feed")
    return render(request, "accounts/signup.html", {"form": form})


def me(request):
    return redirect("profile", username=request.user.username)


def profile(request, username):
    profile_user = get_object_or_404(User, username=username, is_active=True)
    entries = profile_user.log_entries
    context = {
        "profile_user": profile_user,
        "recent_entries": entries.select_related("film").order_by(*ENTRY_ORDERING)[:6],
        "stats": entries.aggregate(entries_count=Count("id"), average=Avg("rating")),
        "watchlist_count": profile_user.watchlist_items.count(),
        "followers_count": profile_user.follower_set.count(),
        "following_count": profile_user.following_set.count(),
        "is_following": Follow.objects.filter(follower=request.user, followed=profile_user).exists(),
    }
    return render(request, "accounts/profile.html", context)


def account_data(request):
    return render(request, "accounts/account_data.html")


def account_export(request):
    payload = json.dumps(build_user_export(request.user), ensure_ascii=False, indent=2)
    response = HttpResponse(payload, content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="omerta-mes-donnees-{timezone.localdate().isoformat()}.json"'
    return response


def account_delete(request):
    form = DeleteAccountForm(request.POST or None, user=request.user)
    if form.is_valid():
        user = request.user
        with transaction.atomic():
            logout(request)
            user.delete()
        messages.success(request, "Ton compte et toutes tes données ont été supprimés.")
        return redirect("home")
    return render(request, "accounts/account_delete.html", {"form": form})


def profile_edit(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if form.is_valid():
        form.save()
        messages.success(request, "Profil mis à jour.")
        return redirect("me")
    return render(request, "accounts/profile_edit.html", {"form": form})
