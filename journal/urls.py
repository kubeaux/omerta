from django.urls import path

from . import views

urlpatterns = [
    path("film/<int:film_pk>/journal/", views.log_create, name="log_create"),
    path("film/<int:film_pk>/a-voir/", views.watchlist_toggle, name="watchlist_toggle"),
    path("journal/<int:pk>/modifier/", views.log_edit, name="log_edit"),
    path("journal/<int:pk>/supprimer/", views.log_delete, name="log_delete"),
    path("u/<str:username>/journal/", views.diary, name="diary"),
    path("u/<str:username>/a-voir/", views.watchlist_page, name="watchlist"),
]
