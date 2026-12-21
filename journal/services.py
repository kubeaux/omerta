from django.db.models import Avg, Count

from .forms import LogEntryForm
from .models import LogEntry, WatchlistItem


def film_stats(film):
    data = film.log_entries.aggregate(average=Avg("rating"), ratings_count=Count("rating"), views_count=Count("id"))
    return data


def film_page_context(user, film, form=None):
    """Tout ce que la fiche film affiche au sujet du journal de l'utilisateur connecté."""
    return {
        "film": film,
        "my_entries": LogEntry.objects.filter(user=user, film=film),
        "log_form": form or LogEntryForm(),
        "in_watchlist": WatchlistItem.objects.filter(user=user, film=film).exists(),
        "stats": film_stats(film),
    }
