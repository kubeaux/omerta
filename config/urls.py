from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core import views as core_views
from waitlist import views

urlpatterns = [
    path("healthz/", core_views.healthz, name="healthz"),
    path("communaute/", include("community.urls")),
    path("listes/", include("lists.urls")),
    path("notifications/", include("notifications.urls")),
    path("avis/", include("social.interactions_urls")),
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

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
