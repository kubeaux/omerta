from django.conf import settings
from django.db import models

_REPORT_TARGET_FIELDS = ("entry", "profile_user", "call", "call_reply", "entry_comment", "work")


def _exactly_one_target_q():
    combined = models.Q()
    for field in _REPORT_TARGET_FIELDS:
        cond = {f"{field}__isnull": False}
        for other in _REPORT_TARGET_FIELDS:
            if other != field:
                cond[f"{other}__isnull"] = True
        combined |= models.Q(**cond)
    return combined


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


class EntryLike(models.Model):
    """J'aime d'un membre sur un passage journal.LogEntry (distinct de LogEntry.liked)."""

    entry = models.ForeignKey("journal.LogEntry", on_delete=models.CASCADE, related_name="social_likes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="entry_likes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["entry", "user"], name="uniq_entry_like"),
        ]


class EntryComment(models.Model):
    entry = models.ForeignKey("journal.LogEntry", on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="entry_comments")
    body = models.TextField("commentaire", max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author} sur {self.entry_id}"


class Report(models.Model):
    """Signalement modéré via l'admin (avis, profil, annonce, réponse, commentaire, œuvre)."""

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
    call = models.ForeignKey("community.Call", null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    call_reply = models.ForeignKey(
        "community.CallReply", null=True, blank=True, on_delete=models.CASCADE, related_name="reports"
    )
    entry_comment = models.ForeignKey(
        EntryComment, null=True, blank=True, on_delete=models.CASCADE, related_name="reports"
    )
    work = models.ForeignKey("community.Work", null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField("motif", max_length=12, choices=Reason.choices)
    details = models.CharField("précisions", max_length=500, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["status", "-created_at"]
        verbose_name = "signalement"
        constraints = [
            models.CheckConstraint(condition=_exactly_one_target_q(), name="report_exactly_one_target"),
            models.UniqueConstraint(
                fields=["reporter", "entry"], condition=models.Q(entry__isnull=False), name="uniq_report_entry"
            ),
            models.UniqueConstraint(
                fields=["reporter", "profile_user"],
                condition=models.Q(profile_user__isnull=False),
                name="uniq_report_profile",
            ),
            models.UniqueConstraint(
                fields=["reporter", "call"], condition=models.Q(call__isnull=False), name="uniq_report_call"
            ),
            models.UniqueConstraint(
                fields=["reporter", "call_reply"],
                condition=models.Q(call_reply__isnull=False),
                name="uniq_report_call_reply",
            ),
            models.UniqueConstraint(
                fields=["reporter", "entry_comment"],
                condition=models.Q(entry_comment__isnull=False),
                name="uniq_report_entry_comment",
            ),
            models.UniqueConstraint(
                fields=["reporter", "work"], condition=models.Q(work__isnull=False), name="uniq_report_work"
            ),
        ]

    def __str__(self):
        return f"Signalement {self.pk} ({self.get_reason_display()})"

    @property
    def target_label(self):
        if self.entry_id:
            return f"Avis de {self.entry.user} sur « {self.entry.film} »"
        if self.profile_user_id:
            return f"Profil de {self.profile_user}"
        if self.call_id:
            return f"Annonce « {self.call.title} »"
        if self.call_reply_id:
            return f"Réponse de {self.call_reply.author} sur « {self.call_reply.call.title} »"
        if self.entry_comment_id:
            return f"Commentaire de {self.entry_comment.author}"
        return f"Œuvre « {self.work.title} »"
