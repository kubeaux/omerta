from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from journal.models import LogEntry
from notifications.models import Notification
from notifications.services import notify

from .models import EntryComment, EntryLike


def entry_detail(request, pk):
    entry = get_object_or_404(LogEntry.objects.select_related("user", "film"), pk=pk)
    comments = entry.comments.select_related("author")
    like_count = entry.social_likes.count()
    user_liked = entry.social_likes.filter(user=request.user).exists()
    return render(
        request,
        "social/interactions/entry_detail.html",
        {
            "entry": entry,
            "comments": comments,
            "like_count": like_count,
            "user_liked": user_liked,
        },
    )


@require_POST
def entry_like_toggle(request, pk):
    entry = get_object_or_404(LogEntry.objects.select_related("user", "film"), pk=pk)
    like, created = EntryLike.objects.get_or_create(entry=entry, user=request.user)
    if created:
        notify(
            recipient=entry.user,
            actor=request.user,
            kind=Notification.Kind.LIKE,
            target_url=reverse("interactions:entry_detail", args=[entry.pk]),
            message=f"{request.user.username} a aimé ton avis sur « {entry.film.title} ».",
        )
    else:
        like.delete()
    if getattr(request, "htmx", False):
        return render(
            request,
            "social/interactions/_like_button.html",
            {"entry": entry, "like_count": entry.social_likes.count(), "user_liked": created},
        )
    return redirect("interactions:entry_detail", pk=entry.pk)


@require_POST
def entry_comment_create(request, pk):
    entry = get_object_or_404(LogEntry.objects.select_related("user", "film"), pk=pk)
    body = request.POST.get("body", "").strip()
    if body:
        EntryComment.objects.create(entry=entry, author=request.user, body=body[:1000])
        recipients = {entry.user}
        recipients.update(c.author for c in entry.comments.select_related("author"))
        recipients.discard(request.user)
        url = reverse("interactions:entry_detail", args=[entry.pk])
        for recipient in recipients:
            notify(
                recipient=recipient,
                actor=request.user,
                kind=Notification.Kind.COMMENT,
                target_url=url,
                message=f"{request.user.username} a commenté l'avis sur « {entry.film.title} ».",
            )
        messages.success(request, "Commentaire publié.")
    return redirect("interactions:entry_detail", pk=entry.pk)
