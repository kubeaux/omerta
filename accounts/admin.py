from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import InviteCode, User


@admin.register(User)
class OmertaUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        (
            "Profil Omerta",
            {
                "fields": (
                    "bio",
                    "promo",
                    "avatar",
                    "campus",
                    "track",
                    "year_level",
                    "showreel_url",
                    "available_for_scenes",
                    "available_for_shoots",
                    "is_verified_student",
                    "invited_by",
                )
            },
        ),
    )
    list_display = ["username", "email", "promo", "campus", "track", "is_verified_student", "is_staff", "date_joined"]
    list_filter = UserAdmin.list_filter + ("campus", "track", "is_verified_student")
    raw_id_fields = ["invited_by"]


@admin.register(InviteCode)
class InviteCodeAdmin(admin.ModelAdmin):
    list_display = ["code", "note", "created_by", "used_count", "max_uses", "expires_at", "created_at"]
    readonly_fields = ["used_count"]
    raw_id_fields = ["created_by"]
    search_fields = ["code", "note", "created_by__username"]
