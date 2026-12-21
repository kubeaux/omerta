from django.conf import settings
from django.db import models


class Follow(models.Model):
    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following_set")
    followed = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="follower_set")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "abonnement"
        constraints = [
            models.UniqueConstraint(fields=["follower", "followed"], name="uniq_follow_pair"),
            models.CheckConstraint(condition=~models.Q(follower=models.F("followed")), name="no_self_follow"),
        ]

    def __str__(self):
        return f"{self.follower} → {self.followed}"


class Report(models.Model):
    """Signalement d'un avis ou d'un profil par un membre, traité par l'équipe via l'admin."""

    class Reason(models.TextChoices):
        HARASSMENT = "harassment", "Harcèlement ou propos blessants"
        HATE = "hate", "Contenu haineux ou discriminatoire"
        SPAM = "spam", "Spam ou publicité"
        PRIVACY = "privacy", "Données personnelles"
        OTHER = "other", "Autre"

    class Status(models.TextChoices):
        OPEN = "open", "À traiter"
        HANDLED = "handled", "Traité"
        DISMISSED = "dismissed", "Sans suite"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports_made")
    entry = models.ForeignKey("journal.LogEntry", null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    profile_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="reports_received"
    )
    reason = models.CharField("motif", max_length=12, choices=Reason.choices)
    details = models.CharField("précisions", max_length=500, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["status", "-created_at"]
        verbose_name = "signalement"
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(entry__isnull=False, profile_user__isnull=True))
                | (models.Q(entry__isnull=True, profile_user__isnull=False)),
                name="report_exactly_one_target",
            ),
            models.UniqueConstraint(
                fields=["reporter", "entry"], condition=models.Q(entry__isnull=False), name="uniq_report_entry"
            ),
            models.UniqueConstraint(
                fields=["reporter", "profile_user"], condition=models.Q(profile_user__isnull=False), name="uniq_report_profile"
            ),
        ]

    def __str__(self):
        return f"Signalement {self.pk} ({self.get_reason_display()})"

    @property
    def target_label(self):
        if self.entry_id:
            return f"Avis de {self.entry.user} sur « {self.entry.film} »"
        return f"Profil de {self.profile_user}"
