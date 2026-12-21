from django.db.models import Avg, Count, Q

from journal.models import ENTRY_ORDERING, LogEntry

from .models import Follow

LIST_LIMIT = 20


def following_ids(user):
    return Follow.objects.filter(follower=user).values("followed")


def feed_entries(user):
    """Passages de l'utilisateur et des membres qu'il suit, du plus récent au plus ancien."""
    return LogEntry.objects.filter(
        Q(user=user) | Q(user__in=following_ids(user)), user__is_active=True
    ).select_related("user", "film").order_by(*ENTRY_ORDERING)


def film_social_context(user, film):
    """Ce que le réseau pense d'un film, vu par `user` (sans ses propres passages)."""
    others = LogEntry.objects.filter(film=film, user__is_active=True).exclude(user=user).select_related("user")
    promo = user.promo.strip()
    promo_stats = None
    if promo:
        promo_stats = LogEntry.objects.filter(
            film=film, user__is_active=True, user__promo__iexact=promo
        ).aggregate(average=Avg("rating"), ratings_count=Count("rating"), members_count=Count("user", distinct=True))
    return {
        "friends_entries": others.filter(user__in=following_ids(user))[:LIST_LIMIT],
        "network_reviews": others.exclude(review="")[:LIST_LIMIT],
        "promo": promo,
        "promo_stats": promo_stats,
    }
