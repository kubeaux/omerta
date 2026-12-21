from django.contrib import messages
from django.db.models import Count, Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from community.utils import unique_slug

from .forms import CuratedListForm, CuratedListItemForm
from .models import CuratedList, CuratedListItem


def list_index(request):
    items = (
        CuratedList.objects.select_related("owner")
        .annotate(item_count=Count("items"))
        .filter(Q(is_public=True) | Q(owner=request.user))
    )
    return render(request, "lists/index.html", {"lists": items})


def list_create(request):
    if request.method == "POST":
        form = CuratedListForm(request.POST)
        if form.is_valid():
            curated = form.save(commit=False)
            curated.owner = request.user
            curated.slug = unique_slug(CuratedList, curated.title, max_length=130, owner=request.user)
            curated.save()
            messages.success(request, "Liste créée.")
            return redirect("lists:detail", username=request.user.username, slug=curated.slug)
    else:
        form = CuratedListForm()
    return render(request, "lists/create.html", {"form": form})


def list_detail(request, username, slug):
    curated = get_object_or_404(
        CuratedList.objects.select_related("owner").prefetch_related(
            "items__film", "items__work", "items__added_by"
        ),
        owner__username=username,
        slug=slug,
    )
    if not curated.is_public and curated.owner_id != request.user.id:
        raise Http404
    is_owner = curated.owner_id == request.user.id
    can_add = is_owner or curated.is_collaborative
    items = list(curated.items.all())
    for item in items:
        item.can_delete = is_owner or item.added_by_id == request.user.id
    return render(
        request,
        "lists/detail.html",
        {
            "curated": curated,
            "items": items,
            "is_owner": is_owner,
            "can_add": can_add,
            "item_form": CuratedListItemForm() if can_add else None,
        },
    )


@require_POST
def list_item_add(request, username, slug):
    curated = get_object_or_404(CuratedList.objects.select_related("owner"), owner__username=username, slug=slug)
    if not curated.is_public and curated.owner_id != request.user.id:
        raise Http404
    if curated.owner_id != request.user.id and not curated.is_collaborative:
        messages.error(request, "Cette liste n'est pas collaborative.")
        return redirect("lists:detail", username=username, slug=slug)
    form = CuratedListItemForm(request.POST)
    if form.is_valid():
        item = form.save(commit=False)
        item.curated_list = curated
        item.added_by = request.user
        max_pos = curated.items.aggregate(m=Max("position"))["m"] or 0
        item.position = max_pos + 1
        item.save()
        curated.save(update_fields=["updated_at"])
        messages.success(request, "Ajouté à la liste.")
    else:
        messages.error(request, "Choisis exactement un film OU une œuvre scénique.")
    return redirect("lists:detail", username=username, slug=slug)


@require_POST
def list_item_delete(request, username, slug, item_pk):
    curated = get_object_or_404(CuratedList, owner__username=username, slug=slug)
    item = get_object_or_404(CuratedListItem, pk=item_pk, curated_list=curated)
    if curated.owner_id != request.user.id and item.added_by_id != request.user.id:
        raise Http404
    item.delete()
    messages.success(request, "Élément retiré.")
    return redirect("lists:detail", username=username, slug=slug)


@require_POST
def list_delete(request, username, slug):
    curated = get_object_or_404(CuratedList, owner__username=username, slug=slug, owner=request.user)
    curated.delete()
    messages.success(request, "Liste supprimée.")
    return redirect("lists:index")
