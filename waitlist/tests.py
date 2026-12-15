from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Signup


class SignupTests(TestCase):
    data = {
        "email": "Ami@Example.com",
        "status": "student",
        "promo": "Promo 2",
        "age_ok": "on",
        "consent": "on",
    }

    def test_pages_load(self):
        for name in ["home", "thanks", "privacy", "legal"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_signup_is_saved_once(self):
        for _ in range(2):
            response = self.client.post(reverse("home"), self.data)
            self.assertRedirects(response, reverse("thanks"))
        signup = Signup.objects.get()
        self.assertEqual(signup.email, "ami@example.com")
        self.assertEqual(signup.status, "student")
        self.assertEqual(signup.promo, "Promo 2")

    def test_consent_is_required(self):
        data = {**self.data, "consent": ""}
        self.assertEqual(self.client.post(reverse("home"), data).status_code, 200)
        self.assertEqual(Signup.objects.count(), 0)

    def test_age_confirmation_is_required(self):
        data = {**self.data, "age_ok": ""}
        self.assertEqual(self.client.post(reverse("home"), data).status_code, 200)
        self.assertEqual(Signup.objects.count(), 0)

    def test_promo_is_optional(self):
        data = {**self.data, "promo": ""}
        self.assertRedirects(self.client.post(reverse("home"), data), reverse("thanks"))
        self.assertEqual(Signup.objects.get().promo, "")


class PurgeTests(TestCase):
    def test_old_signups_are_purged(self):
        old = Signup.objects.create(email="vieux@example.com", status="student")
        Signup.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=366))
        Signup.objects.create(email="neuf@example.com", status="student")
        call_command("purge_signups")
        self.assertEqual(list(Signup.objects.values_list("email", flat=True)), ["neuf@example.com"])
