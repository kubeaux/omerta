from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from letterboxd.models import ImportJob

RETENTION_DAYS = 30


class Command(BaseCommand):
    help = f"Supprime les imports vieux de plus de {RETENTION_DAYS} jours (les passages importés sont conservés)."

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=RETENTION_DAYS)
        deleted, _ = ImportJob.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(f"{deleted} élément(s) d'import supprimé(s)")
