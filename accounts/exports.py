from django.db.models import F
from django.utils import timezone


def build_user_export(user):
    """Toutes les données d'un membre, pour son droit d'accès et de portabilité (RGPD).

    Ne contient ni mot de passe ni donnée d'autres membres, à part leurs pseudonymes
    (qui suivent / sont suivis).
    """
    entries = user.log_entries.select_related("film").order_by(F("watched_on").asc(nulls_last=True), "created_at")
    return {
        "exported_at": timezone.now().isoformat(),
        "account": {
            "username": user.username,
            "email": user.email,
            "bio": user.bio,
            "promo": user.promo,
            "campus": user.campus,
            "track": user.track,
            "year_level": user.year_level,
            "showreel_url": user.showreel_url,
            "available_for_scenes": user.available_for_scenes,
            "available_for_shoots": user.available_for_shoots,
            "date_joined": user.date_joined.isoformat(),
            "last_login": user.last_login.isoformat() if user.last_login else None,
        },
        "journal": [
            {
                "film": entry.film.title,
                "film_year": entry.film.year,
                "tmdb_id": entry.film.tmdb_id,
                "watched_on": entry.watched_on.isoformat() if entry.watched_on else None,
                "rating": str(entry.rating) if entry.rating is not None else None,
                "review": entry.review,
                "rewatch": entry.rewatch,
                "liked": entry.liked,
                "created_at": entry.created_at.isoformat(),
            }
            for entry in entries
        ],
        "watchlist": [
            {"film": item.film.title, "film_year": item.film.year, "tmdb_id": item.film.tmdb_id, "added_at": item.added_at.isoformat()}
            for item in user.watchlist_items.select_related("film")
        ],
        "following": sorted(f.followed.username for f in user.following_set.select_related("followed")),
        "followers": sorted(f.follower.username for f in user.follower_set.select_related("follower")),
        "reports_made": [
            {
                "target": report.target_label,
                "reason": report.get_reason_display(),
                "details": report.details,
                "status": report.get_status_display(),
                "created_at": report.created_at.isoformat(),
            }
            for report in user.reports_made.select_related(
                "entry__user",
                "entry__film",
                "profile_user",
                "call",
                "call_reply__author",
                "call_reply__call",
                "entry_comment__author",
                "work",
            )
        ],
        "import_history": [
            {"filename": job.filename, "kind": job.get_kind_display(), "created_at": job.created_at.isoformat()}
            for job in user.import_jobs.all()
        ],
    }
