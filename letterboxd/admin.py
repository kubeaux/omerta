from django.contrib import admin

from .models import ImportJob


@admin.register(ImportJob)
class ImportJobAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "kind", "filename", "created_at"]
    raw_id_fields = ["user"]
