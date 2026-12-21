from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User
from catalog.context import film_page_context
from catalog.models import Film

from .forms import LogEntryForm
from .models import ENTRY_ORDERING, LogEntry, WatchlistItem

PAGE_SIZE = 30


@require_POST
def log_create(request, film_pk):
    film = get_object_or_404(Film, pk=film_pk)
    form = LogEntryForm(request.POST)
    if not form.is_valid():
        return render(request, "catalog/film_detail.html", film_page_context(request.user, film, form))
    entry = form.save(commit=False)
    entry.user = request.user
    entry.film = film
    entry.save()
    WatchlistItem.objects.filter(user=request.user, film=film).delete()  # vu : plus « à voir »
    messages.success(request, "Ajouté à ton journal.")
    return redirect("film_detail", pk=film.pk)


def log_edit(request, pk):
    entry = get_object_or_404(LogEntry.objects.select_related("film"), pk=pk, user=request.user)
    form = LogEntryForm(request.POST or None, instance=entry)
    if form.is_valid():
        form.save()
        messages.success(request, "Passage modifié.")
        return redirect("film_detail", pk=entry.film_id)
    return render(request, "journal/log_edit.html", {"form": form, "entry": entry})


@require_POST
def log_delete(request, pk):
    entry = get_object_or_404(LogEntry, pk=pk, user=request.user)
    film_id = entry.film_id
    entry.delete()
    messages.success(request, "Passage supprimé.")
    return redirect("film_detail", pk=film_id)


@require_POST
def watchlist_toggle(request, film_pk):
    film = get_object_or_404(Film, pk=film_pk)
    item, created = WatchlistItem.objects.get_or_create(user=request.user, film=film)
    if not created:
        item.delete()
        messages.success(request, "Retiré de ta liste « à voir ».")
    else:
        messages.success(request, "Ajouté à ta liste « à voir ».")
    return redirect("film_detail", pk=film.pk)


def diary(request, username):
    member = get_object_or_404(User, username=username, is_active=True)
    entries = member.log_entries.select_related("film").order_by(*ENTRY_ORDERING)
    page = Paginator(entries, PAGE_SIZE).get_page(request.GET.get("page"))
    items = list(page)
    for position, entry in enumerate(items):
        # Les passages sans date sont triés en dernier : on ouvre leur section au premier d'entre eux.
        entry.starts_undated = entry.watched_on is None and (position == 0 or items[position - 1].watched_on is not None)
    return render(request, "journal/diary.html", {"member": member, "page": page, "entries": items})


def watchlist_page(request, username):
    member = get_object_or_404(User, username=username, is_active=True)
    items = member.watchlist_items.select_related("film")
    page = Paginator(items, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "journal/watchlist.html", {"member": member, "page": page})
