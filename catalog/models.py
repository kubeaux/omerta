from django.db import models

TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"


def poster_url(poster_path, size="w342"):
    return f"{TMDB_IMAGE_BASE}/{size}{poster_path}" if poster_path else ""


class Film(models.Model):
    tmdb_id = models.PositiveIntegerField("identifiant TMDB", unique=True)
    title = models.CharField("titre", max_length=300)
    original_title = models.CharField("titre original", max_length=300, blank=True)
    year = models.PositiveSmallIntegerField("année", null=True, blank=True)
    poster_path = models.CharField("affiche (chemin TMDB)", max_length=200, blank=True)
    overview = models.TextField("synopsis", blank=True)
    fetched_at = models.DateTimeField("mis à jour le", auto_now=True)

    class Meta:
        ordering = ["title", "year"]

    def __str__(self):
        return f"{self.title} ({self.year})" if self.year else self.title

    def poster_url(self, size="w342"):
        return poster_url(self.poster_path, size)
