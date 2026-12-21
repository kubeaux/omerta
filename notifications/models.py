from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        FOLLOW = "follow", "Nouvel abonné"
        LIKE = "like", "J'aime sur un avis"
        COMMENT = "comment", "Commentaire"
        CALL_REPLY = "call_reply", "Réponse à une annonce"
        CREDIT_TAG = "credit_tag", "Mention sur une œuvre"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="sent_notifications"
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    target_url = models.CharField(max_length=255)
    message = models.CharField(max_length=180)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "is_read", "-created_at"])]

    def __str__(self):
        return f"{self.recipient} · {self.message}"
