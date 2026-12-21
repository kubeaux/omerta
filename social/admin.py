from django.contrib import admin
from django.utils import timezone

from .models import EntryComment, EntryLike, Follow, Report


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ["follower", "followed", "created_at"]
    search_fields = ["follower__username", "followed__username"]
    raw_id_fields = ["follower", "followed"]


@admin.register(EntryLike)
class EntryLikeAdmin(admin.ModelAdmin):
    list_display = ["entry", "user", "created_at"]
    raw_id_fields = ["entry", "user"]


@admin.register(EntryComment)
class EntryCommentAdmin(admin.ModelAdmin):
    list_display = ["entry", "author", "created_at"]
    search_fields = ["author__username", "body"]
    raw_id_fields = ["entry", "author"]


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["id", "status", "reason", "target_label", "reporter", "created_at"]
    list_filter = ["status", "reason"]
    search_fields = [
        "reporter__username",
        "details",
        "entry__review",
        "profile_user__username",
        "call__title",
        "call_reply__body",
        "entry_comment__body",
        "work__title",
    ]
    raw_id_fields = ["reporter", "entry", "profile_user", "call", "call_reply", "entry_comment", "work"]
    readonly_fields = ["created_at", "handled_at"]
    actions = ["mark_handled", "mark_dismissed"]

    @admin.action(description="Marquer comme traité")
    def mark_handled(self, request, queryset):
        queryset.update(status=Report.Status.HANDLED, handled_at=timezone.now())

    @admin.action(description="Classer sans suite")
    def mark_dismissed(self, request, queryset):
        queryset.update(status=Report.Status.DISMISSED, handled_at=timezone.now())
