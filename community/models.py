from django.conf import settings
from django.db import models


class Group(models.Model):
    class Kind(models.TextChoices):
        PROMO = "promo", "Promo / Classe"
        COLLECTIVE = "collective", "Collectif / Troupe"
        TOPIC = "topic", "Thématique"

    name = models.CharField("nom", max_length=80)
    slug = models.SlugField(unique=True, max_length=90)
    kind = models.CharField("type", max_length=20, choices=Kind.choices, default=Kind.COLLECTIVE)
    campus = models.CharField("campus", max_length=20, blank=True)
    description = models.TextField("description", blank=True, max_length=600)
    is_private = models.BooleanField("privé", default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="created_groups"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "groupe"

    def __str__(self):
        return self.name


class GroupMembership(models.Model):
    class Role(models.TextChoices):
        MEMBER = "member", "Membre"
        MODERATOR = "mod", "Modérateur"

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_memberships")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["group", "user"], name="uniq_group_membership"),
        ]


class Work(models.Model):
    """Œuvre scénique ou étudiante (pièce, spectacle, court-métrage, lecture)."""

    class Kind(models.TextChoices):
        PLAY = "play", "Pièce / Texte dramatique"
        SHOW = "show", "Représentation / Spectacle"
        SHORT = "short", "Court-métrage étudiant"
        READING = "reading", "Lecture / Scène d'éval"

    kind = models.CharField("type", max_length=16, choices=Kind.choices)
    title = models.CharField("titre", max_length=160)
    slug = models.SlugField(unique=True, max_length=180)
    author_or_director = models.CharField("auteur / mise en scène", max_length=120, blank=True)
    year = models.PositiveSmallIntegerField("année", null=True, blank=True)
    venue = models.CharField("lieu / salle", max_length=120, blank=True)
    synopsis = models.TextField("résumé", blank=True, max_length=2000)
    poster = models.ImageField("affiche", upload_to="works/%Y/%m/", blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="created_works"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "œuvre scénique"
        verbose_name_plural = "œuvres scéniques"
        indexes = [models.Index(fields=["kind", "-created_at"])]

    def __str__(self):
        return f"{self.title} ({self.get_kind_display()})"


class WorkCredit(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="credits")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="work_credits")
    role = models.CharField("rôle / poste", max_length=80)
    character_name = models.CharField("personnage", max_length=80, blank=True)
    is_confirmed = models.BooleanField("confirmé", default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["work", "user", "role"], name="uniq_work_credit"),
        ]


class Call(models.Model):
    """Annonce utile : partenaire de réplique, casting, équipe, représentation."""

    class Category(models.TextChoices):
        SCENE_PARTNER = "partner", "Partenaire de scène / réplique"
        CASTING = "casting", "Casting / Rôle"
        CREW = "crew", "Équipe technique / Tournage"
        SHOW_PROMO = "show_promo", "On joue ce soir / Invitation"
        RESOURCE = "resource", "Bon plan / Ressource"

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calls")
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name="calls")
    category = models.CharField("catégorie", max_length=20, choices=Category.choices)
    title = models.CharField("titre", max_length=120)
    body = models.TextField("détails", max_length=2000)
    campus = models.CharField("campus", max_length=20, blank=True)
    event_date = models.DateTimeField("date concernée", null=True, blank=True)
    is_open = models.BooleanField("ouverte", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField("expire le", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "annonce"
        indexes = [models.Index(fields=["category", "is_open", "-created_at"])]

    def __str__(self):
        return f"{self.title} ({self.author})"


class CallReply(models.Model):
    call = models.ForeignKey(Call, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="call_replies")
    body = models.TextField("réponse", max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Event(models.Model):
    title = models.CharField("titre", max_length=140)
    work = models.ForeignKey(Work, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    starts_at = models.DateTimeField("début")
    venue = models.CharField("lieu", max_length=140)
    ticket_url = models.URLField("billetterie", blank=True)
    description = models.TextField("description", blank=True, max_length=1500)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_events")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        verbose_name = "événement"

    def __str__(self):
        return f"{self.title} — {self.venue}"


class EventRSVP(models.Model):
    class Status(models.TextChoices):
        GOING = "going", "J'y vais"
        INTERESTED = "interested", "Intéressé"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="rsvps")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_rsvps")
    status = models.CharField(max_length=12, choices=Status.choices)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event", "user"], name="uniq_event_rsvp"),
        ]
