from django.contrib import admin
from django.urls import path

from waitlist import views

urlpatterns = [
    path("", views.home, name="home"),
    path("merci/", views.thanks, name="thanks"),
    path("confidentialite/", views.privacy, name="privacy"),
    path("admin/", admin.site.urls),
]