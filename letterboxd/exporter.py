import csv

from django.db.models import F
from django.http import HttpResponse
from django.utils import timezone

HEADER = ["tmdbID", "Title", "Year", "Rating", "WatchedDate", "Rewatch", "Review"]


def journal_csv_response(user):
    """CSV du journal de `user` : un passage par ligne, dates au format AAAA-MM-JJ, UTF-8."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    filename = f"omerta-journal-{timezone.localdate().isoformat()}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(HEADER)
    entries = user.log_entries.select_related("film").order_by(F("watched_on").asc(nulls_last=True), "created_at")
    for entry in entries.iterator():
        writer.writerow(
            [
                entry.film.tmdb_id,
                entry.film.title,
                entry.film.year or "",
                entry.rating if entry.rating is not None else "",
                entry.watched_on.isoformat() if entry.watched_on else "",
                "true" if entry.rewatch else "false",
                entry.review,
            ]
        )
    return response
