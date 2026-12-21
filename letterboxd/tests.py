import csv
import io
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog import tmdb
from catalog.models import Film
from journal.models import LogEntry, WatchlistItem

from . import importer, parser
from .models import ImportJob, ImportRow


def csv_bytes(header, *rows, bom=False):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows(rows)
    data = out.getvalue().encode("utf-8")
    return (b"\xef\xbb\xbf" + data) if bom else data


def result(tmdb_id, title, year, original=""):
    return {"tmdb_id": tmdb_id, "title": title, "original_title": original or title, "year": year,
            "poster_path": "", "overview": ""}


DIARY_HEADER = ["Date", "Name", "Year", "Letterboxd URI", "Rating", "Rewatch", "Tags", "Watched Date"]


class ParserTests(TestCase):
    def test_letterboxd_export_style_columns(self):
        content = csv_bytes(DIARY_HEADER, ["2024-02-01", "Parasite", "2019", "https://boxd.it/x", "4.5", "Yes", "", "2024-01-30"])
        row = parser.parse(content, "diary").rows[0]
        self.assertEqual(
            (row["title"], row["year"], row["rating"], row["rewatch"], str(row["watched_on"]), row["problem"]),
            ("Parasite", 2019, Decimal("4.5"), True, "2024-01-30", ""),
        )

    def test_import_style_columns_with_ids_and_rating10(self):
        header = ["LetterboxdURI", "tmdbID", "imdbID", "Title", "Year", "Directors", "Rating", "Rating10", "WatchedDate", "Rewatch", "Tags", "Review"]
        content = csv_bytes(header, ["", "496243", "", "Parasite", "2019", "", "", "9", "2024-01-30", "", "", "Génial, vraiment\nà voir"])
        row = parser.parse(content, "diary").rows[0]
        self.assertEqual((row["tmdb_id"], row["rating"]), (496243, Decimal("4.5")))
        self.assertEqual(row["review"], "Génial, vraiment\nà voir")  # virgule et saut de ligne conservés

    def test_headers_are_matched_loosely_and_bom_is_ignored(self):
        content = csv_bytes(["watched_date", "TITLE", "release year"], ["2024-01-01", "Alien", "1979"], bom=True)
        row = parser.parse(content, "diary").rows[0]
        self.assertEqual((row["title"], row["year"]), ("Alien", 1979))

    def test_date_column_is_used_when_there_is_no_watched_date(self):
        content = csv_bytes(["Date", "Name", "Year", "Rating"], ["2023-05-06", "Alien", "1979", "5"])
        self.assertEqual(str(parser.parse(content, "diary").rows[0]["watched_on"]), "2023-05-06")

    def test_missing_or_future_date_is_flagged_for_diary_only(self):
        future = (timezone.localdate() + timedelta(days=3)).isoformat()
        content = csv_bytes(["Name", "Year", "Watched Date"], ["A", "2000", ""], ["B", "2000", future])
        diary = parser.parse(content, "diary").rows
        self.assertIn("manquante", diary[0]["problem"])
        self.assertIn("futur", diary[1]["problem"])
        self.assertEqual([r["problem"] for r in parser.parse(content, "watchlist").rows], ["", ""])

    def test_french_date_and_decimal_comma(self):
        content = csv_bytes(["Title", "Year", "Rating", "Watched Date"], ["Alien", "1979", "3,5", "31/12/2023"])
        row = parser.parse(content, "diary").rows[0]
        self.assertEqual((row["rating"], str(row["watched_on"])), (Decimal("3.5"), "2023-12-31"))

    def test_invalid_values_become_none_not_errors(self):
        content = csv_bytes(["Title", "Year", "Rating", "tmdbID", "Watched Date"], ["A", "abc", "9", "x", "2024-01-01"], ["B", "1500", "3.3", "-4", "2024-01-01"])
        for row in parser.parse(content, "diary").rows:
            self.assertEqual((row["year"], row["rating"], row["tmdb_id"]), (None, None, None))

    def test_unknown_columns_and_blank_titles_are_ignored(self):
        content = csv_bytes(["Title", "Truc"], ["Alien", "x"], ["", "y"], ["  ", "z"])
        parsed = parser.parse(content, "watchlist")
        self.assertEqual(len(parsed.rows), 1)
        self.assertEqual(parsed.ignored, 2)

    def test_missing_title_column_lists_found_headers(self):
        with self.assertRaises(parser.ParseError) as ctx:
            parser.parse(csv_bytes(["Foo", "Bar"], ["1", "2"]), "diary")
        self.assertIn("Foo, Bar", str(ctx.exception))

    def test_bad_files(self):
        for content, fragment in [(b"", "vide"), ("Title\nÉ".encode("latin-1"), "UTF-8"), (b"Title\n", "Aucune ligne")]:
            with self.assertRaises(parser.ParseError) as ctx:
                parser.parse(content, "diary")
            self.assertIn(fragment, str(ctx.exception))

    def test_size_and_row_limits(self):
        with self.assertRaises(parser.ParseError):
            parser.parse(b"x" * (parser.MAX_BYTES + 1), "diary")
        rows = [[f"Film {i}"] for i in range(parser.MAX_ROWS + 1)]
        with self.assertRaises(parser.ParseError):
            parser.parse(csv_bytes(["Title"], *rows), "watchlist")


