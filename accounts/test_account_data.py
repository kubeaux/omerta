import json
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalog.models import Film
from journal.models import LogEntry, WatchlistItem
from letterboxd.models import ImportJob
from social.models import Follow, Report

from .models import User

PASSWORD = "mot-de-passe-solide-42"


class AccountBase(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@example.com", PASSWORD, promo="Promo 2", bio="Bio")
        self.bob = User.objects.create_user("bob", "bob@example.com", PASSWORD)
        self.film = Film.objects.create(tmdb_id=1, title="Le Film Test", year=1999)
        self.client.force_login(self.alice)


class ExportTests(AccountBase):
    def test_export_contains_my_data_and_nothing_secret_or_foreign(self):
        LogEntry.objects.create(user=self.alice, film=self.film, rating=Decimal("4.5"), review="Mon avis", liked=True)
        LogEntry.objects.create(user=self.bob, film=self.film, review="Avis privé de Bob")
        WatchlistItem.objects.create(user=self.alice, film=Film.objects.create(tmdb_id=2, title="À voir"))
        Follow.objects.create(follower=self.alice, followed=self.bob)
        Follow.objects.create(follower=self.bob, followed=self.alice)
        Report.objects.create(reporter=self.alice, reason="spam", profile_user=self.bob)
        ImportJob.objects.create(user=self.alice, kind="diary", filename="diary.csv")

        response = self.client.get(reverse("account_export"))
        self.assertEqual(response["Content-Type"], "application/json; charset=utf-8")
        self.assertIn("attachment", response["Content-Disposition"])
        text = response.content.decode("utf-8")
        data = json.loads(text)

        self.assertEqual(data["account"]["email"], "alice@example.com")
        self.assertEqual(data["account"]["promo"], "Promo 2")
        self.assertEqual(data["journal"][0]["review"], "Mon avis")
        self.assertEqual(data["journal"][0]["rating"], "4.5")
        self.assertEqual([w["film"] for w in data["watchlist"]], ["À voir"])
        self.assertEqual((data["following"], data["followers"]), (["bob"], ["bob"]))
        self.assertEqual(data["reports_made"][0]["reason"], "Spam ou publicité")
        self.assertEqual(data["import_history"][0]["filename"], "diary.csv")
        self.assertNotIn("Avis privé de Bob", text)
        self.assertNotIn("bob@example.com", text)
        self.assertNotIn("password", text.lower())
        self.assertNotIn(self.alice.password, text)

    def test_export_of_an_undated_entry_has_null_watched_on(self):
        # (c) export JSON : null, et les passages sans date viennent après les passages datés
        LogEntry.objects.create(user=self.alice, film=self.film, watched_on=None, review="sans date")
        LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2024-03-04", review="daté")
        journal = json.loads(self.client.get(reverse("account_export")).content)["journal"]
        self.assertEqual([(e["review"], e["watched_on"]) for e in journal], [("daté", "2024-03-04"), ("sans date", None)])

    def test_export_keeps_accents_readable(self):
        LogEntry.objects.create(user=self.alice, film=self.film, review="Très émouvant")
        self.assertIn("Très émouvant", self.client.get(reverse("account_export")).content.decode("utf-8"))

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("account_export")).status_code, 302)
        self.assertEqual(self.client.get(reverse("account_data")).status_code, 302)

    def test_data_page(self):
        response = self.client.get(reverse("account_data"))
        self.assertContains(response, reverse("account_export"))
        self.assertContains(response, reverse("account_delete"))


class DeleteTests(AccountBase):
    def test_wrong_password_deletes_nothing(self):
        response = self.client.post(reverse("account_delete"), {"password": "faux", "confirm": "on"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(username="alice").exists())

    def test_confirmation_is_required(self):
        self.client.post(reverse("account_delete"), {"password": PASSWORD})
        self.assertTrue(User.objects.filter(username="alice").exists())

    def test_deletion_removes_the_account_and_everything_attached(self):
        entry = LogEntry.objects.create(user=self.alice, film=self.film, review="Mon avis")
        LogEntry.objects.create(user=self.bob, film=self.film, review="Avis de Bob")
        WatchlistItem.objects.create(user=self.alice, film=self.film)
        Follow.objects.create(follower=self.alice, followed=self.bob)
        Follow.objects.create(follower=self.bob, followed=self.alice)
        Report.objects.create(reporter=self.alice, reason="spam", profile_user=self.bob)
        Report.objects.create(reporter=self.bob, reason="spam", entry=entry)
        ImportJob.objects.create(user=self.alice, kind="diary")

        response = self.client.post(reverse("account_delete"), {"password": PASSWORD, "confirm": "on"})

        self.assertRedirects(response, reverse("home"))
        self.assertFalse(User.objects.filter(username="alice").exists())
        self.assertEqual(LogEntry.objects.get().review, "Avis de Bob")  # les données de Bob restent
        self.assertEqual(WatchlistItem.objects.count(), 0)
        self.assertEqual(Follow.objects.count(), 0)
        self.assertEqual(Report.objects.count(), 0)
        self.assertEqual(ImportJob.objects.count(), 0)
        self.assertTrue(Film.objects.filter(pk=self.film.pk).exists())  # le catalogue n'est pas touché
        self.assertNotIn("_auth_user_id", self.client.session)  # déconnecté

    def test_cannot_delete_someone_else(self):
        self.client.post(reverse("account_delete"), {"password": PASSWORD, "confirm": "on"})
        self.assertTrue(User.objects.filter(username="bob").exists())

    def test_last_superuser_cannot_delete_itself(self):
        admin = User.objects.create_superuser("admin", "admin@example.com", PASSWORD)
        self.client.force_login(admin)
        response = self.client.post(reverse("account_delete"), {"password": PASSWORD, "confirm": "on"})
        self.assertContains(response, "seul administrateur")
        self.assertTrue(User.objects.filter(username="admin").exists())

    def test_a_superuser_can_delete_itself_when_another_exists(self):
        User.objects.create_superuser("admin2", "admin2@example.com", PASSWORD)
        admin = User.objects.create_superuser("admin", "admin@example.com", PASSWORD)
        self.client.force_login(admin)
        self.client.post(reverse("account_delete"), {"password": PASSWORD, "confirm": "on"})
        self.assertFalse(User.objects.filter(username="admin").exists())


class PrivacyPageTests(TestCase):
    def test_privacy_page_lists_member_data_and_recipients(self):
        with self.settings(MIN_AGE=18, CONTROLLER_NAME="Responsable Test", CONTACT_EMAIL="contact@example.com"):
            html = self.client.get(reverse("privacy")).content.decode("utf-8")
        for expected in ["Responsable Test", "contact@example.com", "18 ans ou plus", "TMDB", "adresse IP", "cookies indispensables",
                         "télécharger", "supprimer", "30 jours", "visibles par les autres membres"]:
            self.assertIn(expected, html)
        self.assertNotIn("type de carte", html)  # l'ancien texte (cartes UGC) a disparu
