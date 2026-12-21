from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F
from django.utils import timezone

MIN_RATING = Decimal("0.5")
MAX_RATING = Decimal("5")


def validate_half_step(value):
    if value is None:
        return
    if value < MIN_RATING or value > MAX_RATING or (value * 2) % 1 != 0:
        raise ValidationError("La note doit être entre 0,5 et 5, par demi-points.")


def today():
    return timezone.localdate()


# Du plus récent au plus ancien ; les passages sans date (NULL) en dernier. Sans `nulls_last`,
# PostgreSQL place les NULL en premier dans un tri décroissant.
ENTRY_ORDERING = (F("watched_on").desc(nulls_last=True), "-created_at")


class LogEntry(models.Model):
    """Un « j'ai vu » : un passage devant un film (on peut revoir un film plusieurs fois)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="log_entries")
    film = models.ForeignKey("catalog.Film", on_delete=models.PROTECT, related_name="log_entries")
    # Facultative : un film peut être « vu » sans qu'on sache quand (imports Letterboxd watched/ratings).
    watched_on = models.DateField("vu le", null=True, blank=True, default=today)
    rating = models.DecimalField(
        "note", max_digits=2, decimal_places=1, null=True, blank=True, validators=[validate_half_step]
    )
    review = models.TextField("avis", blank=True)
    rewatch = models.BooleanField("déjà vu avant", default=False)
    liked = models.BooleanField("coup de cœur", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ENTRY_ORDERING
        verbose_name = "passage"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__isnull=True) | models.Q(rating__gte=MIN_RATING, rating__lte=MAX_RATING),
                name="logentry_rating_between_half_and_five",
            ),
        ]
        indexes = [
            models.Index("user", F("watched_on").desc(nulls_last=True), name="logentry_user_watched_idx"),
            models.Index(fields=["film", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.user} · {self.film} · {self.watched_on or 'date non renseignée'}"


class WatchlistItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="watchlist_items")
    film = models.ForeignKey("catalog.Film", on_delete=models.CASCADE, related_name="watchlist_items")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-added_at"]
        verbose_name = "film à voir"
        verbose_name_plural = "films à voir"
        constraints = [models.UniqueConstraint(fields=["user", "film"], name="uniq_watchlist_user_film")]

    def __str__(self):
        return f"{self.user} → {self.film}"
