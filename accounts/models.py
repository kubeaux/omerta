import secrets

from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.db.models import F
from django.utils import timezone


class User(AbstractUser):
    bio = models.CharField("présentation", max_length=300, blank=True)
    promo = models.CharField("promo ou classe", max_length=80, blank=True)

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
