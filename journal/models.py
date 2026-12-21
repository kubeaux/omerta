from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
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


class LogEntry(models.Model):
    """Un « j'ai vu » : un passage devant un film (on peut revoir un film plusieurs fois)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="log_entries")
    film = models.ForeignKey("catalog.Film", on_delete=models.PROTECT, related_name="log_entries")
    watched_on = models.DateField("vu le", default=today)
    rating = models.DecimalField(
        "note", max_digits=2, decimal_places=1, null=True, blank=True, validators=[validate_half_step]
    )
    review = models.TextField("avis", blank=True)
    rewatch = models.BooleanField("déjà vu avant", default=False)
    liked = models.BooleanField("coup de cœur", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-watched_on", "-created_at"]
        verbose_name = "passage"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__isnull=True) | models.Q(rating__gte=MIN_RATING, rating__lte=MAX_RATING),
                name="logentry_rating_between_half_and_five",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "-watched_on"]),
            models.Index(fields=["film", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.user} · {self.film} · {self.watched_on}"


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