class Base(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@example.com", "mot-de-passe-solide-42")
        self.bob = User.objects.create_user("bob", "bob@example.com", "mot-de-passe-solide-42")
        self.client.force_login(self.alice)

    def make_job(self, rows, kind="diary", user=None):
        job = ImportJob.objects.create(user=user or self.alice, kind=kind, filename="test.csv")
        for number, data in enumerate(rows, start=2):
            data = {"title": "Film", "watched_on": "2024-01-01", **data}
            ImportRow.objects.create(job=job, line=number, **data)
        return job


@override_settings(TMDB_TOKEN="x")
class ImporterTests(Base):
    def run_batch(self, job):
        with mock.patch("letterboxd.importer.search_movies", return_value=[]) as search:
            return importer.process_batch(job), search

    def test_local_film_is_matched_without_any_network_call(self):
        film = Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        job = self.make_job([{"title": "alien", "year": 1979, "rating": Decimal("4.5"), "review": "Culte", "rewatch": True}])
        with mock.patch("letterboxd.importer.search_movies", side_effect=AssertionError("réseau")), \
             mock.patch("catalog.tmdb.get_movie", side_effect=AssertionError("réseau")):
            self.assertEqual(importer.process_batch(job), (1, False))
        entry = LogEntry.objects.get()
        self.assertEqual((entry.user, entry.film, entry.rating, entry.review, entry.rewatch, str(entry.watched_on)),
                         (self.alice, film, Decimal("4.5"), "Culte", True, "2024-01-01"))
        self.assertEqual(job.rows.get().status, ImportRow.Status.IMPORTED)

    def test_film_found_on_tmdb_is_created(self):
        job = self.make_job([{"title": "Parasite", "year": 2019}])
        with mock.patch("letterboxd.importer.search_movies", return_value=[result(10, "Parasite", 2019)]):
            importer.process_batch(job)
        self.assertEqual(Film.objects.get().tmdb_id, 10)
        self.assertEqual(LogEntry.objects.count(), 1)

    def test_accents_and_case_do_not_prevent_matching(self):
        job = self.make_job([{"title": "AMELIE", "year": 2001}])
        with mock.patch("letterboxd.importer.search_movies", return_value=[result(5, "Amélie", 2001)]):
            importer.process_batch(job)
        self.assertEqual(LogEntry.objects.count(), 1)

    def test_year_off_by_one_is_accepted_for_exact_title(self):
        job = self.make_job([{"title": "Alien", "year": 1979}])
        # 1re recherche (avec année) vide ; 2e (sans année) trouve le même titre, daté 1978
        with mock.patch("letterboxd.importer.search_movies", side_effect=[[], [result(7, "Alien", 1978)]]):
            importer.process_batch(job)
        self.assertEqual(job.rows.get().status, ImportRow.Status.IMPORTED)
        self.assertEqual(Film.objects.get().year, 1978)
        self.assertEqual(LogEntry.objects.count(), 1)

    def test_english_title_of_foreign_film_is_found_with_english_search(self):
        job = self.make_job([{"title": "Dogtooth", "year": 2009}])
        french = result(11, "Canine", 2009)
        english = result(11, "Dogtooth", 2009)
        searches = lambda query, year=None, language=None: [english] if language == "en-US" else [french]
        with mock.patch("letterboxd.importer.search_movies", side_effect=searches), \
             mock.patch("letterboxd.importer.get_movie", return_value=french):
            importer.process_batch(job)
        self.assertEqual(job.rows.get().status, ImportRow.Status.IMPORTED)
        self.assertEqual(Film.objects.get().title, "Canine")  # titre français conservé

    def test_wrong_year_far_away_or_other_title_is_unmatched(self):
        job = self.make_job([{"title": "Alien", "year": 1979}])
        with mock.patch("letterboxd.importer.search_movies", return_value=[result(8, "Aliens", 1986), result(9, "Alien", 1950)]):
            importer.process_batch(job)
        row = job.rows.get()
        self.assertEqual(row.status, ImportRow.Status.UNMATCHED)
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_tmdb_id_column_is_used_directly(self):
        job = self.make_job([{"title": "Titre bizarre", "tmdb_id": 42}])
        data = result(42, "Quarante-deux", 2010)
        with mock.patch("catalog.tmdb.get_movie", return_value=data) as get_movie:
            importer.process_batch(job)
        get_movie.assert_called_once_with(42)
        self.assertEqual(Film.objects.get().title, "Quarante-deux")

    def test_unknown_tmdb_id_falls_back_to_title(self):
        job = self.make_job([{"title": "Parasite", "year": 2019, "tmdb_id": 999999}])
        with mock.patch("catalog.tmdb.get_movie", side_effect=tmdb.TMDBError("404")), \
             mock.patch("letterboxd.importer.search_movies", return_value=[result(10, "Parasite", 2019)]):
            importer.process_batch(job)
        self.assertEqual(Film.objects.get().tmdb_id, 10)

    @override_settings(TMDB_TOKEN="")
    def test_without_tmdb_token_unknown_films_are_unmatched_with_explanation(self):
        job = self.make_job([{"title": "Inconnu", "year": 2000}])
        importer.process_batch(job)
        row = job.rows.get()
        self.assertEqual(row.status, ImportRow.Status.UNMATCHED)
        self.assertIn("pas configuré", row.message)

    def test_import_is_idempotent(self):
        Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        job = self.make_job([{"title": "Alien", "year": 1979}])
        importer.process_batch(job)
        second = self.make_job([{"title": "Alien", "year": 1979}])
        importer.process_batch(second)
        self.assertEqual(LogEntry.objects.count(), 1)
        self.assertEqual(second.rows.get().status, ImportRow.Status.DUPLICATE)

    def test_same_film_other_date_is_a_new_entry(self):
        Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        job = self.make_job([{"title": "Alien", "year": 1979}, {"title": "Alien", "year": 1979, "watched_on": "2024-06-01"}])
        importer.process_batch(job)
        self.assertEqual(LogEntry.objects.count(), 2)

    def test_watched_import_skips_films_already_in_journal(self):
        seen = Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        Film.objects.create(tmdb_id=2, title="Heat", year=1995)
        LogEntry.objects.create(user=self.alice, film=seen, watched_on="2025-05-05")
        rows = [
            {"title": "Alien", "year": 1979, "watched_on": "2024-12-30"},
            {"title": "Heat", "year": 1995, "watched_on": "2024-12-30", "rating": "4.5"},
        ]
        job = self.make_job(rows, kind="watched")
        importer.process_batch(job)
        statuses = [r.status for r in job.rows.order_by("line")]
        self.assertEqual(statuses, [ImportRow.Status.DUPLICATE, ImportRow.Status.IMPORTED])
        self.assertEqual(LogEntry.objects.filter(user=self.alice, film=seen).count(), 1)
        heat = LogEntry.objects.get(user=self.alice, film__title="Heat")
        self.assertEqual(str(heat.rating), "4.5")
        self.assertIsNone(heat.watched_on)  # la « Date » de watched.csv n'est pas une date de visionnage

    def test_watched_import_never_stores_a_watched_date(self):
        # (a) watched.csv / ratings.csv : watched_on=None, même si le CSV porte une Date
        Film.objects.create(tmdb_id=3, title="Parasite", year=2019)
        content = csv_bytes(["Date", "Name", "Year", "Rating"], ["2024-12-30", "Parasite", "2019", "4.5"])
        parsed = parser.parse(content, "watched").rows[0]
        self.assertIsNone(parsed["watched_on"])
        self.assertEqual(parsed["problem"], "")  # pas d'erreur « date manquante » pour ce type
        job = self.make_job([{"title": "Parasite", "year": 2019, "watched_on": None, "rating": "4.5"}], kind="watched")
        importer.process_batch(job)
        self.assertIsNone(LogEntry.objects.get().watched_on)

    def test_diary_still_requires_a_date_but_watched_does_not(self):
        content = csv_bytes(["Name", "Year"], ["A", "2000"])
        self.assertIn("manquante", parser.parse(content, "diary").rows[0]["problem"])
        self.assertEqual(parser.parse(content, "watched").rows[0]["problem"], "")

    def test_watched_import_is_idempotent_with_null_dates(self):
        # NULL ≠ NULL en SQL : le contrôle de doublon ne doit pas reposer sur watched_on=NULL
        Film.objects.create(tmdb_id=3, title="Parasite", year=2019)
        rows = [{"title": "Parasite", "year": 2019, "watched_on": None}]
        importer.process_batch(self.make_job(rows, kind="watched"))
        again = self.make_job(rows, kind="watched")
        importer.process_batch(again)
        self.assertEqual(again.rows.get().status, ImportRow.Status.DUPLICATE)
        self.assertEqual(LogEntry.objects.count(), 1)

    def test_ratings_complete_an_undated_unrated_entry_whatever_the_file_order(self):
        film = Film.objects.create(tmdb_id=3, title="Parasite", year=2019)
        importer.process_batch(self.make_job([{"title": "Parasite", "year": 2019, "watched_on": None}], kind="watched"))
        rated = self.make_job([{"title": "Parasite", "year": 2019, "watched_on": None, "rating": "4.5"}], kind="watched")
        importer.process_batch(rated)
        entry = LogEntry.objects.get(film=film)
        self.assertEqual((str(entry.rating), entry.watched_on), ("4.5", None))
        self.assertEqual(rated.rows.get().status, ImportRow.Status.IMPORTED)

    def test_dated_diary_row_completes_the_undated_entry_instead_of_duplicating_it(self):
        film = Film.objects.create(tmdb_id=3, title="Parasite", year=2019)
        LogEntry.objects.create(user=self.alice, film=film, watched_on=None)
        job = self.make_job([{"title": "Parasite", "year": 2019, "watched_on": "2024-05-01", "rating": "4.0", "review": "Génial"}])
        importer.process_batch(job)
        entry = LogEntry.objects.get()
        self.assertEqual((str(entry.watched_on), str(entry.rating), entry.review), ("2024-05-01", "4.0", "Génial"))
        self.assertEqual(job.rows.get().status, ImportRow.Status.IMPORTED)

    def test_watchlist_import(self):
        film = Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        job = self.make_job([{"title": "Alien", "year": 1979, "watched_on": None}], kind="watchlist")
        importer.process_batch(job)
        self.assertTrue(WatchlistItem.objects.filter(user=self.alice, film=film).exists())
        again = self.make_job([{"title": "Alien", "year": 1979, "watched_on": None}], kind="watchlist")
        importer.process_batch(again)
        self.assertEqual(again.rows.get().status, ImportRow.Status.DUPLICATE)
        self.assertEqual(WatchlistItem.objects.count(), 1)

    def test_entries_belong_to_job_owner(self):
        Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        job = self.make_job([{"title": "Alien", "year": 1979}], user=self.bob)
        importer.process_batch(job)
        self.assertEqual(LogEntry.objects.get().user, self.bob)

    def test_batches_of_25(self):
        Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        job = self.make_job([{"title": "Alien", "year": 1979, "watched_on": f"2000-01-{day:02d}"} for day in range(1, 29)]
                            + [{"title": "Alien", "year": 1979, "watched_on": "2001-01-01"}, {"title": "Alien", "year": 1979, "watched_on": "2001-01-02"}])
        self.assertEqual(importer.process_batch(job)[0], 25)
        self.assertEqual(importer.process_batch(job)[0], 5)
        self.assertEqual(importer.process_batch(job)[0], 0)

    def test_tmdb_outage_stops_the_batch_and_keeps_remaining_rows_pending(self):
        job = self.make_job([{"title": "A", "year": 2000}, {"title": "B", "year": 2000}, {"title": "C", "year": 2000}])
        with mock.patch("letterboxd.importer.search_movies", side_effect=tmdb.TMDBError("down")):
            handled, down = importer.process_batch(job)
        self.assertEqual((handled, down), (1, True))
        statuses = list(job.rows.order_by("line").values_list("status", flat=True))
        self.assertEqual(statuses, ["error", "pending", "pending"])

    def test_time_budget_is_respected(self):
        Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        job = self.make_job([{"title": "Alien", "year": 1979, "watched_on": f"2000-01-{d:02d}"} for d in range(1, 6)])
        self.assertEqual(importer.process_batch(job, budget=-1), (0, False))


@override_settings(TMDB_TOKEN="x")
class ImportViewTests(Base):
    def upload(self, content, kind="diary", name="diary.csv"):
        return self.client.post(reverse("import_upload"), {"kind": kind, "file": SimpleUploadedFile(name, content)})

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("import_upload")).status_code, 302)
        self.assertEqual(self.client.get(reverse("export_journal")).status_code, 302)

    def test_upload_creates_job_and_rows(self):
        content = csv_bytes(["Name", "Year", "Watched Date"], ["Alien", "1979", "2024-01-01"], ["Sans date", "2000", ""])
        response = self.upload(content)
        job = ImportJob.objects.get()
        self.assertRedirects(response, reverse("import_job", args=[job.pk]))
        self.assertEqual((job.user, job.kind, job.filename), (self.alice, "diary", "diary.csv"))
        statuses = {row.title: row.status for row in job.rows.all()}
        self.assertEqual(statuses, {"Alien": "pending", "Sans date": "error"})

    def test_bad_file_is_reported_and_creates_nothing(self):
        response = self.upload(csv_bytes(["Foo"], ["x"]))
        self.assertContains(response, "Colonne du titre introuvable")
        self.assertEqual(ImportJob.objects.count(), 0)

    def test_oversized_upload_is_refused(self):
        response = self.upload(b"Title\n" + b"x" * (parser.MAX_BYTES + 10))
        self.assertContains(response, "Fichier trop gros")
        self.assertEqual(ImportJob.objects.count(), 0)

    def test_daily_limit(self):
        for _ in range(10):
            ImportJob.objects.create(user=self.alice, kind="diary")
        response = self.upload(csv_bytes(["Title"], ["Alien"]), kind="watchlist")
        self.assertContains(response, "Trop d&#x27;imports")
        self.assertEqual(ImportJob.objects.count(), 10)

    def test_job_page_and_ownership(self):
        job = self.make_job([{"title": "Alien", "year": 1979}])
        self.assertContains(self.client.get(reverse("import_job", args=[job.pk])), "/ 1 lignes traitées")
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(reverse("import_job", args=[job.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("import_step", args=[job.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("import_retry", args=[job.pk])).status_code, 404)

    def test_step_returns_json_progress(self):
        Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        job = self.make_job([{"title": "Alien", "year": 1979}, {"title": "Alien", "year": 1979, "watched_on": "2024-02-02"}])
        response = self.client.post(reverse("import_step", args=[job.pk]), HTTP_ACCEPT="application/json")
        data = response.json()
        self.assertEqual((data["handled"], data["imported"], data["pending"], data["total"], data["tmdb_down"]), (2, 2, 0, 2, False))

    def test_step_without_json_redirects_back(self):
        job = self.make_job([{"title": "Alien", "year": 1979}])
        with mock.patch("letterboxd.importer.search_movies", return_value=[]):
            response = self.client.post(reverse("import_step", args=[job.pk]))
        self.assertRedirects(response, reverse("import_job", args=[job.pk]))

    def test_step_requires_post(self):
        job = self.make_job([{"title": "Alien"}])
        self.assertEqual(self.client.get(reverse("import_step", args=[job.pk])).status_code, 405)

    def test_retry_only_resets_tmdb_failures(self):
        job = self.make_job([
            {"title": "A", "status": "error", "message": importer.TMDB_DOWN_MESSAGE},
            {"title": "B", "status": "error", "message": "Date de visionnage manquante ou illisible.", "watched_on": None},
            {"title": "C", "status": "unmatched", "message": "Aucun film correspondant trouvé."},
        ])
        self.client.post(reverse("import_retry", args=[job.pk]))
        statuses = {r.title: r.status for r in job.rows.all()}
        self.assertEqual(statuses, {"A": "pending", "B": "error", "C": "unmatched"})

    def test_problem_rows_are_listed_and_titles_escaped(self):
        job = self.make_job([{"title": "<b>Bizarre</b>", "status": "unmatched", "message": "Aucun film correspondant trouvé."}])
        response = self.client.get(reverse("import_job", args=[job.pk]))
        self.assertContains(response, "&lt;b&gt;Bizarre&lt;/b&gt;")
        self.assertNotContains(response, "<b>Bizarre</b>")


class ExportTests(Base):
    def setUp(self):
        super().setUp()
        self.film = Film.objects.create(tmdb_id=1, title="Alien, le huitième passager", year=1979)

    def test_export_contains_only_my_entries_in_expected_format(self):
        LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2024-01-02", rating=Decimal("4.5"),
                                review='Il dit "non",\nvraiment.', rewatch=True)
        LogEntry.objects.create(user=self.bob, film=self.film, watched_on="2024-01-03", review="à bob")
        response = self.client.get(reverse("export_journal"))
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment; filename=\"omerta-journal-", response["Content-Disposition"])
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8"))))
        self.assertEqual(rows[0], ["tmdbID", "Title", "Year", "Rating", "WatchedDate", "Rewatch", "Review"])
        self.assertEqual(rows[1], ["1", "Alien, le huitième passager", "1979", "4.5", "2024-01-02", "true", 'Il dit "non",\nvraiment.'])
        self.assertEqual(len(rows), 2)

    def test_export_of_an_undated_entry_has_an_empty_date_and_is_listed_last(self):
        # (c) export CSV : chaîne vide, pas d'appel .isoformat() sur None, passages sans date en dernier
        LogEntry.objects.create(user=self.alice, film=self.film, watched_on=None, rating=Decimal("3.0"))
        LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2024-01-02")
        rows = list(csv.reader(io.StringIO(self.client.get(reverse("export_journal")).content.decode("utf-8"))))
        self.assertEqual([r[4] for r in rows[1:]], ["2024-01-02", ""])
        self.assertEqual(rows[2][3], "3.0")

    def test_empty_export_has_header_only(self):
        rows = list(csv.reader(io.StringIO(self.client.get(reverse("export_journal")).content.decode())))
        self.assertEqual(len(rows), 1)

    def test_export_can_be_reimported_losslessly(self):
        LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2024-01-02", rating=Decimal("3.5"),
                                review='Un "avis", avec virgule\net saut de ligne', rewatch=True)
        exported = self.client.get(reverse("export_journal")).content
        parsed = parser.parse(exported, "diary").rows[0]
        self.assertEqual((parsed["tmdb_id"], parsed["title"], parsed["year"], parsed["rating"], str(parsed["watched_on"]), parsed["rewatch"], parsed["review"]),
                         (1, "Alien, le huitième passager", 1979, Decimal("3.5"), "2024-01-02", True, 'Un "avis", avec virgule\net saut de ligne'))


class PurgeImportsTests(Base):
    def test_old_jobs_are_purged_but_entries_are_kept(self):
        film = Film.objects.create(tmdb_id=1, title="Alien", year=1979)
        LogEntry.objects.create(user=self.alice, film=film)
        old = self.make_job([{"title": "Alien"}])
        new = self.make_job([{"title": "Alien"}])
        ImportJob.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=31))
        call_command("purge_imports")
        self.assertEqual(list(ImportJob.objects.values_list("pk", flat=True)), [new.pk])
        self.assertEqual(LogEntry.objects.count(), 1)
