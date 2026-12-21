from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import Film
from journal.models import LogEntry

from .models import Follow
from .services import feed_entries, film_social_context


def user(name, **extra):
    return User.objects.create_user(name, f"{name}@example.com", "mot-de-passe-solide-42", **extra)


class Base(TestCase):
    def setUp(self):
        self.alice = user("alice", promo="Promo 2")
        self.bob = user("bob", promo="promo 2")  # même promo, casse différente
        self.carol = user("carol", promo="Promo 3")
        self.film = Film.objects.create(tmdb_id=1, title="Le Film Test", year=1999)
        self.client.force_login(self.alice)


class FollowModelTests(Base):
    def test_unique_pair(self):
        Follow.objects.create(follower=self.alice, followed=self.bob)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Follow.objects.create(follower=self.alice, followed=self.bob)

    def test_no_self_follow_in_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Follow.objects.create(follower=self.alice, followed=self.alice)

    def test_follow_is_directional(self):
        Follow.objects.create(follower=self.alice, followed=self.bob)
        self.assertFalse(Follow.objects.filter(follower=self.bob, followed=self.alice).exists())


class FollowViewTests(Base):
    def test_toggle_follow_and_unfollow(self):
        url = reverse("follow_toggle", args=["bob"])
        response = self.client.post(url)
        self.assertRedirects(response, reverse("profile", args=["bob"]))
        self.assertTrue(Follow.objects.filter(follower=self.alice, followed=self.bob).exists())
        self.client.post(url)
        self.assertFalse(Follow.objects.filter(follower=self.alice, followed=self.bob).exists())

    def test_cannot_follow_yourself(self):
        self.client.post(reverse("follow_toggle", args=["alice"]))
        self.assertEqual(Follow.objects.count(), 0)

    def test_follow_requires_post(self):
        self.assertEqual(self.client.get(reverse("follow_toggle", args=["bob"])).status_code, 405)

    def test_follow_unknown_or_inactive_user_is_404(self):
        self.assertEqual(self.client.post(reverse("follow_toggle", args=["fantome"])).status_code, 404)
        User.objects.filter(username="bob").update(is_active=False)
        self.assertEqual(self.client.post(reverse("follow_toggle", args=["bob"])).status_code, 404)

    def test_followers_and_following_lists(self):
        Follow.objects.create(follower=self.alice, followed=self.bob)
        Follow.objects.create(follower=self.carol, followed=self.bob)
        followers = self.client.get(reverse("followers", args=["bob"]))
        self.assertEqual({u.username for u in followers.context["page"]}, {"alice", "carol"})
        following = self.client.get(reverse("following", args=["alice"]))
        self.assertEqual({u.username for u in following.context["page"]}, {"bob"})
        self.assertEqual(list(self.client.get(reverse("following", args=["bob"])).context["page"]), [])

    def test_profile_shows_follow_state_and_counts(self):
        Follow.objects.create(follower=self.alice, followed=self.bob)
        response = self.client.get(reverse("profile", args=["bob"]))
        self.assertTrue(response.context["is_following"])
        self.assertEqual(response.context["followers_count"], 1)
        self.assertContains(response, "Ne plus suivre")
        own = self.client.get(reverse("profile", args=["alice"]))
        self.assertNotContains(own, "Ne plus suivre")


class FeedTests(Base):
    def test_feed_contains_own_and_followed_entries_only(self):
        Follow.objects.create(follower=self.alice, followed=self.bob)
        mine = LogEntry.objects.create(user=self.alice, film=self.film, review="à moi")
        bobs = LogEntry.objects.create(user=self.bob, film=self.film, review="à bob")
        LogEntry.objects.create(user=self.carol, film=self.film, review="à carol")
        entries = set(feed_entries(self.alice))
        self.assertEqual(entries, {mine, bobs})

    def test_feed_hides_deactivated_users(self):
        Follow.objects.create(follower=self.alice, followed=self.bob)
        LogEntry.objects.create(user=self.bob, film=self.film, review="à bob")
        User.objects.filter(username="bob").update(is_active=False)
        self.assertEqual(list(feed_entries(self.alice)), [])

    def test_feed_page_and_empty_state(self):
        response = self.client.get(reverse("feed"))
        self.assertContains(response, "Ton fil est vide")
        LogEntry.objects.create(user=self.alice, film=self.film, rating=Decimal("4.0"), review="Super")
        self.assertContains(self.client.get(reverse("feed")), "Super")

    def test_feed_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("feed")).status_code, 302)

    def test_feed_pagination(self):
        LogEntry.objects.bulk_create([LogEntry(user=self.alice, film=self.film) for _ in range(25)])
        self.assertEqual(len(self.client.get(reverse("feed")).context["page"]), 20)
        self.assertEqual(len(self.client.get(reverse("feed"), {"page": 2}).context["page"]), 5)

    def test_feed_puts_undated_entries_after_dated_ones_even_if_newer(self):
        # (b) tri NULLS LAST dans le Fil : un « vu » sans date, créé après, ne passe pas devant
        Follow.objects.create(follower=self.alice, followed=self.bob)
        dated = LogEntry.objects.create(user=self.bob, film=self.film, watched_on="2024-01-01", review="daté")
        older = LogEntry.objects.create(user=self.alice, film=self.film, watched_on="2020-01-01", review="vieux")
        undated = LogEntry.objects.create(user=self.bob, film=self.film, watched_on=None, review="sans date")
        self.assertEqual(list(feed_entries(self.alice)), [dated, older, undated])
        response = self.client.get(reverse("feed"))
        self.assertEqual(list(response.context["page"]), [dated, older, undated])
        self.assertContains(response, "date non renseignée", count=1)

    def test_entry_detail_of_an_undated_entry(self):
        entry = LogEntry.objects.create(user=self.bob, film=self.film, watched_on=None, review="sans date")
        response = self.client.get(reverse("interactions:entry_detail", args=[entry.pk]))
        self.assertContains(response, "date non renseignée")
        self.assertNotContains(response, "vu le")
        dated = LogEntry.objects.create(user=self.bob, film=self.film, watched_on="2024-01-02")
        self.assertContains(self.client.get(reverse("interactions:entry_detail", args=[dated.pk])), "vu le 02/01/2024")

    def test_feed_does_not_run_one_query_per_entry(self):
        LogEntry.objects.bulk_create([LogEntry(user=self.bob, film=self.film) for _ in range(10)])
        Follow.objects.create(follower=self.alice, followed=self.bob)
        with self.assertNumQueries(5):  # session, utilisateur, comptage feed, notifs non lues, page : constant, pas de N+1
            self.client.get(reverse("feed"))


