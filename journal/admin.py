from django.contrib import admin

from .models import LogEntry, WatchlistItem


@admin.register(LogEntry)
class LogEntryAdmin(admin.ModelAdmin):
    list_display = ["user", "film", "watched_on", "rating", "liked", "rewatch"]
    list_filter = ["liked", "rewatch"]
    search_fields = ["user__username", "film__title", "review"]
    raw_id_fields = ["user", "film"]


@admin.register(WatchlistItem)
class WatchlistItemAdmin(admin.ModelAdmin):
    list_display = ["user", "film", "added_at"]
    search_fields = ["user__username", "film__title"]
    raw_id_fields = ["user", "film"]
