from django.urls import path

from . import views

urlpatterns = [
    path("chercher/", views.search, name="search"),
    path("film/<int:pk>/", views.film_detail, name="film_detail"),
    path("film/tmdb/<int:tmdb_id>/", views.film_by_tmdb, name="film_by_tmdb"),
]
