import io
import json
import urllib.error
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User

from . import tmdb
from .models import Film


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def fake_urlopen(payload, captured=None):
    def _urlopen(request, timeout=None):
        if captured is not None:
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["timeout"] = timeout
        return FakeResponse(json.dumps(payload).encode())

    return _urlopen


SEARCH_PAYLOAD = {
    "results": [
        {"id": 1, "title": "Le Film Test", "original_title": "The Test Film", "release_date": "1999-05-12",
         "poster_path": "/abc.jpg", "overview": "Un synopsis."},
        {"id": 2, "title": "Sans date", "release_date": "", "poster_path": None},
        {"title": "Pas d'id"},
    ]
}


@override_settings(TMDB_TOKEN="jeton-de-test")
class TMDBClientTests(TestCase):
    def test_search_sends_bearer_token_and_parameters(self):
        captured = {}
        with mock.patch("catalog.tmdb.urllib.request.urlopen", fake_urlopen(SEARCH_PAYLOAD, captured)):
            results = tmdb.search_movies("le film", year=1999)
        self.assertIn("/search/movie?", captured["url"])
        self.assertIn("query=le+film", captured["url"])
        self.assertIn("language=fr-FR", captured["url"])
        self.assertIn("year=1999", captured["url"])
        self.assertEqual(captured["headers"]["Authorization"], "Bearer jeton-de-test")
        self.assertEqual(captured["timeout"], tmdb.TIMEOUT_SECONDS)
        self.assertEqual([r["tmdb_id"] for r in results], [1, 2])  # l'entrée sans id est ignorée

    def test_normalization(self):
        with mock.patch("catalog.tmdb.urllib.request.urlopen", fake_urlopen(SEARCH_PAYLOAD)):
            first, second = tmdb.search_movies("x")
        self.assertEqual(first["year"], 1999)
        self.assertEqual(first["poster_path"], "/abc.jpg")
        self.assertIsNone(second["year"])
        self.assertEqual(second["poster_path"], "")

    def test_network_error_becomes_tmdb_error_without_leaking_token(self):
        with mock.patch("catalog.tmdb.urllib.request.urlopen", side_effect=urllib.error.URLError("boom")):
            with self.assertRaises(tmdb.TMDBError) as ctx:
                tmdb.search_movies("x")
        self.assertNotIn("jeton-de-test", str(ctx.exception))

    def test_invalid_json_becomes_tmdb_error(self):
        bad = mock.Mock(return_value=FakeResponse(b"pas du json"))
        with mock.patch("catalog.tmdb.urllib.request.urlopen", bad):
            with self.assertRaises(tmdb.TMDBError):
                tmdb.search_movies("x")

    def test_import_film_is_cached(self):
        data = {"id": 7, "title": "Sept", "release_date": "2001-01-01"}
        urlopen = mock.Mock(side_effect=fake_urlopen(data))
        with mock.patch("catalog.tmdb.urllib.request.urlopen", urlopen):
            first = tmdb.import_film(7)
            second = tmdb.import_film(7)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(urlopen.call_count, 1)  # le second appel vient du cache en base
        self.assertEqual(Film.objects.count(), 1)

    def test_not_configured(self):
        with override_settings(TMDB_TOKEN=""):
            self.assertFalse(tmdb.is_configured())
            with self.assertRaises(tmdb.TMDBNotConfigured):
                tmdb.search_movies("x")


class FilmModelTests(TestCase):
    def test_poster_url(self):
        film = Film(tmdb_id=1, title="A", poster_path="/p.jpg")
        self.assertEqual(film.poster_url(), "https://image.tmdb.org/t/p/w342/p.jpg")
        self.assertEqual(Film(tmdb_id=2, title="B").poster_url(), "")

    def test_str(self):
        self.assertEqual(str(Film(tmdb_id=1, title="A", year=2000)), "A (2000)")
        self.assertEqual(str(Film(tmdb_id=2, title="B")), "B")


class CatalogViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", "alice@example.com", "mot-de-passe-solide-42")
        self.client.force_login(self.user)
        self.film = Film.objects.create(tmdb_id=1, title="Le Film Test", year=1999, overview="Résumé.")

    def test_login_required(self):
        self.client.logout()
        for url in [reverse("search"), reverse("film_detail", args=[self.film.pk]), reverse("film_by_tmdb", args=[1])]:
            self.assertEqual(self.client.get(url).status_code, 302, url)

    def test_film_detail(self):
        response = self.client.get(reverse("film_detail", args=[self.film.pk]))
        self.assertContains(response, "Le Film Test")
        self.assertContains(response, "Résumé.")
        self.assertEqual(self.client.get(reverse("film_detail", args=[9999])).status_code, 404)

    def test_search_without_token_still_finds_local_films(self):
        with override_settings(TMDB_TOKEN=""):
            response = self.client.get(reverse("search"), {"q": "film test"})
        self.assertContains(response, "Le Film Test")
        self.assertContains(response, "jeton TMDB manquant")

    def test_search_merges_remote_and_hides_known_films(self):
        remote = [
            {"tmdb_id": 1, "title": "Le Film Test", "original_title": "", "year": 1999, "poster_path": "", "overview": ""},
            {"tmdb_id": 2, "title": "Autre Film", "original_title": "", "year": 2005, "poster_path": "/z.jpg", "overview": ""},
        ]
        with override_settings(TMDB_TOKEN="x"), mock.patch("catalog.tmdb.search_movies", return_value=remote):
            response = self.client.get(reverse("search"), {"q": "film"})
        self.assertContains(response, "Autre Film")
        self.assertContains(response, reverse("film_by_tmdb", args=[2]))
        self.assertNotContains(response, reverse("film_by_tmdb", args=[1]))  # déjà au catalogue
        self.assertContains(response, "https://image.tmdb.org/t/p/w342/z.jpg")

    def test_search_survives_tmdb_failure(self):
        with override_settings(TMDB_TOKEN="x"), mock.patch("catalog.tmdb.search_movies", side_effect=tmdb.TMDBError("x")):
            response = self.client.get(reverse("search"), {"q": "film"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "TMDB ne répond pas")

    def test_one_letter_query_does_not_call_tmdb(self):
        with override_settings(TMDB_TOKEN="x"), mock.patch("catalog.tmdb.search_movies") as search:
            self.client.get(reverse("search"), {"q": "a"})
        search.assert_not_called()

    def test_query_is_escaped(self):
        with override_settings(TMDB_TOKEN=""):
            response = self.client.get(reverse("search"), {"q": "<script>alert(1)</script>"})
        self.assertNotContains(response, "<script>alert(1)</script>")

    def test_film_by_tmdb_imports_then_redirects(self):
        data = {"tmdb_id": 42, "title": "Quarante-deux", "original_title": "", "year": 2010, "poster_path": "", "overview": ""}
        with mock.patch("catalog.tmdb.get_movie", return_value=data):
            response = self.client.get(reverse("film_by_tmdb", args=[42]))
        film = Film.objects.get(tmdb_id=42)
        self.assertRedirects(response, reverse("film_detail", args=[film.pk]))

    def test_film_by_tmdb_failure_redirects_to_search_with_message(self):
        with mock.patch("catalog.tmdb.get_movie", side_effect=tmdb.TMDBError("x")):
            response = self.client.get(reverse("film_by_tmdb", args=[43]), follow=True)
        self.assertRedirects(response, reverse("search"))
        self.assertContains(response, "Impossible de récupérer ce film")
        self.assertFalse(Film.objects.filter(tmdb_id=43).exists())
