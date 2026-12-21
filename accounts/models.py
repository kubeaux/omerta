import secrets

from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.db.models import F
from django.utils import timezone


class User(AbstractUser):
    class Campus(models.TextChoices):
        PARIS = "paris", "Paris"
        BORDEAUX = "bordeaux", "Bordeaux"
        LYON = "lyon", "Lyon"
        MONTPELLIER = "montpellier", "Montpellier"
        BRUXELLES = "bruxelles", "Bruxelles"
        AUTRE = "autre", "Autre / Externe"

    class Track(models.TextChoices):
        THEATRE = "theatre", "Théâtre"
        CINEMA = "cinema", "Cinéma"
        MUSICAL = "musical", "Comédie musicale"
        CLASSE_LIBRE = "classe_libre", "Classe Libre"
        PRO = "pro", "Alumni / Pro"
        SPECTATEUR = "spectateur", "Spectateur"

    bio = models.CharField("présentation", max_length=300, blank=True)
    promo = models.CharField("promo ou classe", max_length=80, blank=True)
    avatar = models.ImageField("photo", upload_to="avatars/%Y/%m/", blank=True)
    campus = models.CharField("campus", max_length=20, choices=Campus.choices, blank=True)
    track = models.CharField("cursus", max_length=20, choices=Track.choices, blank=True)
    year_level = models.CharField("année", max_length=20, blank=True)
    showreel_url = models.URLField("bande démo", blank=True)
    available_for_scenes = models.BooleanField("dispo pour répliques / scènes", default=False)
    available_for_shoots = models.BooleanField("dispo pour tournages", default=False)
    is_verified_student = models.BooleanField("élève vérifié", default=False)
    invited_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="invited_users"
    )

    def __str__(self):
        return self.username


def generate_invite_code():
    return secrets.token_urlsafe(8)


class InviteCode(models.Model):
    code = models.CharField("code", max_length=40, unique=True, default=generate_invite_code)
    max_uses = models.PositiveSmallIntegerField("utilisations max", default=1)
    used_count = models.PositiveSmallIntegerField("utilisations", default=0, editable=False)
    expires_at = models.DateTimeField("expire le", null=True, blank=True)
    note = models.CharField("note (pour qui ?)", max_length=120, blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_invites"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "code d'invitation"
        verbose_name_plural = "codes d'invitation"

    def __str__(self):
        return f"{self.code} ({self.used_count}/{self.max_uses})"

    def is_usable(self):
        if self.used_count >= self.max_uses:
            return False
        return self.expires_at is None or self.expires_at > timezone.now()

    @classmethod
    def consume(cls, code):
        """Consomme une utilisation de façon atomique. Renvoie True si le code était valide."""
        now = timezone.now()
        with transaction.atomic():
            updated = (
                cls.objects.filter(code=code, used_count__lt=F("max_uses"))
                .filter(models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=now))
                .update(used_count=F("used_count") + 1)
            )
        return updated == 1
