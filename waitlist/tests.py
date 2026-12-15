from django.test import TestCase
from django.urls import reverse

from .models import Signup

from datetime import timedelta
from django.core.management import call_command
from django.utils import timezone

class SignupTests(TestCase):
    data = {"email": "Ami@Example.com", "card": "ugc", "city": "Paris", "consent": "on"}

    def test_pages_load(self):
        for name in ["home", "thanks", "privacy", "legal"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_signup_is_saved_once(self):
        for _ in range(2):
            response = self.client.post(reverse("home"), self.data)
            self.assertRedirects(response, reverse("thanks"))
        self.assertEqual(Signup.objects.get().email, "ami@example.com")

    def test_consent_is_required(self):
        data = {**self.data, "consent": ""}
        self.assertEqual(self.client.post(reverse("home"), data).status_code, 200)
        self.assertEqual(Signup.objects.count(), 0)

class PurgeTests(TestCase):
    def test_old_signups_are_purged(self):
        old = Signup.objects.create(email="vieux@example.com", card="ugc")
        Signup.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=366))
        Signup.objects.create(email="neuf@example.com", card="ugc")
        call_command("purge_signups")
        self.assertEqual(list(Signup.objects.values_list("email", flat=True)), ["neuf@example.com"])