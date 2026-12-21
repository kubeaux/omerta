from django.conf import settings
from django.db import models


class ImportJob(models.Model):
    class Kind(models.TextChoices):
        DIARY = "diary", "Journal, notes et avis"
        WATCHED = "watched", "Films vus (watched.csv, ratings.csv)"
        WATCHLIST = "watchlist", "Liste « à voir »"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="import_jobs")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    filename = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "import"

    def __str__(self):
        return f"Import {self.pk} de {self.user}"

    def counts(self):
        data = {status: 0 for status, _ in ImportRow.Status.choices}
        for row in self.rows.values("status").annotate(n=models.Count("id")):
            data[row["status"]] = row["n"]
        data["total"] = sum(data.values())
        data["done"] = data["total"] - data[ImportRow.Status.PENDING]
        return data


class ImportRow(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "À traiter"
        IMPORTED = "imported", "Importé"
        DUPLICATE = "duplicate", "Déjà présent"
        UNMATCHED = "unmatched", "Film introuvable"
        ERROR = "error", "Erreur"

    job = models.ForeignKey(ImportJob, on_delete=models.CASCADE, related_name="rows")
    line = models.PositiveIntegerField()
    title = models.CharField(max_length=300)
    year = models.PositiveSmallIntegerField(null=True, blank=True)
    tmdb_id = models.PositiveIntegerField(null=True, blank=True)
    rating = models.DecimalField(max_digits=2, decimal_places=1, null=True, blank=True)
    watched_on = models.DateField(null=True, blank=True)
    review = models.TextField(blank=True)
    rewatch = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    message = models.CharField(max_length=200, blank=True)
    film = models.ForeignKey("catalog.Film", null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["line"]
        indexes = [models.Index(fields=["job", "status"])]

    def __str__(self):
        return f"{self.title} ({self.year})" if self.year else self.title
