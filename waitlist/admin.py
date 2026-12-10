from django.contrib import admin

from .models import Signup


@admin.register(Signup)
class SignupAdmin(admin.ModelAdmin):
    list_display = ["email", "card", "city", "created_at"]
    list_filter = ["card", "city"]
    search_fields = ["email"]