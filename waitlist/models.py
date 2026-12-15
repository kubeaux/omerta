from django.db import models


class Signup(models.Model):
    class Status(models.TextChoices):
        STUDENT = "student", "Élève actuel"
        ALUMNI = "alumni", "Ancien élève"
        OTHER = "other", "Autre"

    email = models.EmailField("adresse e-mail", unique=True)
    status = models.CharField("ton statut", max_length=10, choices=Status.choices)
    promo = models.CharField("ta promo ou ta classe", max_length=80, blank=True)
    created_at = models.DateTimeField("inscription", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "inscription"

    def __str__(self):
        return self.email
