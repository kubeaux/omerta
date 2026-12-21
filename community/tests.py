from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import InviteCode, User
from catalog.models import Film
from journal.models import LogEntry
from notifications.models import Notification
from social.models import EntryComment, EntryLike, Report

from .models import Call, Event, EventRSVP, Group, Work


class CommunityWorkflowTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice", password="pw", campus="paris", track="theatre")
        self.bob = User.objects.create_user(username="bob", password="pw", campus="paris", track="cinema")

    def test_healthz_is_public(self):
        res = self.client.get(reverse("healthz"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.content, b"ok")

    def test_call_create_reply_notifies_author_and_toggle_permission(self):
        self.client.force_login(self.alice)
        res = self.client.post(
            reverse("community:call_create"),
            {"category": "partner", "title": "Scène Tchékhov", "body": "Ce soir 19h", "campus": "paris"},
        )
        self.assertEqual(res.status_code, 302)
        call = Call.objects.get()

        # Bob ne peut pas clôturer l'annonce d'Alice
        self.client.force_login(self.bob)
        res = self.client.post(reverse("community:call_toggle_open", args=[call.pk]))
        self.assertEqual(res.status_code, 404)

        # Bob répond -> Alice notifiée
        self.client.post(reverse("community:call_reply", args=[call.pk]), {"body": "Dispo !"})
        self.assertEqual(Notification.objects.filter(recipient=self.alice, kind=Notification.Kind.CALL_REPLY).count(), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.bob).count(), 0)

        # Alice clôture son annonce
        self.client.force_login(self.alice)
        self.client.post(reverse("community:call_toggle_open", args=[call.pk]))
        call.refresh_from_db()
        self.assertFalse(call.is_open)

    def test_event_rsvp_htmx_toggle(self):
        event = Event.objects.create(
            title="Représentation",
            starts_at=timezone.now() + timezone.timedelta(days=2),
            venue="Salle 3",
            created_by=self.alice,
        )
        self.client.force_login(self.bob)
        res = self.client.post(
            reverse("community:event_rsvp", args=[event.pk]),
            {"status": "going"},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(EventRSVP.objects.count(), 1)
        # Re-clic = retrait
        self.client.post(
            reverse("community:event_rsvp", args=[event.pk]),
            {"status": "going"},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(EventRSVP.objects.count(), 0)

    def test_group_create_and_private_access(self):
        self.client.force_login(self.alice)
        self.client.post(
            reverse("community:group_create"),
            {"name": "Promo Jeudi", "kind": "promo", "campus": "paris", "is_private": True},
        )
        group = Group.objects.get()
        self.assertTrue(group.memberships.filter(user=self.alice, role="mod").exists())
        self.client.force_login(self.bob)
        self.client.post(reverse("community:group_toggle", args=[group.slug]))
        self.assertFalse(group.memberships.filter(user=self.bob).exists())

    def test_work_credit_notifies_user_and_report_dedup(self):
        self.client.force_login(self.alice)
        self.client.post(reverse("community:work_create"), {"kind": "play", "title": "La Mouette"})
        work = Work.objects.get()
        self.client.post(
            reverse("community:work_add_credit", args=[work.slug]),
            {"user": self.bob.pk, "role": "Interprète", "character_name": "Treplev"},
        )
        self.assertEqual(Notification.objects.filter(recipient=self.bob, kind=Notification.Kind.CREDIT_TAG).count(), 1)
        # Double signalement ne crash pas
        url = reverse("community:report_target", args=["work", work.pk])
        self.client.post(url, {"reason": "spam", "details": "test"})
        self.client.post(url, {"reason": "spam", "details": "test 2"})
        self.assertEqual(Report.objects.filter(work=work, reporter=self.alice).count(), 1)

    def test_invite_quota_capped_at_three(self):
        self.client.force_login(self.alice)
        for i in range(4):
            self.client.post(reverse("community:invite_create"), {"note": f"Ami {i}"})
        self.assertEqual(InviteCode.objects.filter(created_by=self.alice).count(), 3)

    def test_entry_like_and_comment_notify_author(self):
        film = Film.objects.create(tmdb_id=999001, title="Test Film", year=2025)
        entry = LogEntry.objects.create(user=self.alice, film=film, review="Super jeu")
        self.client.force_login(self.bob)
        self.client.post(reverse("interactions:entry_like_toggle", args=[entry.pk]), HTTP_HX_REQUEST="true")
        self.assertTrue(EntryLike.objects.filter(entry=entry, user=self.bob).exists())
        self.client.post(reverse("interactions:entry_comment_create", args=[entry.pk]), {"body": "D'accord !"})
        self.assertTrue(EntryComment.objects.filter(entry=entry, author=self.bob).exists())
        self.assertEqual(Notification.objects.filter(recipient=self.alice).count(), 2)
