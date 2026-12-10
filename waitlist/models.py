from django.db import models


class Signup(models.Model):
    class Card(models.TextChoices):
        UGC = "ugc", "UGC Illimité"
        PATHE = "pathe", "CinéPass Pathé"
        OTHER = "other", "Une autre carte"
        NONE = "none", "Pas de carte"

    email = models.EmailField("adresse e-mail", unique=True)
    card = models.CharField("ta carte ciné", max_length=10, choices=Card.choices)
    city = models.CharField("ta ville", max_length=80, blank=True)
    created_at = models.DateTimeField("inscription", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "inscription"

    def __str__(self):
        return self.email