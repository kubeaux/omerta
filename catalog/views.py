from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from . import tmdb
from .context import film_page_context
from .models import Film, poster_url

MIN_QUERY_LENGTH = 2
MAX_QUERY_LENGTH = 100


def search(request):
    query = request.GET.get("q", "").strip()[:MAX_QUERY_LENGTH]
    local, remote, error = [], [], None
    if query:
        local = list(Film.objects.filter(Q(title__icontains=query) | Q(original_title__icontains=query))[:20])
        if len(query) >= MIN_QUERY_LENGTH:
            if not tmdb.is_configured():
                error = "La recherche de nouveaux films n'est pas encore configurée (jeton TMDB manquant)."
            else:
                try:
                    known = set(Film.objects.filter(tmdb_id__isnull=False).values_list("tmdb_id", flat=True))
                    remote = [r for r in tmdb.search_movies(query) if r["tmdb_id"] not in known]
                    for item in remote:
                        item["poster_url"] = poster_url(item["poster_path"])
                except tmdb.TMDBError:
                    error = "TMDB ne répond pas pour le moment. Réessaie dans un instant."
    context = {"query": query, "local": local, "remote": remote, "error": error}
    return render(request, "catalog/search.html", context)


def film_by_tmdb(request, tmdb_id):
    """Ouvre la fiche d'un film TMDB, en l'ajoutant au catalogue s'il n'y est pas (idempotent)."""
    try:
        film = tmdb.import_film(tmdb_id)
    except tmdb.TMDBError:
        messages.error(request, "Impossible de récupérer ce film sur TMDB pour le moment.")
        return redirect("search")
    return redirect("film_detail", pk=film.pk)


def film_detail(request, pk):
    film = get_object_or_404(Film, pk=pk)
    return render(request, "catalog/film_detail.html", film_page_context(request.user, film))
