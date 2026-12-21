from django.urls import path

from . import views

urlpatterns = [
    path("import/", views.import_upload, name="import_upload"),
    path("import/<int:pk>/", views.import_job, name="import_job"),
    path("import/<int:pk>/etape/", views.import_step, name="import_step"),
    path("import/<int:pk>/reessayer/", views.import_retry, name="import_retry"),
    path("export/journal.csv", views.export_journal, name="export_journal"),
]
