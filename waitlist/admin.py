from django.contrib import admin

from .models import Signup


@admin.register(Signup)
class SignupAdmin(admin.ModelAdmin):
    list_display = ["email", "status", "promo", "created_at"]
    list_filter = ["status", "promo"]
    search_fields = ["email", "promo"]
