from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from .models import CuratedList


def list_index(request):
    items = CuratedList.objects.select_related("owner").filter(Q(is_public=True) | Q(owner=request.user))
    return render(request, "lists/index.html", {"lists": items})


def list_detail(request, username, slug):
    curated = get_object_or_404(
        CuratedList.objects.select_related("owner").prefetch_related("items__film", "items__work"),
        owner__username=username,
        slug=slug,
    )
    if not curated.is_public and curated.owner_id != request.user.id:
        raise Http404
    return render(request, "lists/detail.html", {"curated": curated})
