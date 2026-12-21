from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import Film
from community.models import Work

from .models import CuratedList


class ListTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice", password="pw")
        self.bob = User.objects.create_user(username="bob", password="pw")
        self.film = Film.objects.create(tmdb_id=888001, title="Film A", year=2024)
        self.work = Work.objects.create(kind="play", title="Pièce B", slug="piece-b")

    def test_create_mixed_list_and_enforce_xor_and_collab(self):
        self.client.force_login(self.alice)
        self.client.post(
            reverse("lists:create"),
            {"title": "Monologues", "is_public": True, "is_collaborative": False},
        )
        curated = CuratedList.objects.get()
        add_url = reverse("lists:item_add", args=[self.alice.username, curated.slug])

        # Les deux en même temps -> rejeté
        self.client.post(add_url, {"film": self.film.pk, "work": self.work.pk})
        self.assertEqual(curated.items.count(), 0)

        # Film puis scène -> acceptés
        self.client.post(add_url, {"film": self.film.pk, "note": "Scène d'ouverture"})
        self.client.post(add_url, {"work": self.work.pk, "note": "Acte II"})
        self.assertEqual(curated.items.count(), 2)

        # Bob bloqué tant que non collaborative
        self.client.force_login(self.bob)
        self.client.post(add_url, {"film": self.film.pk})
        self.assertEqual(curated.items.count(), 2)
