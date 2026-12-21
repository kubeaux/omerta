from django.contrib import admin

from .models import Film


@admin.register(Film)
class FilmAdmin(admin.ModelAdmin):
    list_display = ["title", "year", "tmdb_id", "fetched_at"]
    search_fields = ["title", "original_title"]
