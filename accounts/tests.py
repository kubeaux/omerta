from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import InviteCode, User


def make_user(username="alice", password="mot-de-passe-solide-42", **extra):
    return User.objects.create_user(username=username, email=f"{username}@example.com", password=password, **extra)


class InviteCodeTests(TestCase):
    def test_consume_valid_code_once(self):
        invite = InviteCode.objects.create(code="abc", max_uses=1)
        self.assertTrue(InviteCode.consume("abc"))
        self.assertFalse(InviteCode.consume("abc"))
        invite.refresh_from_db()
        self.assertEqual(invite.used_count, 1)

    def test_multi_use_code(self):
        InviteCode.objects.create(code="promo", max_uses=2)
        self.assertTrue(InviteCode.consume("promo"))
        self.assertTrue(InviteCode.consume("promo"))
        self.assertFalse(InviteCode.consume("promo"))

    def test_expired_code_is_refused(self):
        invite = InviteCode.objects.create(code="old", expires_at=timezone.now() - timedelta(minutes=1))
        self.assertFalse(invite.is_usable())
        self.assertFalse(InviteCode.consume("old"))

    def test_unknown_code_is_refused(self):
        self.assertFalse(InviteCode.consume("nope"))

    def test_generated_codes_are_unique_and_long_enough(self):
        codes = {InviteCode.objects.create().code for _ in range(5)}
        self.assertEqual(len(codes), 5)
        self.assertTrue(all(len(c) >= 8 for c in codes))


class SignupTests(TestCase):
    def data(self, **extra):
        base = {
            "username": "nouveau",
            "email": "Nouveau@Example.com",
            "password1": "mot-de-passe-solide-42",
            "password2": "mot-de-passe-solide-42",
            "invite_code": "abc",
            "age_ok": "on",
        }
        base.update(extra)
        return base

    def setUp(self):
        InviteCode.objects.create(code="abc", max_uses=1)

    def test_signup_with_valid_code_creates_user_and_logs_in(self):
        response = self.client.post(reverse("signup"), self.data())
        self.assertRedirects(response, reverse("feed"))
        user = User.objects.get(username="nouveau")
        self.assertEqual(user.email, "nouveau@example.com")
        self.assertEqual(InviteCode.objects.get(code="abc").used_count, 1)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_invalid_code_creates_nothing(self):
        response = self.client.post(reverse("signup"), self.data(invite_code="faux"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="nouveau").exists())

    def test_used_code_cannot_be_reused(self):
        self.client.post(reverse("signup"), self.data())
        self.client.post(reverse("logout"))
        response = self.client.post(reverse("signup"), self.data(username="autre", email="autre@example.com"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="autre").exists())

    def test_age_confirmation_is_required(self):
        response = self.client.post(reverse("signup"), self.data(age_ok=""))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="nouveau").exists())
        self.assertEqual(InviteCode.objects.get(code="abc").used_count, 0)

    def test_email_must_be_unique_ignoring_case(self):
        make_user("deja")
        User.objects.filter(username="deja").update(email="nouveau@example.com")
        response = self.client.post(reverse("signup"), self.data())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="nouveau").exists())
        self.assertEqual(InviteCode.objects.get(code="abc").used_count, 0)

    def test_failed_signup_does_not_burn_the_code(self):
        self.client.post(reverse("signup"), self.data(password2="different"))
        self.assertEqual(InviteCode.objects.get(code="abc").used_count, 0)

    def test_signup_page_shows_min_age(self):
        with self.settings(MIN_AGE=16):
            self.assertContains(self.client.get(reverse("signup")), "16 ans ou plus")


class AccessControlTests(TestCase):
    def test_public_pages_are_open(self):
        for name in ["home", "privacy", "legal", "login", "signup", "thanks"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_private_pages_redirect_anonymous_to_login(self):
        for url in [reverse("me"), reverse("profile_edit"), reverse("profile", args=["alice"])]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response.url.startswith(reverse("login") + "?next="), url)

    def test_unknown_url_is_a_404_not_a_redirect(self):
        self.assertEqual(self.client.get("/n-importe-quoi/").status_code, 404)

    def test_logged_in_home_goes_to_feed(self):
        self.client.force_login(make_user())
        self.assertRedirects(self.client.get(reverse("home")), reverse("feed"))
        self.assertRedirects(self.client.get(reverse("me")), reverse("profile", args=["alice"]))


class LoginTests(TestCase):
    def test_login_and_logout(self):
        make_user()
        response = self.client.post(reverse("login"), {"username": "alice", "password": "mot-de-passe-solide-42"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)
        self.client.post(reverse("logout"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_wrong_password(self):
        make_user()
        response = self.client.post(reverse("login"), {"username": "alice", "password": "faux"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)


class ProfileTests(TestCase):
    def setUp(self):
        self.alice = make_user("alice", promo="Promo 2", bio="Je regarde trop de films.")
        self.bob = make_user("bob")
        self.client.force_login(self.alice)

    def test_profile_page(self):
        response = self.client.get(reverse("profile", args=["alice"]))
        self.assertContains(response, "Promo 2")
        self.assertContains(response, "Modifier mon profil")

    def test_other_profile_has_no_edit_button(self):
        response = self.client.get(reverse("profile", args=["bob"]))
        self.assertNotContains(response, "Modifier mon profil")

    def test_unknown_or_inactive_profile_is_404(self):
        self.assertEqual(self.client.get(reverse("profile", args=["fantome"])).status_code, 404)
        User.objects.filter(username="bob").update(is_active=False)
        self.assertEqual(self.client.get(reverse("profile", args=["bob"])).status_code, 404)

    def test_edit_only_changes_own_profile(self):
        self.client.post(reverse("profile_edit"), {"bio": "Nouvelle bio", "promo": "Promo 3"})
        self.alice.refresh_from_db()
        self.bob.refresh_from_db()
        self.assertEqual((self.alice.bio, self.alice.promo), ("Nouvelle bio", "Promo 3"))
        self.assertEqual(self.bob.bio, "")

    def test_bio_is_escaped(self):
        self.client.post(reverse("profile_edit"), {"bio": "<script>alert(1)</script>", "promo": ""})
        response = self.client.get(reverse("profile", args=["alice"]))
        self.assertNotContains(response, "<script>alert(1)</script>")
