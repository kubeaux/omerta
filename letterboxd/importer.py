"""Traitement d'un import par lots : rapprochement des films puis création des passages."""
import time
import unicodedata

from django.db import transaction
from django.db.models import Q

from catalog.models import Film
from catalog.tmdb import TMDBError, TMDBNotConfigured, film_from_data, get_movie, import_film, search_movies
from journal.models import LogEntry, WatchlistItem

from .models import ImportJob, ImportRow

BATCH_SIZE = 25
TIME_BUDGET_SECONDS = 15  # reste bien sous le délai d'une requête gunicorn (30 s par défaut)
TMDB_DOWN_MESSAGE = "TMDB ne répond pas : réessaie dans un instant."


def normalize(text):
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in decomposed.casefold() if ch.isalnum())


def find_local(title, year):
    films = Film.objects.filter(Q(title__iexact=title) | Q(original_title__iexact=title))
    if year:
        films = films.filter(year=year)
    return films.first()


def find_on_tmdb(title, year):
    wanted = normalize(title)

    def pick(results, tolerance):
        for result in results:
            if wanted in (normalize(result["title"]), normalize(result["original_title"])):
                if year is None or result["year"] is None or abs(result["year"] - year) <= tolerance:
                    return result
        return None

    match = pick(search_movies(title, year) if year else search_movies(title), 0)
    if match is None and year:
        match = pick(search_movies(title), 1)  # l'année diffère parfois d'un an selon la source
    if match is None:
        # Letterboxd exporte les titres anglais, alors que TMDB répond en français : pour un film
        # étranger (« Dogtooth », « Spirited Away »), seule la recherche en anglais le retrouve.
        english = pick(search_movies(title, year, language="en-US") if year else search_movies(title, language="en-US"), 0)
        if english is None and year:
            english = pick(search_movies(title, language="en-US"), 1)
        if english is not None:
            match = get_movie(english["tmdb_id"])  # on garde les données françaises du catalogue
    return match


def resolve_film(row):
    """Film correspondant à la ligne, ou None. Lève TMDBError si TMDB est injoignable."""
    if row.tmdb_id:
        film = Film.objects.filter(tmdb_id=row.tmdb_id).first()
        if film:
            return film
    film = find_local(row.title, row.year)
    if film:
        return film
    if row.tmdb_id:
        try:
            return import_film(row.tmdb_id)
        except TMDBNotConfigured:
            raise
        except TMDBError:
            pass  # identifiant inconnu de TMDB : on retente par le titre
    data = find_on_tmdb(row.title, row.year)
    return film_from_data(data) if data else None


def _complete_undated(user, film, row):
    """Un passage daté du journal complète, plutôt que de doubler, un « vu » sans date (NULL ≠ NULL en SQL)."""
    undated = LogEntry.objects.filter(user=user, film=film, watched_on__isnull=True).first()
    if undated is None:
        return False
    undated.watched_on = row.watched_on
    undated.rewatch = row.rewatch
    if row.rating is not None:
        undated.rating = row.rating
    if row.review:
        undated.review = row.review
    undated.save()
    return True


def process_row(row):
    """Met à jour `row` (sans la sauvegarder). Lève TMDBError si TMDB est en panne."""
    try:
        film = resolve_film(row)
    except TMDBNotConfigured:
        row.status, row.message = ImportRow.Status.UNMATCHED, "Film absent d'Omerta et TMDB n'est pas configuré."
        return
    if film is None:
        row.status, row.message = ImportRow.Status.UNMATCHED, "Aucun film correspondant trouvé."
        return
    row.film = film
    user = row.job.user
    if row.job.kind == ImportJob.Kind.WATCHLIST:
        _, created = WatchlistItem.objects.get_or_create(user=user, film=film)
    elif row.job.kind == ImportJob.Kind.WATCHED:
        # Films « vus » : toujours sans date. Rien n'est ajouté si le film est déjà dans le journal,
        # sauf une note, qui complète un passage sans date et sans note (ordre des fichiers indifférent).
        existing = LogEntry.objects.filter(user=user, film=film)
        if not existing.exists():
            LogEntry.objects.create(user=user, film=film, watched_on=None, rating=row.rating)
            created = True
        elif row.rating is not None:
            created = bool(existing.filter(watched_on__isnull=True, rating__isnull=True).update(rating=row.rating))
        else:
            created = False
    elif LogEntry.objects.filter(user=user, film=film, watched_on=row.watched_on).exists():
        created = False
    elif _complete_undated(user, film, row):
        created = True
    else:
        LogEntry.objects.create(
            user=user, film=film, watched_on=row.watched_on, rating=row.rating, review=row.review, rewatch=row.rewatch
        )
        created = True
    row.status = ImportRow.Status.IMPORTED if created else ImportRow.Status.DUPLICATE
    row.message = "" if created else "Déjà dans ton journal."


def process_batch(job, size=BATCH_SIZE, budget=TIME_BUDGET_SECONDS):
    """Traite jusqu'à `size` lignes en attente.

    S'arrête si TMDB est en panne ou si le budget de temps est dépassé.
    Renvoie (lignes traitées, True si TMDB était injoignable).
    """
    deadline = time.monotonic() + budget
    handled = 0
    tmdb_down = False
    with transaction.atomic():
        rows = job.rows.select_for_update(skip_locked=True).filter(status=ImportRow.Status.PENDING).select_related("job")
        for row in rows[:size]:
            if time.monotonic() > deadline:
                break
            try:
                process_row(row)
            except TMDBError:
                row.status, row.message = ImportRow.Status.ERROR, TMDB_DOWN_MESSAGE
                row.save()
                handled += 1
                tmdb_down = True
                break  # inutile d'insister sur les lignes suivantes
            row.save()
            handled += 1
    return handled, tmdb_down
