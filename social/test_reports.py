from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import Film
from journal.models import LogEntry

from .models import Report


class ReportBase(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@example.com", "mot-de-passe-solide-42")
        self.bob = User.objects.create_user("bob", "bob@example.com", "mot-de-passe-solide-42")
        self.film = Film.objects.create(tmdb_id=1, title="Le Film Test", year=1999)
        self.entry = LogEntry.objects.create(user=self.bob, film=self.film, review="Un avis blessant")
        self.client.force_login(self.alice)


class ReportEntryTests(ReportBase):
    def test_form_page(self):
        response = self.client.get(reverse("report_entry", args=[self.entry.pk]))
        self.assertContains(response, "Un avis blessant")
        self.assertContains(response, "Signaler l&#x27;avis de bob")

    def test_report_is_created(self):
        response = self.client.post(
            reverse("report_entry", args=[self.entry.pk]), {"reason": "harassment", "details": "Insulte"}
        )
        self.assertRedirects(response, reverse("film_detail", args=[self.film.pk]))
        report = Report.objects.get()
        self.assertEqual((report.reporter, report.entry, report.reason, report.status), (self.alice, self.entry, "harassment", "open"))

    def test_reporting_twice_creates_one_report(self):
        for _ in range(2):
            self.client.post(reverse("report_entry", args=[self.entry.pk]), {"reason": "spam"})
        self.assertEqual(Report.objects.count(), 1)

    def test_cannot_report_own_entry(self):
        mine = LogEntry.objects.create(user=self.alice, film=self.film, review="Mon avis")
        self.client.post(reverse("report_entry", args=[mine.pk]), {"reason": "spam"})
        self.assertEqual(Report.objects.count(), 0)

    def test_invalid_reason_is_refused(self):
        response = self.client.post(reverse("report_entry", args=[self.entry.pk]), {"reason": "nimportequoi"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Report.objects.count(), 0)

    def test_unknown_entry_is_404(self):
        self.assertEqual(self.client.get(reverse("report_entry", args=[9999])).status_code, 404)

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("report_entry", args=[self.entry.pk])).status_code, 302)

    def test_report_link_shown_on_others_reviews_only(self):
        LogEntry.objects.create(user=self.alice, film=self.film, review="Mon avis")
        response = self.client.get(reverse("film_detail", args=[self.film.pk]))
        self.assertContains(response, reverse("report_entry", args=[self.entry.pk]))
        self.assertEqual(response.content.decode().count("/signaler/avis/"), 1)


class ReportProfileTests(ReportBase):
    def test_report_profile(self):
        self.client.post(reverse("report_profile", args=["bob"]), {"reason": "other", "details": "Pseudo choquant"})
        report = Report.objects.get()
        self.assertEqual((report.profile_user, report.entry), (self.bob, None))

    def test_cannot_report_yourself(self):
        self.client.post(reverse("report_profile", args=["alice"]), {"reason": "other"})
        self.assertEqual(Report.objects.count(), 0)

    def test_profile_page_has_report_link_for_others_only(self):
        self.assertContains(self.client.get(reverse("profile", args=["bob"])), reverse("report_profile", args=["bob"]))
        self.assertNotContains(self.client.get(reverse("profile", args=["alice"])), "Signaler ce profil")


class ReportModelTests(ReportBase):
    def test_exactly_one_target_is_enforced_by_the_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.create(reporter=self.alice, reason="spam")  # aucune cible
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.create(reporter=self.alice, reason="spam", entry=self.entry, profile_user=self.bob)  # deux cibles

    def test_uniqueness_per_reporter_and_target(self):
        Report.objects.create(reporter=self.alice, reason="spam", entry=self.entry)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.create(reporter=self.alice, reason="hate", entry=self.entry)
        Report.objects.create(reporter=self.bob, reason="spam", entry=self.entry)  # un autre membre peut signaler

    def test_target_label(self):
        self.assertIn("bob", Report.objects.create(reporter=self.alice, reason="spam", entry=self.entry).target_label)
        self.assertIn("bob", Report.objects.create(reporter=self.alice, reason="spam", profile_user=self.bob).target_label)

    def test_deleting_the_reported_entry_removes_the_report(self):
        Report.objects.create(reporter=self.alice, reason="spam", entry=self.entry)
        self.entry.delete()
        self.assertEqual(Report.objects.count(), 0)


class ReportAdminTests(ReportBase):
    def test_admin_actions_mark_reports(self):
        admin_user = User.objects.create_superuser("admin", "admin@example.com", "mot-de-passe-solide-42")
        report = Report.objects.create(reporter=self.alice, reason="spam", entry=self.entry)
        self.client.force_login(admin_user)
        url = reverse("admin:social_report_changelist")
        self.assertContains(self.client.get(url), "Avis de bob")
        self.client.post(url, {"action": "mark_handled", "_selected_action": [report.pk]})
        report.refresh_from_db()
        self.assertEqual(report.status, "handled")
        self.assertIsNotNone(report.handled_at)
