from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from waitlist.models import Signup


class Command(BaseCommand):
    help = "Supprime les inscriptions de plus de 12 mois (promesse de la page confidentialité)."

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=365)
        deleted, _ = Signup.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(f"{deleted} inscription(s) supprimée(s)")