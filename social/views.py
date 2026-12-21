from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import User
from journal.models import LogEntry

from .forms import ReportForm
from .models import Follow, Report
from .services import feed_entries

PAGE_SIZE = 20
MEMBERS_PAGE_SIZE = 30


def feed(request):
    page = Paginator(feed_entries(request.user), PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "social/feed.html", {"page": page})


def members(request):
    query = request.GET.get("q", "").strip()[:100]
    users = User.objects.filter(is_active=True).exclude(pk=request.user.pk)
    if query:
        users = users.filter(Q(username__icontains=query) | Q(promo__icontains=query))
    users = users.annotate(
        is_followed=Exists(Follow.objects.filter(follower=request.user, followed=OuterRef("pk")))
    ).order_by("username")
    page = Paginator(users, MEMBERS_PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "social/members.html", {"page": page, "query": query})


@require_POST
def follow_toggle(request, username):
    target = get_object_or_404(User, username=username, is_active=True)
    if target == request.user:
        messages.error(request, "Tu ne peux pas te suivre toi-même.")
        return redirect("profile", username=target.username)
    follow, created = Follow.objects.get_or_create(follower=request.user, followed=target)
    if not created:
        follow.delete()
    return redirect("profile", username=target.username)


def _submit_report(request, form, done_url, **target):
    """Enregistre un signalement (un seul par membre et par cible) puis redirige."""
    if form.is_valid():
        _, created = Report.objects.get_or_create(
            reporter=request.user,
            defaults={"reason": form.cleaned_data["reason"], "details": form.cleaned_data["details"]},
            **target,
        )
        messages.success(
            request,
            "Merci, ton signalement a été transmis." if created else "Tu avais déjà signalé ce contenu, merci.",
        )
        return redirect(done_url)
    return None


def report_entry(request, pk):
    entry = get_object_or_404(LogEntry.objects.select_related("film", "user"), pk=pk, user__is_active=True)
    if entry.user_id == request.user.id:
        messages.error(request, "Tu ne peux pas signaler ton propre avis.")
        return redirect("film_detail", pk=entry.film_id)
    form = ReportForm(request.POST or None)
    response = _submit_report(request, form, reverse("film_detail", args=[entry.film_id]), entry=entry)
    if response:
        return response
    return render(request, "social/report.html", {"form": form, "target": f"l'avis de {entry.user.username}", "entry": entry})


def report_profile(request, username):
    target_user = get_object_or_404(User, username=username, is_active=True)
    if target_user == request.user:
        messages.error(request, "Tu ne peux pas te signaler toi-même.")
        return redirect("me")
    form = ReportForm(request.POST or None)
    response = _submit_report(request, form, reverse("profile", args=[target_user.username]), profile_user=target_user)
    if response:
        return response
    return render(request, "social/report.html", {"form": form, "target": f"le profil de {target_user.username}"})


def follow_list(request, username, kind):
    member = get_object_or_404(User, username=username, is_active=True)
    if kind == "abonnes":
        users = User.objects.filter(following_set__followed=member)
        title = "abonnés"
    else:
        users = User.objects.filter(follower_set__follower=member)
        title = "abonnements"
    users = users.filter(is_active=True).order_by("username")
    page = Paginator(users, MEMBERS_PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "social/follow_list.html", {"member": member, "page": page, "title": title, "kind": kind})
