"""Client TMDB minimal (bibliothèque standard uniquement).

Le jeton vient de settings.TMDB_TOKEN. Les erreurs réseau et les réponses
invalides deviennent des TMDBError : les vues les transforment en message.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

from .models import Film

API_BASE = "https://api.themoviedb.org/3"
TIMEOUT_SECONDS = 6
LANGUAGE = "fr-FR"
MAX_RESULTS = 20


class TMDBError(Exception):
    pass


class TMDBNotConfigured(TMDBError):
    pass


def is_configured():
    return bool(settings.TMDB_TOKEN)


def _get(path, params=None, language=None):
    token = settings.TMDB_TOKEN
    if not token:
        raise TMDBNotConfigured("TMDB_TOKEN n'est pas défini.")
    query = urllib.parse.urlencode({"language": language or LANGUAGE, **(params or {})})
    request = urllib.request.Request(
        f"{API_BASE}{path}?{query}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        # Jamais le jeton ni l'URL complète dans le message.
        raise TMDBError(f"TMDB injoignable ou réponse invalide ({type(exc).__name__}).") from exc


def _normalize(item):
    release = item.get("release_date") or ""
    return {
        "tmdb_id": int(item["id"]),
        "title": item.get("title") or item.get("original_title") or "",
        "original_title": item.get("original_title") or "",
        "year": int(release[:4]) if release[:4].isdigit() else None,
        "poster_path": item.get("poster_path") or "",
        "overview": item.get("overview") or "",
    }


def search_movies(query, year=None, language=None):
    params = {"query": query, "include_adult": "false", "page": 1}
    if year:
        params["year"] = year
    data = _get("/search/movie", params, language=language)
    results = data.get("results") or []
    return [_normalize(item) for item in results if isinstance(item, dict) and "id" in item][:MAX_RESULTS]


def get_movie(tmdb_id):
    data = _get(f"/movie/{int(tmdb_id)}")
    if not isinstance(data, dict) or "id" not in data:
        raise TMDBError("Réponse TMDB inattendue.")
    return _normalize(data)


def film_from_data(data):
    """Crée ou met à jour un Film à partir d'un dict normalisé."""
    values = {key: value for key, value in data.items() if key != "tmdb_id"}
    film, _ = Film.objects.update_or_create(tmdb_id=data["tmdb_id"], defaults=values)
    return film


def import_film(tmdb_id):
    """Renvoie le Film en base, en le récupérant sur TMDB s'il n'y est pas encore (cache)."""
    film = Film.objects.filter(tmdb_id=tmdb_id).first()
    if film is not None:
        return film
    return film_from_data(get_movie(tmdb_id))
