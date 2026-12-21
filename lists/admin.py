from django.contrib import admin

from .models import CuratedList, CuratedListItem


class CuratedListItemInline(admin.TabularInline):
    model = CuratedListItem
    extra = 1


@admin.register(CuratedList)
class CuratedListAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "is_ranked", "is_public", "is_collaborative", "updated_at")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [CuratedListItemInline]
