from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import Notification


class NotificationTests(TestCase):
    def test_badge_and_mark_all_read(self):
        alice = User.objects.create_user(username="alice", password="pw")
        bob = User.objects.create_user(username="bob", password="pw")
        Notification.objects.create(recipient=alice, actor=bob, kind="follow", target_url="/", message="Test")
        self.client.force_login(alice)
        res = self.client.get(reverse("notifications:badge"))
        self.assertContains(res, "1")
        self.client.post(reverse("notifications:mark_all_read"))
        self.assertEqual(Notification.objects.filter(recipient=alice, is_read=False).count(), 0)