class MembersTests(Base):
    def test_members_excludes_self_and_inactive(self):
        User.objects.filter(username="carol").update(is_active=False)
        names = [u.username for u in self.client.get(reverse("members")).context["page"]]
        self.assertEqual(names, ["bob"])

    def test_members_search_on_name_and_promo(self):
        by_promo = self.client.get(reverse("members"), {"q": "promo 3"}).context["page"]
        self.assertEqual([u.username for u in by_promo], ["carol"])
        by_name = self.client.get(reverse("members"), {"q": "BO"}).context["page"]
        self.assertEqual([u.username for u in by_name], ["bob"])

    def test_members_shows_follow_state(self):
        Follow.objects.create(follower=self.alice, followed=self.bob)
        flags = {u.username: u.is_followed for u in self.client.get(reverse("members")).context["page"]}
        self.assertEqual(flags, {"bob": True, "carol": False})


class FilmSocialTests(Base):
    def test_promo_stats_are_case_insensitive_and_include_everyone_in_promo(self):
        LogEntry.objects.create(user=self.alice, film=self.film, rating=Decimal("5.0"))
        LogEntry.objects.create(user=self.bob, film=self.film, rating=Decimal("3.0"))
        LogEntry.objects.create(user=self.carol, film=self.film, rating=Decimal("1.0"))  # autre promo
        context = film_social_context(self.alice, self.film)
        self.assertEqual(context["promo_stats"]["members_count"], 2)
        self.assertEqual(context["promo_stats"]["average"], Decimal("4.0"))

    def test_no_promo_means_no_promo_block(self):
        self.alice.promo = ""
        self.alice.save()
        context = film_social_context(self.alice, self.film)
        self.assertIsNone(context["promo_stats"])
        response = self.client.get(reverse("film_detail", args=[self.film.pk]))
        self.assertContains(response, "Renseigne ta promo")

    def test_members_count_counts_people_not_entries(self):
        LogEntry.objects.create(user=self.bob, film=self.film)
        LogEntry.objects.create(user=self.bob, film=self.film)
        self.assertEqual(film_social_context(self.alice, self.film)["promo_stats"]["members_count"], 1)

    def test_friends_and_reviews_sections_exclude_self(self):
        Follow.objects.create(follower=self.alice, followed=self.bob)
        LogEntry.objects.create(user=self.alice, film=self.film, review="mon avis")
        bob_entry = LogEntry.objects.create(user=self.bob, film=self.film, review="avis de bob")
        carol_entry = LogEntry.objects.create(user=self.carol, film=self.film, review="avis de carol")
        LogEntry.objects.create(user=self.carol, film=self.film, review="")  # sans texte : pas dans « avis »
        context = film_social_context(self.alice, self.film)
        self.assertEqual(list(context["friends_entries"]), [bob_entry])
        self.assertEqual(set(context["network_reviews"]), {bob_entry, carol_entry})

    def test_film_page_renders_network_blocks(self):
        LogEntry.objects.create(user=self.bob, film=self.film, rating=Decimal("4.5"), review="Magnifique")
        response = self.client.get(reverse("film_detail", args=[self.film.pk]))
        self.assertContains(response, "Ce qu'en pense ta promo")
        self.assertContains(response, "Avis des membres")
        self.assertContains(response, "Magnifique")

    def test_deactivated_member_reviews_are_hidden(self):
        LogEntry.objects.create(user=self.carol, film=self.film, review="avis fantôme")
        User.objects.filter(username="carol").update(is_active=False)
        self.assertEqual(list(film_social_context(self.alice, self.film)["network_reviews"]), [])
