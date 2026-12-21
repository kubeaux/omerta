from django.contrib import admin
from django.urls import include, path

from waitlist import views

urlpatterns = [
    path("", include("accounts.urls")),
    path("", include("catalog.urls")),
    path("", include("journal.urls")),
    path("", include("social.urls")),
    path("", include("letterboxd.urls")),
    path("", views.home, name="home"),
    path("merci/", views.thanks, name="thanks"),
    path("confidentialite/", views.privacy, name="privacy"),
    path("mentions-legales/", views.legal, name="legal"),
    path("admin/", admin.site.urls),
]