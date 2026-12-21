from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Film

from .models import LogEntry, WatchlistItem
from .stars import stars


class Base(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@example.com", "mot-de-passe-solide-42")
        self.bob = User.objects.create_user("bob", "bob@example.com", "mot-de-passe-solide-42")
        self.film = Film.objects.create(tmdb_id=1, title="Le Film Test", year=1999)
        self.client.force_login(self.alice)

    def log(self, **extra):
        data = {"watched_on": timezone.localdate().isoformat(), "rating": "4.0", "review": "Très bien.", **extra}
        return self.client.post(reverse("log_create", args=[self.film.pk]), data)


class StarsTests(TestCase):
    def test_stars(self):
        self.assertEqual(stars(Decimal("3.5")), "★★★½")
        self.assertEqual(stars(Decimal("5.0")), "★★★★★")
        self.assertEqual(stars(Decimal("0.5")), "½")
        self.assertEqual(stars(None), "")


class LogCreateTests(Base):
    def test_log_entry_is_created_for_current_user(self):
        response = self.log(liked="on", rewatch="on")
        self.assertRedirects(response, reverse("film_detail", args=[self.film.pk]))
        entry = LogEntry.objects.get()
        self.assertEqual((entry.user, entry.film, entry.rating), (self.alice, self.film, Decimal("4.0")))
        self.assertTrue(entry.liked and entry.rewatch)
        self.assertEqual(entry.review, "Très bien.")

    def test_rating_is_optional(self):
        self.log(rating="")
        self.assertIsNone(LogEntry.objects.get().rating)

    def test_invalid_ratings_are_refused(self):
        for bad in ["0.3", "5.5", "0", "6", "abc", "3.7"]:
            response = self.log(rating=bad)
            self.assertEqual(response.status_code, 200, bad)
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_database_rejects_out_of_range_rating(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            LogEntry.objects.create(user=self.alice, film=self.film, rating=Decimal("9.0"))

    def test_future_date_is_refused(self):
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.assertEqual(self.log(watched_on=tomorrow).status_code, 200)
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_several_entries_for_same_film_are_allowed(self):
        self.log()
        self.log(rewatch="on")
        self.assertEqual(LogEntry.objects.filter(user=self.alice, film=self.film).count(), 2)

    def test_review_length_limit(self):
        self.assertEqual(self.log(review="x" * 5001).status_code, 200)
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(reverse("log_create", args=[self.film.pk])).status_code, 405)

    def test_unknown_film_is_404(self):
        response = self.client.post(reverse("log_create", args=[9999]), {"watched_on": "2026-01-01"})
        self.assertEqual(response.status_code, 404)

    def test_logging_removes_film_from_watchlist(self):
        WatchlistItem.objects.create(user=self.alice, film=self.film)
        self.log()
        self.assertFalse(WatchlistItem.objects.filter(user=self.alice, film=self.film).exists())

    def test_logging_keeps_other_users_watchlist(self):
        WatchlistItem.objects.create(user=self.bob, film=self.film)
        self.log()
        self.assertTrue(WatchlistItem.objects.filter(user=self.bob, film=self.film).exists())

    def test_review_is_escaped(self):
        self.log(review="<script>alert(1)</script>")
        response = self.client.get(reverse("film_detail", args=[self.film.pk]))
        self.assertNotContains(response, "<script>alert(1)</script>")


class OwnershipTests(Base):
    def setUp(self):
        super().setUp()
        self.entry = LogEntry.objects.create(user=self.bob, film=self.film, rating=Decimal("2.0"), review="Bof")

    def test_cannot_edit_someone_elses_entry(self):
        url = reverse("log_edit", args=[self.entry.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {"watched_on": "2026-01-01", "rating": "5.0"}).status_code, 404)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.rating, Decimal("2.0"))

    def test_cannot_delete_someone_elses_entry(self):
        self.assertEqual(self.client.post(reverse("log_delete", args=[self.entry.pk])).status_code, 404)
        self.assertTrue(LogEntry.objects.filter(pk=self.entry.pk).exists())

    def test_owner_can_edit_and_delete(self):
        mine = LogEntry.objects.create(user=self.alice, film=self.film, rating=Decimal("1.0"))
        response = self.client.post(
            reverse("log_edit", args=[mine.pk]),
            {"watched_on": "2026-01-02", "rating": "3.5", "review": "Revu, mieux.", "liked": "on"},
        )
        self.assertRedirects(response, reverse("film_detail", args=[self.film.pk]))
        mine.refresh_from_db()
        self.assertEqual((mine.rating, mine.review, mine.liked), (Decimal("3.5"), "Revu, mieux.", True))
        self.client.post(reverse("log_delete", args=[mine.pk]))
        self.assertFalse(LogEntry.objects.filter(pk=mine.pk).exists())

    def test_delete_requires_post(self):
        mine = LogEntry.objects.create(user=self.alice, film=self.film)
        self.assertEqual(self.client.get(reverse("log_delete", args=[mine.pk])).status_code, 405)
        self.assertTrue(LogEntry.objects.filter(pk=mine.pk).exists())

    def test_edit_form_preselects_existing_rating(self):
        mine = LogEntry.objects.create(user=self.alice, film=self.film, rating=Decimal("3.5"))
        response = self.client.get(reverse("log_edit", args=[mine.pk]))
        self.assertContains(response, '<option value="3.5" selected>')


