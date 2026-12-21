from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import Notification


def inbox(request):
    items = Notification.objects.select_related("actor").filter(recipient=request.user)[:60]
    return render(request, "notifications/inbox.html", {"notifications": items})


def badge(request):
    count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return render(request, "notifications/_badge.html", {"count": count})


@require_POST
def mark_all_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return redirect("notifications:inbox")
