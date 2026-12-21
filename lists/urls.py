from django.urls import path

from . import views

app_name = "lists"

urlpatterns = [
    path("", views.list_index, name="index"),
    path("<str:username>/<slug:slug>/", views.list_detail, name="detail"),
]