class WatchlistTests(Base):
    def test_toggle_adds_then_removes(self):
        url = reverse("watchlist_toggle", args=[self.film.pk])
        self.client.post(url)
        self.assertEqual(WatchlistItem.objects.filter(user=self.alice).count(), 1)
        self.client.post(url)
        self.assertEqual(WatchlistItem.objects.filter(user=self.alice).count(), 0)

    def test_unique_constraint(self):
        WatchlistItem.objects.create(user=self.alice, film=self.film)
        with self.assertRaises(IntegrityError), transaction.atomic():
            WatchlistItem.objects.create(user=self.alice, film=self.film)

    def test_toggle_requires_post(self):
        self.assertEqual(self.client.get(reverse("watchlist_toggle", args=[self.film.pk])).status_code, 405)

    def test_watchlist_page_is_per_user(self):
        other = Film.objects.create(tmdb_id=2, title="Film de Bob")
        WatchlistItem.objects.create(user=self.alice, film=self.film)
        WatchlistItem.objects.create(user=self.bob, film=other)
        response = self.client.get(reverse("watchlist", args=["alice"]))
        self.assertContains(response, "Le Film Test")
        self.assertNotContains(response, "Film de Bob")


class DiaryAndPagesTests(Base):
    def test_login_required(self):
        self.client.logout()
        urls = [
            reverse("diary", args=["alice"]),
            reverse("watchlist", args=["alice"]),
            reverse("film_detail", args=[self.film.pk]),
        ]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 302, url)

    def test_diary_lists_only_that_users_entries(self):
        LogEntry.objects.create(user=self.alice, film=self.film, review="Avis d'Alice")
        LogEntry.objects.create(user=self.bob, film=self.film, review="Avis de Bob")
        response = self.client.get(reverse("diary", args=["alice"]))
        self.assertContains(response, "Avis d&#x27;Alice")
        self.assertNotContains(response, "Avis de Bob")

    def test_diary_is_visible_to_other_members(self):
        LogEntry.objects.create(user=self.bob, film=self.film, review="Avis de Bob")
        response = self.client.get(reverse("diary", args=["bob"]))
        self.assertContains(response, "Avis de Bob")
        self.assertNotContains(response, "Supprimer")  # pas d'actions sur le journal d'un autre

    def test_diary_pagination(self):
        LogEntry.objects.bulk_create([LogEntry(user=self.alice, film=self.film) for _ in range(35)])
        first = self.client.get(reverse("diary", args=["alice"]))
        self.assertEqual(len(first.context["page"]), 30)
        second = self.client.get(reverse("diary", args=["alice"]), {"page": 2})
        self.assertEqual(len(second.context["page"]), 5)

    def test_unknown_member_is_404(self):
        self.assertEqual(self.client.get(reverse("diary", args=["fantome"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("watchlist", args=["fantome"])).status_code, 404)

    def test_entries_are_ordered_newest_first(self):
        old = LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2020-01-01", review="ancien")
        new = LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2024-01-01", review="récent")
        entries = list(self.client.get(reverse("diary", args=["alice"])).context["page"])
        self.assertEqual(entries, [new, old])


class FilmPageAndProfileTests(Base):
    def test_film_page_shows_network_stats(self):
        LogEntry.objects.create(user=self.alice, film=self.film, rating=Decimal("4.0"))
        LogEntry.objects.create(user=self.bob, film=self.film, rating=Decimal("3.0"))
        response = self.client.get(reverse("film_detail", args=[self.film.pk]))
        self.assertEqual(response.context["stats"]["ratings_count"], 2)
        self.assertEqual(response.context["stats"]["average"], Decimal("3.5"))
        self.assertContains(response, "3,5 / 5")

    def test_film_page_without_ratings(self):
        self.assertContains(self.client.get(reverse("film_detail", args=[self.film.pk])), "Pas encore de note")

    def test_film_page_shows_only_my_entries_in_my_section(self):
        LogEntry.objects.create(user=self.bob, film=self.film, review="Avis privé de Bob")
        response = self.client.get(reverse("film_detail", args=[self.film.pk]))
        self.assertEqual(list(response.context["my_entries"]), [])

    def test_profile_shows_counts(self):
        LogEntry.objects.create(user=self.alice, film=self.film, rating=Decimal("4.0"))
        WatchlistItem.objects.create(user=self.alice, film=Film.objects.create(tmdb_id=2, title="Autre"))
        response = self.client.get(reverse("profile", args=["alice"]))
        self.assertEqual(response.context["stats"]["entries_count"], 1)
        self.assertEqual(response.context["watchlist_count"], 1)
        self.assertContains(response, "Derniers films vus")


class UndatedEntryTests(Base):
    """Un film peut être « vu » sans date : tri (NULLS LAST sur PostgreSQL), formulaires et rendu."""

    def make_entries(self):
        self.old = LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2020-01-01", review="ancien")
        self.new = LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2024-01-01", review="récent")
        # créé en dernier : sans `nulls_last`, PostgreSQL le placerait tout en haut d'un tri décroissant
        self.undated = LogEntry.objects.create(user=self.alice, film=self.film, watched_on=None, review="sans date")

    def test_default_ordering_puts_undated_entries_last(self):
        self.make_entries()
        self.assertEqual(list(LogEntry.objects.all()), [self.new, self.old, self.undated])

    def test_diary_lists_dated_first_then_a_distinct_undated_section(self):
        self.make_entries()
        response = self.client.get(reverse("diary", args=["alice"]))
        self.assertEqual(list(response.context["page"]), [self.new, self.old, self.undated])
        html = response.content.decode()
        self.assertEqual(html.count("Vus (date non renseignée)"), 1)
        self.assertGreater(html.index("Vus (date non renseignée)"), html.index("récent"))
        self.assertLess(html.index("Vus (date non renseignée)"), html.index("sans date"))
        self.assertNotIn("· date non renseignée", html)  # la section le dit déjà : pas de répétition par ligne

    def test_diary_without_undated_entries_has_no_section(self):
        LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2024-01-01")
        self.assertNotContains(self.client.get(reverse("diary", args=["alice"])), "date non renseignée")

    def test_profile_recent_entries_skip_undated_ones_when_dated_exist(self):
        self.make_entries()
        recent = list(self.client.get(reverse("profile", args=["alice"])).context["recent_entries"])
        self.assertEqual(recent, [self.new, self.old, self.undated])

    def test_log_form_accepts_an_empty_date(self):
        response = self.log(watched_on="")
        self.assertRedirects(response, reverse("film_detail", args=[self.film.pk]))
        self.assertIsNone(LogEntry.objects.get().watched_on)

    def test_log_form_is_prefilled_with_today_but_clearable(self):
        response = self.client.get(reverse("film_detail", args=[self.film.pk]))
        self.assertEqual(response.context["log_form"]["watched_on"].value(), timezone.localdate())
        self.assertFalse(response.context["log_form"].fields["watched_on"].required)

    def test_future_date_is_still_refused(self):
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.log(watched_on=tomorrow)
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_edit_can_clear_and_set_the_date(self):
        entry = LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2024-01-01")
        self.client.post(reverse("log_edit", args=[entry.pk]), {"watched_on": "", "rating": "", "review": ""})
        entry.refresh_from_db()
        self.assertIsNone(entry.watched_on)
        self.assertEqual(self.client.get(reverse("log_edit", args=[entry.pk])).status_code, 200)
        self.client.post(reverse("log_edit", args=[entry.pk]), {"watched_on": "2023-02-03", "rating": "", "review": ""})
        entry.refresh_from_db()
        self.assertEqual(str(entry.watched_on), "2023-02-03")

    def test_str_of_an_undated_entry(self):
        entry = LogEntry.objects.create(user=self.alice, film=self.film, watched_on=None)
        self.assertIn("date non renseignée", str(entry))
