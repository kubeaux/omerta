from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import InviteCode, User


@admin.register(User)
class OmertaUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Profil", {"fields": ("bio", "promo")}),)
    list_display = ["username", "email", "promo", "is_staff", "date_joined"]


@admin.register(InviteCode)
class InviteCodeAdmin(admin.ModelAdmin):
    list_display = ["code", "note", "used_count", "max_uses", "expires_at", "created_at"]
    readonly_fields = ["used_count"]
    search_fields = ["code", "note"]
