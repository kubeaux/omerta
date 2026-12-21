from django.conf import settings
from django.db import models


class CuratedList(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="curated_lists")
    title = models.CharField("titre", max_length=120)
    slug = models.SlugField(max_length=140)
    description = models.TextField("description", blank=True, max_length=1200)
    is_ranked = models.BooleanField("classée", default=False)
    is_public = models.BooleanField("publique", default=True)
    is_collaborative = models.BooleanField("collaborative", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "liste"
        constraints = [
            models.UniqueConstraint(fields=["owner", "slug"], name="uniq_owner_list_slug"),
        ]

    def __str__(self):
        return f"{self.title} ({self.owner})"


class CuratedListItem(models.Model):
    curated_list = models.ForeignKey(CuratedList, on_delete=models.CASCADE, related_name="items")
    position = models.PositiveIntegerField(default=0)
    film = models.ForeignKey("catalog.Film", on_delete=models.CASCADE, null=True, blank=True)
    work = models.ForeignKey("community.Work", on_delete=models.CASCADE, null=True, blank=True)
    note = models.CharField("note / intention", max_length=300, blank=True)
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "added_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(film__isnull=False, work__isnull=True)
                    | models.Q(film__isnull=True, work__isnull=False)
                ),
                name="list_item_exactly_one_target",
            ),
        ]
