from django.contrib import admin

from .models import Call, CallReply, Event, EventRSVP, Group, GroupMembership, Work, WorkCredit


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "campus", "is_private", "created_at")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(Work)
class WorkAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "author_or_director", "year", "venue")
    list_filter = ("kind",)
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "author_or_director")


@admin.register(Call)
class CallAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "author", "campus", "is_open", "created_at")
    list_filter = ("category", "is_open", "campus")


admin.site.register(GroupMembership)
admin.site.register(WorkCredit)
admin.site.register(CallReply)
admin.site.register(Event)
admin.site.register(EventRSVP)
