from django.urls import path

from . import views

app_name = "lists"

urlpatterns = [
    path("", views.list_index, name="index"),
    path("nouvelle/", views.list_create, name="create"),
    path("<str:username>/<slug:slug>/", views.list_detail, name="detail"),
    path("<str:username>/<slug:slug>/ajouter/", views.list_item_add, name="item_add"),
    path("<str:username>/<slug:slug>/retirer/<int:item_pk>/", views.list_item_delete, name="item_delete"),
    path("<str:username>/<slug:slug>/supprimer/", views.list_delete, name="delete"),
]
